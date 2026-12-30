## The host's own runs, read by one consumer

`plugins/mjolnir/scripts/host_checks.py --self-test` runs in the `Host checks consumer` check,
with no credential and no network. The rule is
[schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#2-code-host).

**It is the one reading of `host.checks`.** Without it each consumer would be prose telling a reader
to take the mapping, the triggers and the path filters out of the configuration and reason about
them — several readings of one statement, each free to disagree. The two roles that drive the
host's runs call it.

**It never reads the host.** Which runs exist for a commit, whether one executed steps and how it
concluded are
[§ 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is)'s four
preconditions, answered from live state by
[§ 29](../../plugins/mjolnir/config/schema/32-s29-the-hosts-run-operations.md#29-the-hosts-run-operations)'s port,
[the next section](28-beside-that-consumer-the-hosts-run.md#beside-that-consumer-the-hosts-run-operations-behind-a-port).
So `reached` is never *green*: it names the run whose conclusion is worth reading, and a consumer
that read it as a verdict would report a pass for a run nobody looked at. The reading is reached
through § 29's port, so the function is the port's implementation's to call, and the subcommand
beside it is a reader's affordance, not a step of any role.

The module also turns a run's conclusion into one of [§
2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is)'s
five readings without asking the host anything. Its inputs — how many steps the run's jobs executed,
whether the host calls it a pass, the id of any run that retired it, and whether a step was
cancelled after it had started — are the caller's to read off the host. The host's own conclusion
word is not an input, and the suite reads this module's source to assert that no conclusion name is
in it: one `cancelled` arrives on several of the five readings, so a map keyed on that word answers
one of them for all. A step count the caller could not establish is not an input either: the
subcommand requires that fact and the pass, so such a caller reports precondition 3 unanswered, and
it takes the cancel as `--stopped`. Two inputs that
resemble an absence are refused rather than read as one — a step count below zero, which would fall
past the never-started arm into a reading about the change, and a successor id given blank, which
would read as *no successor*. Each is planted, and the refusal leaves the function with the five
readings and no sixth value. Which run to read and what it concluded stay two questions with two
vocabularies, for the reason the facet declines to reuse `reached` one key over.

**One check of a shared job is read by its own step** ([§
2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#several-checks-in-one-job-each-a-named-step)).
The caller hands over how many steps carry the check's name, whether that step ran, whether it
passed and why it did not run, and gets one of the same five readings, or none where the host does
not say. A step that did not run is *never started*, with its reason, one cancelled after it had
started is *stopped*, and neither is ever green. A job's own reading is then taken from its checks:
failed where one failed, stopped where none failed and one was stopped, never started where none
failed and one did not run, unread where one is unread, and green only where every one is green. The
suite plants each row, since a host calls a job green over a step that was skipped.

**It also answers where the project's jobs run**
([§ 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#where-the-hosts-jobs-run)), so that an installer writing
a generated workflow reads the label, the budget and the supersession group from one place and
writes no literal of its own. Where a project states none the answer names no default, and the
suite asserts that too — the per-kind label is the host's and is nowhere on the surface.

What it holds: a trigger's three parts against the change's own — the event, the type of it and the
ref — the path filters at the two levels the surface states them at and in whichever of its two
senses each level is written in, and the four answers ranked. The kind is **computed**: a pattern, a
path and an answer.

The trigger grammar is not this module's —
[§ 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#what-a-trigger-states-the-event-the-types-of-it-and-the-ref)'s
`<event>(<types>) -> <ref>` form has one parser, in the reader every consumer loads the facet
through. The suite asserts that the reader's parser is called and that the one expression the module
compiles is the path glob. What the module does carry is read back out of the surface: the one ref
pattern a rule turns on, and the four answers by name. A parser written with `str.split` reaches
neither assertion directly, the arrow being a return annotation on half the file's functions;
the behavioural plants catch that shape, since a split-based parser cannot read a type clause.

A third level is what the change's own checks watch, applied to a pull request and to no push
([§ 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them)).
A check of a shared job is answered by its own lists and never by another check's.
The suite reads a change inside each list and one outside them all, with the setting on and off, and
asserts that a push to the main branch or a release branch starts the check whatever changed.
`selected` answers the setup of a shared job from the same lists, and reads the changed paths
from git alone. It names every check on a push, over a change it cannot read and for a base no full
run covers, which `_selection_suite.py` plants.

It enumerates no events, and a plant proves it:
[§ 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#what-a-trigger-states-the-event-the-types-of-it-and-the-ref)
states that the event vocabulary is the host's and that the facet holds no name against one, so a
change whose event no trigger of an entry names is **out of scope** and never *unreadable*: a
trigger on some other event does not fire for this change, which is an answer rather than an
absence.

Three of the four answers read as *run it here*, and the suite asserts each separately. An empty
facet, a command no entry mirrors, an entry stating no trigger, a trigger whose event or ref does
not fire, a type clause the change's own type is outside, a change whose type or paths were never
stated, a watching filter admitting nothing the change touches, an excluding filter naming every
path it touches, and a pattern the surface's form does not cover are each a state of its own, and
[§ 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is) gives them
three different answers because their remedies differ. The one direction that is not fail-closed is
a command two entries mirror, where `reached` outranks the rest; that is asserted too, because
reading the first entry found would report *out of scope* on the strength of whichever entry happens
to be written above. One ranking, applied by one function, covers both two entries and one entry's
list of triggers, and a plant asserts the two shapes answer alike; the surface states the path
filters as the exception, being a conjunction.

Each plant reddens, and nothing else does, when the branch it was written for is broken: a
trigger's event read as always this change's, an omitted type clause read as a filter, a type
outside a clause read as inside it, an unestablished type read as covered, a clause read as a
sequence rather than a set, `*` read as an ordinary glob rather than as any ref, an unreadable ref
pattern read as a non-match, `**` translated as one star, a level stating no filter read as a level
admitting nothing, the answer ranking reversed, an unparseable glob read as a literal, an entry
stating no trigger read as covering everything, and an empty facet collapsed into a definite
not-mirrored. Two of those are real shapes. Read as an ordinary glob, `*` stops at a path
separator, so a project whose branches are named with one reads as out of scope for every run it
makes — and `*` is the ref pattern almost every entry in this repository is written with. An
unestablished type read as covered is the fail-open direction
[§ 17](../../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#whether-the-hosts-verdict-covers-this-change) rules
against.

An entry that states no `triggers` has its own plant, since § 2 permits the absence and it is the
shape a consumer meets first on an adopter's tree; the reader has two green-side assertions for the
same absence. With the absent-trigger guard removed, the suite raises where it would have matched a
pattern that is not there — a red whose output names no plant. `mirrors` answers a three-valued
`mirrored`, whose third value is an empty facet and not a `false` — collapsing those two would
report a command as one the host does not run on
the strength of a project having said nothing about its host at all.

What it deliberately does not check:

- **Whether the facet matches the workflow files.** Nothing here reads `.github/`, so an entry
  naming a workflow the repository does not contain, or omitting one it does, is answered about as
  written. That comparison is the `Host checks drift` gate's
  ([schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#the-facet-against-the-hosts-own-definitions)),
  [recorded under its own heading](23-the-facet-against-the-workflow-files-it.md#the-facet-against-the-workflow-files-it-describes), and the two read the facet through **one** walk of it —
  `config.mirrors()` here, per command, and `config.defined_runs()` there, per entry.
- **Whether a trigger is one the host would honour.** The module parses § 2's form; a pattern
  inside it naming an event no workflow may listen to, or a ref nothing matches, is a
  configuration nobody here can falsify. § 2 states why the facet carries no event list to check
  one against.
- **What else bounds a run the host scopes by no ref.** A schedule's cron expression and a
  dispatch's inputs are facts **§ 2** states nowhere, so `-> *` is the whole of what this module can
  read about such a run. The inputs are stated one section on, as a thing an operation is handed
  ([§ 29](../../plugins/mjolnir/config/schema/32-s29-the-hosts-run-operations.md#the-run-operations-and-what-each-absence-does)), and
  do not reach this module.
- **Whether `paths` is the filter the workflow really carries.** Both levels are read as written.
  This repository filters its pull requests alone, by what each check watches; what asserts the arm
  is a plant that states a filter *and* names it in a carrier, in
  [the port's sweep](28-beside-that-consumer-the-hosts-run.md#beside-that-consumer-the-hosts-run-operations-behind-a-port).
- **Whether a consumer called it.** A role's text naming the command is prose. What holds the
  outcome mechanically is the sweep's value rule, which forbids a workflow name, a trigger pattern
  and a path filter under a carrier root — recorded in
  [§ The second sweep](06-the-second-sweep-naming-no-other-project.md#the-second-sweep-naming-no-other-project), with those three plants.
