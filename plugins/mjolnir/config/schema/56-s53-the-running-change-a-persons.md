## 53. The running change a person's verification is handed with

```yaml
try_it:
  target: none             # default
  services: []             # default
  steps: []                # default
  addresses: null          # default
```

The vocabulary an entry of the two lists draws on, stated under the key it belongs to, as
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes) states its own:

```yaml
try_it:
    services:
      name:     "<the service, as a person would call it>"
      address:  "<where it answers once the target is up; absent where `addresses` is stated>"
    steps:
      name:     "<the step, in a few words>"
      kind:     read | write | refusal | edge | visual
      command:  "<the whole command a person runs to repeat it>"
      expected: "<what a working change answers>"
```

[§
13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)
defines `human_verification` as a check only a person answers, recorded with who answered. Nothing
made the procedure exercise the running change before that check was put. So the question a person
got was *have you verified the change?*, with nothing running and no steps to follow, and the
person's test was the first time anyone ran the change. Where a project carries a target that is not
live and that none of its tiers stands up, a session asked for the running system can, without this
rule, start it, run only the reads, and hand over steps that also cover writes and refusals.

⛔ **The person's test comes after the procedure's own, never in place of it.** Where this facet
names a target, the finishing role does all of the following before it puts `human_verification`,
on its own or carried by [the merge offer](10-s7-carrier.md#a-done-check-a-person-answers-holds-the-merge-before-the-ask-does):

- stands the change up on that target;
- runs every step it is about to hand over against the running copy;
- returns what the run changed to its prior state;
- writes the run onto the change.

The ask then carries the same steps for the person to repeat, beside what the procedure's own run
observed.

### What the project states

| key | what it states |
|---|---|
| `target` | `none`, the default, or the `name` of one of § 33's targets. Under `none` the check is still put, with the facts `decide` prints, by the next subsection |
| `services` | each service the target stands up, by `name` and the `address` it answers on, so the ask says where the stack is running. Where `addresses` is stated, by `name` alone |
| `steps` | steps every run includes, whatever the change, such as a health read. The change's own steps are the finishing role's to write, and they are added to these. A record carries each one as stated here: its kind, its command and what it should answer, not only its name. A command may write `{address:<service>}` for a service's address, which is the tree's own where `addresses` is stated |
| `addresses` | `null`, the default, or a command printing, for the tree named in `MJOLNIR_TREE`, one line per service: its `name`, a tab, and the address it answers on for that tree. It runs at the main checkout, as § 10's commands told the tree do, and returns within 10 seconds. Stated, it is the one source of every address: a `services` entry carries `name` alone, and an `address` beside it is refused. Unstated, each entry's `address` is read as written |

⛔ **The target is one a session may stand up alone, from the item's tree, with a command that
returns.** It is refused unless its entry states `not_live: true` and `invoke: command`. A live
target is reached by an act somebody cannot take back, by § 33, so it is never started for this. A
dispatch or a handover by hand stands up nothing in the tree the change is in. The entry is also
refused where it states a `background` run, or a `tree` condition holding the deploy other than
`clean`. The start's own condition is the item's tree, clean and at the change's head, and a target
asking for the primary checkout, a branch or a remote tip asks for a tree this start does not stand
in. A command that never returns is not a stack this start can tell came up.

A target serves three readers: `human_verification`, the plan a review drives, below, and the copy
[an item's end-to-end scenarios](34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened)
run against before the change is opened. So one stated beside no `human_verification` entry in
`done:` loads, and serves the other two.

⛔ **Stopping the stack is § 10's, so this facet names no stop of its own.** A target is refused
unless the project states
[§ 10's `teardown`](13-s10-branch-model.md#the-teardown-a-removal-runs-first) and
[`resource_up`](13-s10-branch-model.md#the-resource-a-tree-started-and-the-removal-it-holds). The release runs the
teardown before it removes a tree, and keeps the tree while `resource_up` still prints what it
started. So the stack is stopped before the tree goes, and a stop that did not take keeps the tree
rather than orphaning the stack. A second stop command here would state the same fact twice.
Under a target, `services` is required. Under `none`, `services`, `steps` and `addresses` are
refused by name, since nothing would read them.

### The address a tree's stack answers on

A project may run one stack per tree, each tree on its own ports. The addresses the configuration
states are then one tree's, and a question built from them for another tree names a stack serving
another change.

⛔ **Every address a run names is the tree's own.** Only the project knows how a tree is placed on
its ports, so the procedure asks it through `addresses`, told the tree as § 10's commands are, and
assumes no slot scheme of its own. `start` and `check` read it for the tree they are handed, and
the question, the comment and a visual step's page name those addresses. A command that fails, does
not return, prints a line with no tab, names a service `services` does not carry, or omits one it
does carry is refused, exit 1, so no address is read as some tree's by default. A standing step
naming `{address:<service>}` is run and handed over with the tree's address in its place, so its
command, written once, serves every tree.

⛔ **Where the project states no `addresses`, the question and the comment say the addresses they
print were not read for the tree.** They are each service's as `services` states it, which is one
tree's: without it a tree on another slot is handed the first slot's addresses with nothing saying
so. The line keeps its place among what runs, and carries the clause after the addresses.

### A visual change, and the design it is read against

A page built from design frames is read against those frames at each width its criteria state. A
question that gives the stack's addresses and the steps and names no frame leaves the person nothing
to compare the page with.

⛔ **A change whose result is read by eye against a design carries that design into the check.**
The change is visual where any of these holds:

- a criterion or a plan line reads the result against a design;
- the item links a design file;
- a document the project keeps, such as its readme or its practice record, names a design
  source for what the change touches.

The run then carries one step of kind `visual` for each page and width a person reads, and each
such step carries either of two fields:

- `design`: pairs, one for each page at a width, each naming the page, the width and the frame it
  is read against, one to one;
- `no_design_because`: that no design source exists for it, and why.

A visual step changes nothing, so it counts with the reads. The ask pairs each page's address with
its frame, in a group of its own after the steps, so the person opens the two side by side. Under
`none` the lines `decide` prints are kept as printed, and the role adds the same pairs as a group of
their own: among the merge offer's facts, or before the ask of a check put alone.

### A value left to fill in, a value withheld, and a step run by another route

A step whose command is a chat command followed by `<the contact>`, run against a real contact and
posted that way, does not tell the person what to send. The role cannot write the name either, where
the project bars personal names from what it publishes. And where the role ran the step by another
route, the command it hands over may fail as written.

⛔ **A command with a value left to fill in is refused.** `check` names the step and the
placeholder, such as `<the contact>`. The role writes the real value, or withholds it as below. A
shell redirection is no placeholder. Where a text reads both ways the refusal says how to write
the redirection, and which forms are read is the carrier's.

⛔ **A value the change may not carry is withheld, with the reason.** The step's `withheld` names
the placeholder standing in its command, the real value and why. Every other field of the record
writes the placeholder.

- **The comment** shows the placeholder and says the value is withheld and why. It never carries
  the value: one that would is refused, by step and placeholder, and never rewritten.
- **The question** carries the whole command with the real value in it. ⛔ It is put to the person
  in the session and written nowhere else.
- **Nothing else published or committed carries it either**, the recorded answer to the check
  included: where the person's words hold the value, the record writes the placeholder. The
  carrier writes no file, and the run record, which holds the value, is kept outside every tree.

The carrier finds the value as written, in any case or spacing, and in the encodings an address, a
JSON text or markup gives it. A part of it or an inflected form is the role's to look for before
the comment is posted.

⛔ **A step run by another route than its command names that route**, in `ran_by`, and both the
comment and the question say so. A step without `ran_by` states that it was run by the command the
person is given.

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
Where the run is too long for the question, the question says how many were not, and the message
before it says which.

**The ask carries:**

- the change's address, by
  [§ The loop](03-the-loop.md#the-ask-names-the-change-by-its-address-on-the-host);
- where the stack is running, at the tree's own addresses;
- the steps to repeat, each command whole, by
  [the subsection above](#a-value-left-to-fill-in-a-value-withheld-and-a-step-run-by-another-route);
- for a visual step, each page at its width beside the frame it is read against;
- what the procedure's own run observed.

The person's answer is recorded as § 13 states.

The stack stays up until the tree is released, so the person tests against the same running copy.
The release stops it, by the teardown above.

**Under `none` the check is still put, and nothing is stood up for it.** With no target, a question
that does not say so leaves the person not knowing what the interface they would read is serving: a
deploy from the item's tree may already have handed a shared stack back to the main checkout. And
nothing stops a session asked to stand the change up from starting a stack no key names, except the
rules here.

- ⛔ **The finishing role composes no launch, and stops or starts nothing to stand the change up.**
  What a person stands up by their own means is theirs; the procedure states only what it read.
- **The question names what is running and from which tree**, read through § 10's
  `resources_running` where the project states it and said to be unread otherwise, never assumed.
  It says no target is configured, that the procedure stands nothing up, and that `try_it.target`
  is what would make the change runnable here. `try_it.py decide --for finish --tree --change`
  prints it, as `question` for a check put alone and without its ask as `facts` for the merge offer.
  Where that is too long for the question, the question says that no target is configured and that
  what is running is in the message before it, and that message holds the rest. Neither is reworded,
  and only a visual change's design pairs are added, as a group.
- ⛔ **A person asking, at that check, for the change to be stood up is answered with the same
  statement and the key**, never with a launch.

This is #760's ruling carried over whole, with one difference: the review's plan item is the role's
own and is not run, while `human_verification` is the person's, who can stand the change up by means
no role is asked to take. So the check is put rather than stopped.

### The running change as the role found it, and a step it cannot take

This holds whether or not a target is configured. A pass that drives a change's plan can leave the
project's stack stopped by its failure tests and be refused the start of it. A `human_verification`
question that then asks the person to start the stack and check the change in one is answered with
the stack still down, so the answer cannot be recorded and the check is put again.

⛔ **The running change is put back as it was found before any check a person answers is put.**
Whatever a role's own plan run or tests stopped, started or changed in it — a stack, a service,
their data — is returned to the state it was in before the run, and that state is read back. A
target the try-it carrier starts for the check is that state, and stays up as above.

⛔ **A step the session is refused is handed to the person on its own, before the check, and is
never part of the check's question.** The role names the step, why it is needed and how to confirm
it, and asks once. ⛔ A step that would start something a § 10 exclusive resource covers is handed
over as the project's claiming call — each `claimed_by` route, with the probe's current holders,
as `enforce.py held` prints them — and never as a bare command, by
[§ 10](13-s10-branch-model.md#what-a-role-may-do-to-what-an-exclusive-resource-covers): a start
the person runs outside that call takes no place, and the queue does not see it. The role then
reads the result back itself, and only a reading showing the change as it was found lets the check
be put, once. A reading showing the step not done puts the step again, not the check.

The enforcement carrier holds the shipped text, not a question composed at run time: a skill
sentence folding a setup step into a person-answered check's question reddens its suite, and so does
one that under `none` stands the change up, or stops or starts what an exclusive resource covers
outside a claiming call.

### The running change a review drives its plan against

This holds whether or not the item keeps a ledger. The failure it prevents: a reviewing pass under
`target: none`, told to drive the plan against the running change and not where that change comes
from, runs the parts on the host over the main checkout's stack, so two changes under test at once
share one database and the host's ports. A branch cut from a commit older than the project's own
per-tree stack has none to start, and nothing would say so.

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
| `decide` | says whether a target is configured, and what it is. Every subcommand exits 3 where none is. Under `none`, with `--for finish`, `--tree` and `--change`, it also prints `listing`, `running`, the `question` `human_verification` is put with alone, and its `facts` for the merge offer |
| `start` | stands the target up from a tree, refusing a live target and a tree not at the change's head, and names the services at that tree's addresses |
| `form` | prints the run record's format |
| `check --file` | holds a run record to this section, then prints the comment the change carries, the `question` the person is asked and its `facts` for the merge offer, all at the tree's addresses. The comment opens on the run's marker, which the carrier owns and reads back for the merge guard and the merge ask |

Where the whole is longer than the question tool shows, `question` names the change and says in one
line that the steps, or what is running, are in the message before it. `facts` is always whole, and
is written in that message. The two together then carry what the ask carries, a withheld value
included.

`decide` and `start` take `--for finish` or `--for review`. The default is `finish`. The option
changes the wording of an answer and nothing that it holds.

The carrier runs no step itself: which steps exercise a change is the role's reading of it. What the
carrier holds is that the record is complete. That means a head that is the tree's, the project's
steps present as stated, a write with its restoration, a step not run with its reason, a visual
step with its design pairs, each page at one of the tree's addresses, or its reason for none, and
what is held about
[a value left to fill in](#a-value-left-to-fill-in-a-value-withheld-and-a-step-run-by-another-route).
Whether a change is visual is the role's reading, which no carrier can take: it holds the step the
role marks `visual`.

What was measured: the carrier's own suite only. No live run was taken, and this repository has no
deploy target to state.
