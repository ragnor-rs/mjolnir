## 44. The criteria ledger, and the evidence each criterion is read from

An item's acceptance condition ([§ 4.4](07-s4-work-item-facets.md#44-template)) is prose a person wrote. A loop that drives
an item to that condition, a critic that checks it and a merge that waits on it all need the same
answer to one question: which criteria hold, at this state of the tree, on what evidence. A
transcript cannot answer it. [§ 11](14-s11-session-context.md#a-role-boundary-is-a-window-boundary-and-the-artifact-is-what-crosses-it)
makes a role boundary a window boundary, so a reading kept in a session is gone at the next
compaction, and a budget counted there starts again from zero. The ledger is where the answer is
kept instead.

This is no facet and no further leg of [§ The loop](03-the-loop.md#the-loop): no key states it and no `carriers`
entry answers for it. Its store is § 11's, and which role opens it, records into it and reads it is
each role's own file. A role that reads a ledger names this section.

### What the ledger holds

One JSON file per item, opened with every criterion of the item's condition in the order the item
states them. JSON rather than prose, because a model rewriting a Markdown list corrupts it more
often than one rewriting a JSON document, and a reader that has to parse prose is one more place a
state is misread.

| state | what it means | what it carries |
|---|---|---|
| `stated` | opened, or its test registered and not yet run under a confirmation | the test, where one is registered |
| `failing` | the latest evidence ran the criterion's confirmed test, or its check, and it exited non-zero | the test or the check, and the evidence |
| `passing` | the latest evidence ran that same test or check, and it exited zero | the test or the check, and the evidence |
| `uncovered` | no command can test it | the written reason it has no test form |

Every criterion opens `stated`, so a ledger nobody recorded into does not hold. ⛔ **A state is the
evidence's, never somebody's word**: the carrier writes `failing` and `passing` only by running the
criterion's test or its check, and a ledger whose `passing` sits over a run that exited non-zero is
refused when it is read. ⛔ **The test is one whose red was observed and which a test critic
confirmed**, which [the subsection below](#the-test-a-criterion-is-read-by-and-the-context-that-writes-it)
states. A ledger whose `failing` or `passing` sits over no confirmed test and no check, or over
evidence that ran another command or other files than that test's or that check's, is refused when
it is read.

⛔ **A criterion stands as `uncovered` only with a written reason**, and one without a
reason is refused, both when it is recorded and when a ledger edited by hand is read. An item is
not closed by declaring its hard criteria untestable: the reason is there for a person to read and
dispute.

A ledger read back is held to the format whole: a key the format does not carry, a criterion out of
position, and a ledger read for an item other than the one it names are each refused. ⚠️ What that
holds is the shape, never authorship. The file is plain JSON outside every tree, so an edit that
rewrites a state and every exit status beneath it together is a consistent ledger, and nothing short
of a signature tells it from one the carrier wrote.

### The form a criterion is read in

⛔ **Before any writer is briefed, each criterion is classified**, because a criterion is not always
a test. One a repository's lint already enforces, written as a test, is a parser of source code
the writer has never seen, and one only a person can judge, written as a test, is a guess at what
the person would see. Each misreads ordinary code, and each misreading costs another round.

| form | what reads it | what the ledger carries |
|---|---|---|
| `test` | a test a writer writes from the criterion, by the subsection below | the test, once one is registered |
| `check` | a check the repository already runs: its lint, a static check, a type check | the command and where the repository runs it |
| `reading` | a person, on a deploy target or in front of the work | `uncovered`, with the reason naming who reads it and where |

`ledger.py classify` writes the form. A brief is refused for a criterion classified other than
`test` and for one nobody classified, since the brief is what dispatches a writer; a registration
and a confirmation are refused for one classified other than `test`. A `check` is recorded by
running its command: it was not written from this item's implementation, so no red and no critic has
anything to tell apart in it, and its state is the exit status like any other. Where the project
names no practice source, the files the repository's checks read are the ones
[§ 59](65-s59-the-practices-a-projects-software-is.md#what-the-project-states-about-its-practices)
lists as its enforcement, which is where a `check` is looked for first. The form is taken from [the
item's test
plan](50-s47-an-items-research-and-the-read-only.md#the-test-plan-and-the-scenarios-written-before-the-first-edit),
and one that disagrees with it is refused. ⚠️ Which form a criterion has is the classifying role's
reading, and the person's to dispute; the carrier holds only that each form carries what reads it.

### Evidence, and the state of the tree it is bound to

Each piece of evidence is bound to what produced it:

| part | what it is |
|---|---|
| `criterion` and `text` | the criterion it was recorded against, and a digest of that criterion's wording then |
| `head` | the commit the tree stood at |
| `worktree` | a digest of what the tree held beyond that commit: the diff, and every file git neither ignores nor tracks, read at the tree's top whichever directory the carrier was run from |
| `config` | a digest of the configuration file the commands ran under |
| `files` | each file of the criterion's test, with a digest of what it held when it ran |
| `commands` | the test's command as it was run, with its exit status and the tail of its output |
| `taken` | when, in UTC |
| `inputs` | what the run read, or why that is not known; absent from evidence kept before inputs were |
| `run` | the environment, the executed count, the skips and the § 16 lines, where the command ran in the environment a QA reading runs in, so [§ 48](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#one-run-for-the-ledger-and-the-reading) can read it off |

⛔ **Evidence taken at any other state reads `stale`, never as the state it recorded**, unless it
passed and [none of its inputs changed](#evidence-held-at-a-later-commit-and-what-its-inputs-are). A
reading compares the binding against the tree and the configuration as they are now. Stale is a
reading, not a stored state: the file keeps what the commands said and when, and the reading says it
no longer describes this tree. Evidence moved onto another criterion, or kept under a criterion
whose wording changed, is refused rather than read: it answered a different question.

Evidence over a tree that changed while its commands ran is refused and nothing is recorded,
because it describes no one state. ⚠️ Three things fall outside the binding. A file the repository
ignores is outside it, as it is outside every commit, so a change confined to one stales nothing.
A command's own cache is outside it too: a runner that replays an old pass over an unchanged tree
records `passing` on fresh evidence, and defeating that is the command's own
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#what-a-pass-does-not-prove-and-the-command-that-defeats-a-stale-one) `invalidate`, run as
one of the recorded commands. [§ 28](31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)'s private
file is outside the configuration digest, so moving a value into it stales nothing.

### Evidence held at a later commit, and what its inputs are

⛔ **Passing evidence holds at a later commit where its inputs are known and none of them changed.**
Both trees are clean: evidence taken over uncommitted work, or read over it, does not hold. The
answer names the commit the evidence was taken at and the commit it holds at, and no command is run.
Evidence that is stale names each input that changed, or why its inputs are not known. ⛔ Failing
evidence never holds at another commit.

| input | what is bound |
|---|---|
| each file the run read, and every empty file of the tree | a digest of what it held. The configuration file is one where the run read it |
| the criterion's test and its command | the test's files, and the command word for word |
| the tree's list of tracked files | the paths, their modes and each link's target. A file added, removed or renamed makes every criterion stale, since a run cannot show which names it looked for and did not find |
| the platform, and each program the command names | the bytes of the program the run found, on the `PATH` it was handed or, where none was, on the shell's own |
| each configuration key the carrier applies to the run | `environment.inherits`, `deploy`, `live_guard.session_tools` and `live_guard.local_names`, each by itself |
| what the role adds | a file with `--input` and a configuration key with `--key`. Both only add |

**What a run read is observed, never taken from a list.** Before the command, the carrier sets the
access time of each file of the tree back before its last change. After it, a file whose access time
moved was read. The carrier first reads one file itself, and where that moves nothing the inputs are
not known. One thing cannot be observed, so the role states it with `--self-contained`: ⛔ **the
command starts everything it drives, builds it from the tree, keeps nothing from an earlier run and
clones no file.** It is said only where it is true, and the QA critic judges it.

⛔ **Inputs that are not known leave the evidence stale after any commit.** They are not known where:

- the record keeps none, or nobody made that statement;
- the evidence was taken over uncommitted work;
- the file system does not record that a file was read, or a time could not be set;
- another observed run was going on in the same tree;
- the run read a file git ignores, or one that a link git ignores leads to. Pytest's own cache is
  allowed, except where an option such as `--lf` chooses the cases by it;
- the run read git's own files, such as `HEAD` or the index, or a compiled Python file git tracks;
- the run did not open its own test, or read no other file of the tree;
- the command reaches an environment a deploy or a live session does;
- the tree holds a submodule or another work tree, or over 50,000 files;
- a configuration key above is private or could not be read.

⚠️ **Four changes are not seen**, so a command that depends on one is not stated self-contained, or
names it with `--input`: a file asked only for its size, its time or whether it exists; a file
outside the tree, an installed package among them; a file cloned rather than read; and the value of
an environment variable.

### The test a criterion is read by, and the context that writes it

Each criterion is read by one test, and the test is written in a context that has not seen the
implementation. [§ What earns a test](03-the-loop.md#what-earns-a-test-and-what-makes-its-red-believable) states
why: the order a test is written in measured no effect, and what the test was conditioned on
measured a large one
([the reading](../../../../docs/test-first-for-a-model-writer/04-what-the-model-writer-evidence-says.md#what-the-test-was-conditioned-on-moves-a-great-deal)).
A writer that has read the code asserts what the code does. A separate context that holds no
reading tool cannot. This subsection is how a ledger holds that rule.

| step | what happens | what refuses it |
|---|---|---|
| brief | `ledger.py brief` composes what the writer is handed: the criterion as the ledger holds it, an interface statement the dispatching role writes, the paths to create, and the rule on [comments in code](03-the-loop.md#a-comment-in-code-is-written-where-somebody-asked-for-it-or-a-tool-reads-it) with each comment somebody asked for. A path this criterion's earlier brief handed out, or its registered test holds, is given back first, removed so the writer can create it again | a path the tree already holds that is not the criterion's own, since a writer that cannot read can only create a file, and a criterion not classified `test` |
| write | the test writer, the subagent `mjolnir:test-writer` (`plugins/mjolnir/agents/test-writer.md`), writes the test from the brief alone | its tool list, which holds `Write` and nothing that reads |
| red | `ledger.py test` registers the test on a red it observes: at the head, where the work is not done yet, or where it is, at the commit the branch shares with its base, with the test's files laid over it | a run that exited zero or timed out, and a file outside the tree or one the repository ignores |
| confirm | the critic in its `test` use ([§ 45](48-s45-the-critic-and-the-reader-that-judges.md#45-the-critic-and-the-reader-that-judges-work-it-did-not-write)) reads the criterion, the brief, the test and the red's output, and `ledger.py confirm` records a pass that names the criterion and counted no firing finding | a pass of another use, one naming another criterion than the one it is recorded against, one read at another head, one whose probes were not all run at the tree's state now, and one with a firing finding counted |

Only then does `record` run the test, and the criterion reads `failing` or `passing` by its exit
code. ⛔ **`failing` is reached only over a confirmed test, and `passing` only over that same test
green at the head the evidence is bound to.**

⛔ **The writer reads nothing, by its tool list.** `ledger.py writer` holds the definition to it,
parsing the frontmatter as § 45's check does, and refuses a missing list, an empty one and any tool
other than `Write`. `Edit` is refused too, because an edit reads the file first. ⚠️ The brief is the
writer's whole knowledge of the work, and the interface statement in it is the dispatching role's
to write. A statement that quotes the implementation hands the implementation over, and nothing
mechanical reads for that.

⛔ **The command runs the test's files, and no untracked file besides.** `test` refuses a command
that names none of the files it registers, and one that names an untracked file it does not: that
file could change after the red and the confirmation, and `record` would read the result as the same
test. A tracked file the command names is bound by the head instead.

⛔ **A pass confirms the one criterion it names.** A findings document in the `test` use names the
criterion whose test it judged, and `confirm` refuses one naming another. ⚠️ A pass names the
criterion and the head, never the test's content, so a test registered again under the same
criterion at the same head can be confirmed by the earlier pass replayed. That is the shape a file
holds and not its authorship, as § 44 states above for the ledger.

⛔ **A test edited after its red is a new test.** `confirm` and `record` both refuse a test whose
files moved since the red, and registering a test again drops its confirmation and its evidence.
Giving a registered test's file back to a new brief drops its registration the same way.
They were about the test before. So a test the critic caught is not patched by the role that
dispatched the writer. It is removed and written again, and `brief --findings` hands the new writer
the claim and place of every firing finding that reproduced against the old one.

A critic stopped because the branch [conflicts with its
base](05-s2-code-host.md#a-branch-in-conflict-with-its-base-and-what-its-session-does)
judged nothing, and its criterion stays unconfirmed until one reads the test again on the new
commit.

⛔ **A dormant finding is kept and does not refuse the confirmation.** A dormant finding in the test
use is a mutation the test would miss where the tree has no such defect, and a critic can always
name one more: a confirmation waiting on none of them never comes, and a writer briefed with each
writes a test hardened against code nobody wrote. So `confirm` writes every dormant finding that
reproduced onto the confirmation, with its claim and why it is dormant, for the reviewing leg and
the person to read, and hands none of them to the next writer. Only a firing finding, a defect of
the test against the tree as it stands, refuses it. ⚠️ A claim is the critic's
prose, and a critic reads the implementation, so a claim that quotes what the code does carries
that into the writer's context. The claims are handed over anyway, since a writer briefed with the
criterion alone writes the test it wrote before.

**The order is the implementing leg's.** The only thing the order changes is where the red is taken.
A test written before the work reddens at the head. A test written after it reddens at the base,
which is read by writing the base commit out with `git archive` rather than registering a second
work tree. Neither order is preferred, and nothing records which one was taken. A planned end-to-end
scenario is the exception: it is written and recorded before the implementation's first edit, by
[§ 47](50-s47-an-items-research-and-the-read-only.md#the-test-plan-and-the-scenarios-written-before-the-first-edit).

⚠️ Two things fall outside what the carrier holds. Authorship is the first: a test the implementing
session wrote and registered makes a consistent ledger, and only the test critic's reading can tell
a test derived from the implementation from one derived from the criterion. The second is the cause
of a red. The base is written out with no `.git`, so a test that needs a repository reddens there
for that reason alone, and a stub or an absent import reddens anywhere. The critic is handed the
red's output because only a reader can tell a missing behaviour from a missing import.

### The iteration count, kept outside every window

The ledger counts the iterations spent on the item's goal, and records when it last counted. The
count is in the file, so a new window or a compaction does not reset it. Every write holds the
ledger's lock from its read to its replace, so two windows counting at once lose no iteration.
⛔ **An existing ledger is never reopened**: reopening is how the count would go back to zero by
another route, and the evidence with it. What a budget is, and what happens when it is spent, is
not this section's.

### Where it is kept

In the clone's record store, which § 11 states and `ledger.record_store` resolves: under the
clone's common git directory, then `ledger/` and a name for the repository that every work tree of
one clone shares. The file stays outside every work tree, so the teardown that removes a tree does
not remove the ledger, and a reboot between the QA pass and the merge does not either. It is also
never committed, because a ledger committed into the tree it describes would move the head it is
bound to.

⚠️ The count is exactly as durable as the clone. Where it is kept is not read off a variable or a
configured directory, so every window of one clone finds the same ledger; § 11's `dir` is read
only to move what an earlier version left there, by § 11. A clone removed and cloned
again finds no ledger, and `read` reports none kept rather than an empty one; an `init` there opens
a second ledger counting from zero. A second clone of the same remote is a second repository here.

### What the ledger's carrier holds, and what it never decides

`plugins/mjolnir/scripts/ledger.py` is the one carrier. `init` opens the ledger and refuses to
reopen one. `classify` writes the form a criterion is read in. `brief` composes what the test
writer is handed and gives back the criterion's own earlier paths, `writer` holds the writer's tool
list, `test` registers a criterion's test on its observed red, and `confirm` records the test
critic's pass over it. `record` runs the confirmed test, or the check, in the tree, binds what came
back and takes the state from its exit code. `uncover` refuses a blank reason. `iterate` counts.
`read` reports
every criterion's reading at the tree's state now and exits zero only where every criterion is
`passing` on evidence that holds or `uncovered` with a reason; a ledger that does not hold to the format
exits as unreadable rather than as open. `path` says where the item's ledger is kept, and `form`
prints the format. Whether a test encodes its criterion is the test critic's reading, and whether a
criterion truly has no test form is the person's to dispute. The carrier holds neither: it holds
the shape, the binding, the test each state is read from, and the count.
