## 53. The running change a person's verification is handed with

```yaml
try_it:
  target: none             # default
  services: []             # default
  steps: []                # default
```

The vocabulary an entry of the two lists draws on, stated under the key it belongs to, as
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes) states its own:

```yaml
try_it:
    services:
      name:     "<the service, as a person would call it>"
      address:  "<where it answers once the target is up>"
      resolve:  "<the command that prints where it answers, for the tree in MJOLNIR_TREE>"
    steps:
      name:     "<the step, in a few words>"
      kind:     read | write | refusal | edge
      command:  "<the whole command a person runs to repeat it>"
      expected: "<what a working change answers>"
```

[§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check) defines
`human_verification` as a check only a person answers, recorded with who answered. Nothing made the
procedure exercise the running change before that check was put. So the question a person got was
*have you verified the change?*, with nothing running and no steps to follow, and the person's test
was the first time anyone ran the change. This was measured on 2026-12-11 (#601). The project
carried a target that was not live, and its tiers never stood that target up. When the person asked
for the running system, the session started it, but it ran only the reads before handing over steps
that also covered writes and refusals.

⛔ **The person's test comes after the procedure's own, never in place of it.** Where this facet
names a target, the finishing role does all of the following before it puts `human_verification`:

- stands the change up on that target;
- runs every step it is about to hand over against the running copy;
- returns what the run changed to its prior state;
- writes the run onto the change.

The ask then carries the same steps for the person to repeat, beside what the procedure's own run
observed.

### What the project states

| key | what it states |
|---|---|
| `target` | `none`, the default, or the `name` of one of § 33's targets. Under `none` the check is put as before, and the hand-over says that no target is configured |
| `services` | each service the target stands up, by `name` and where it answers, so the ask says where the stack is running. Where it answers is `address` for a service answering at the same address for every tree, or `resolve` for one whose address depends on the tree: exactly one of the two |
| `steps` | steps every run includes, whatever the change, such as a health read. The change's own steps are the finishing role's to write, and they are added to these. A record carries each one as stated here: its kind, its command and what it should answer, not only its name |

⛔ **The addresses the ask carries are those of the stack started from the item's tree.** A service
stating `resolve` is resolved by that command, run at the root of the tree the target was started
from with the tree in `MJOLNIR_TREE`: the one line it prints within 10 seconds, exiting 0, is the
address. An address the carrier cannot resolve for that tree is printed as not resolved, with why
and what would resolve it, and never as a configured value standing for the tree's. It cannot be
resolved where the command exits otherwise, runs out of time, or prints nothing or more than one
line, where no tree is named, or where the target did not come up from the tree. A static address
cannot name a tree: an address chosen when the tree is cut is known to no configuration. This was
measured from 2026-12-19 to 2026-12-21 (#822). A project running one stack per tree stated its
first tree's addresses, while its steps reached the item's tree's stack, and five questions in a
row named addresses that served nothing or another tree.

⛔ **The target is one a session may stand up alone, from the item's tree, with a command that
returns.** It is refused unless its entry states `not_live: true` and `invoke: command`. A live
target is reached by an act somebody cannot take back, by § 33, so it is never started for this. A
dispatch or a handover by hand stands up nothing in the tree the change is in. The entry is also
refused where it states a `background` run, or a `tree` condition holding the deploy other than
`clean`. The start's own condition is the item's tree, clean and at the change's head, and a target
asking for the primary checkout, a branch or a remote tip asks for a tree this start does not stand
in. A command that never returns is not a stack this start can tell came up.

A target serves two readers: `human_verification`, and the plan a review drives, below. So one
stated beside no `human_verification` entry in `done:` loads, and serves the review alone.

⛔ **Stopping the stack is § 10's, so this facet names no stop of its own.** A target is refused
unless the project states
[§ 10's `teardown`](13-s10-branch-model.md#the-teardown-a-removal-runs-first) and
[`resource_up`](13-s10-branch-model.md#the-resource-a-tree-started-and-the-removal-it-holds). The release runs the
teardown before it removes a tree, and keeps the tree while `resource_up` still prints what it
started. So the stack is stopped before the tree goes, and a stop that did not take keeps the tree
rather than orphaning the stack. A second stop command here would state the same fact twice.
Under a target, `services` is required. Under `none`, `services` and `steps` are refused by name,
since nothing would read them.

### What the finishing role does with it

In this order, before the check is put, at the change's head:

1. **The target is started from the item's tree**, which is clean and at the change's head, so what
   runs is built from what the person is asked about. A tree carrying any file its head does not,
   untracked ones included, or whose head is not the change's, is refused before anything starts.
   ⛔ **A start that did not come up is a stop.** No step ran, so there is no run to hand over and
   the check is not put. The reply names the start's exit and the end of what it printed. Whatever
   the start left running is the teardown's, which the release runs.
2. **Every step is run against the running copy.** That means the project's own `steps`, and every
   step the finishing role writes for this change: its writes, its refusals and its edge cases, not
   only its reads. A run whose steps are all reads states why the change has nothing else to try,
   and is refused without that.
3. **Data a step changed is returned to its prior state**, and the run records, step by step, how.
   A write recorded with no restoration is refused.
4. **The run is written onto the change**, with the head it ran at and each step's observed result.
   ⛔ It is the comment `check` prints, posted as printed: its first line is a marker naming the
   whole head, and the merge guard and the merge ask read the run off the change by it alone, by
   [§ 7](10-s7-carrier.md#a-done-check-a-person-answers-holds-the-merge-before-the-ask-does). A
   comment without the marker is no run, and one naming another head is none either unless
   `approval_covers: content` reads that head as carrying the same change.

⛔ **A step that could not be run is named as not run, with why.** The check is then put as one
whose steps were not all exercised, and says which. It is never put as though every step had been.

**The ask carries:**

- the change's address, by
  [§ The loop](03-the-loop.md#the-ask-names-the-change-by-its-address-on-the-host);
- where the stack is running;
- the steps to repeat;
- what the procedure's own run observed.

The person's answer is recorded as § 13 states.

The stack stays up until the tree is released, so the person tests against the same running copy.
The release stops it, by the teardown above.

### The running change as the role found it, and a step it cannot take

This holds whether or not a target is configured. It was measured on 2026-12-15 (#732). A
finishing pass drove the change's plan, and its failure tests left the project's stack stopped,
which the session was refused to start again. The `human_verification` question then asked the
person to start the stack and check the bot. The stack was still down when the answer came back, so
the answer could not be recorded and the check was put again: three prompts for one change.

⛔ **The running change is put back as it was found before any check a person answers is put.**
Whatever a role's own plan run or tests stopped, started or changed in it — a stack, a service,
their data — is returned to the state it was in before the run, and that state is read back. A
target the try-it carrier starts for the check is that state, and stays up as above.

⛔ **A step the session is refused is handed to the person on its own, before the check, and is
never part of the check's question.** The role names the step, why it is needed and how to confirm
it, and asks once. It then reads the result back itself, and only a reading showing the change as it
was found lets the check be put, once. A reading showing the step not done puts the step again, not
the check.

The enforcement carrier holds the shipped text, not a question composed at run time: a skill
sentence folding a setup step into a person-answered check's question reddens its suite.

### The running change a review drives its plan against

This holds whether or not the item keeps a ledger. It was measured on 2026-12-18 (#760). A
reviewing pass on a change whose item kept no ledger, in a project stating `target: none`, was told
to drive the plan against the running change and not where that change comes from. It ran the
backend and frontend on the host and took its database from the main checkout's stack, so two
changes under test at once would share one database and the host's ports. The project's own
per-tree stack went unused. The branch was cut from a tag older than that stack, so the tree had
none to start, and nothing said so.

⛔ **The running change has one source, the target this facet names.** The reviewing role starts it
through the carrier below, from the item's tree at the change's head, and drives the plan against
that running copy and nothing else.

- **Under `none`, a plan item that needs a running change is not run.** It is reported as one the
  review could not run here, with `try_it.target` named as what would make it runnable. ⛔ It is
  never run against a launch the role composes: a process on the host's ports, or a service, a
  container or data belonging to another tree.
- **A start the item's tree cannot take is reported as that.** This covers a target whose mechanism
  is absent on the branch, and one that does not come up from the tree. The report gives the exit,
  the end of what the start printed, and what would make it runnable, such as the mechanism landed
  on that branch. No plan item that needs the running change is run.

A plan item that needs no running change, such as a command over the tree or a read of a file, is
run as before. The carrier reads `--for review` and words each answer for the reviewing role, so
the stop under `none` names the key and not `human_verification`.

### The try-it carrier, and what it holds

`plugins/mjolnir/scripts/try_it.py` is the one carrier.

| subcommand | what it does |
|---|---|
| `decide` | says whether a target is configured, and what it is. Every subcommand exits 3 where none is. With `--tree`, its services carry the addresses resolved for that tree |
| `start` | stands the target up from a tree, refusing a live target and a tree not at the change's head, and prints the addresses resolved for that tree |
| `form` | prints the run record's format |
| `check --file` | holds a run record to this section, then prints the comment the change carries and the question the person is asked, naming the addresses resolved for its tree. The comment opens on the run's marker, which the carrier owns and reads back for the merge guard and the merge ask |

`decide` and `start` take `--for finish` or `--for review`. The default is `finish`. The option
changes the wording of an answer and nothing that it holds.

The carrier runs no step itself: which steps exercise a change is the role's reading of it. What the
carrier holds is that the record is complete. That means a head that is the tree's, the project's
steps present as stated, a write with its restoration, and a step not run with its reason.

What was measured: the carrier's own suite, and the questions one project's finishing passes put,
which named its first tree's addresses (#822). No project states a `resolve` yet, and this
repository has no deploy target to state.
