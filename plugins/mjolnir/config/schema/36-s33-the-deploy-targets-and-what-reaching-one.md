## 33. The deploy targets, and what reaching one invokes

```yaml
deploy:                        # the targets this project deploys to; required
  - name: staging
    not_live: false
    invoke: command
    command: "<the whole command>"
    code_root: app             # § 1's name for the repository this target's act is in; see below
    command_root: api          # § 1's name for the root it runs in; omitted where it is the code root
    requires: ["<a precondition the command does not check itself>"]
    advances: deployed
    batch: "<a command answering which of the items handed to it this deploy carries>"
    grouping: release_scope    # § 4.8's name for the set this target publishes; `none` where it publishes none
    requires_role: accepted    # § 4.2's role every item in that set must already hold; `none` where none is required
    publishes: false           # whether reaching this target marks the grouping released
  - name: local
    not_live: true
    invoke: command
    command: "<the whole command>"
    code_root: site            # a second target in the project's other repository
    advances: none
    grouping: none
    requires_role: none
    publishes: false
```

The vocabulary an entry draws on, stated under the key it belongs to — the device
[§ 32](35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards) already uses, because a member of a list sits at no path a
marker can reach:

```yaml
deploy:
    name:         "<the word a deploy of this target is asked for by>"
    not_live:     false
    invoke:       command | dispatch | by_hand | not_implemented
    reason:       "<why nothing reaches this target yet, where the shape is `not_implemented`>"
    command:      "<the whole command, where the shape is `command`>"
    code_root:    "<a name § 1's `roots.code` carries — required where it carries several>"
    command_root: "<a name that root's own `command_roots` declares>"
    workflow:     "<a name § 2's `checks` is keyed on, where the shape is not `command`>"
    ref:          "<the ref a dispatch is made against>"
    inputs:       "<the typed inputs this target always sends, as a mapping>"
    choices:                   # a list; one entry per input a run may choose
      name:       "<the input's name>"
      values:     "<the allowed values, as a list of strings>"
      default:    "<the value a run that chooses nothing takes>"
      joined_by:  "<what joins several values, where a run may choose more than one>"
      warnings:   "<a value, mapped to what the go says about choosing it>"
    tree:                      # a list; one entry per condition the tree is held to
      condition:  clean | on_branch | at_remote_tip | primary_checkout | at_commit
      holds:      deploy | advance | both
      branch:     "<the branch the tree must be on, where the condition is `on_branch`>"
    requires:     "<§ 16's list, cited there and not restated>"
    background:                # a block; omitted where the command is run in the foreground
      log:        "<the file the run's output is written to, relative to the directory the command runs in>"
    advances:     "<one of § 4.2's own roles, read there — or `none`>"
    batch:        "<a command handed identifiers on its input, printing the ones this deploy carries>"
    grouping:     "<a grouping § 4.8 carries, by the name that facet keys it on — or `none`>"
    requires_role: "<one of § 4.2's own roles, read there — or `none`>"
    excludes:                  # a block; omitted where this target leaves nothing out
      labels:     "<the labels that leave an item out of this target's sets, as a list>"
      types:      "<the § 4.1 types that leave an item out of them, as a list>"
    publishes:    false
    live_data_step: "<§ 35's block, stated there and not restated>"
    advance_requires:
      tier:       "<a § 31 tier, by the name `test_tiers` keys it on>"
      reading:    "<a reading the project's own verification reports under>"
    after_verified:            # a list; one entry per step, run in order once the verification is clean
      name:       "<the name a step's outcome is handed back under>"
      command:    "<the whole command; it may place {deploy:commit}, {deploy:target}, {deploy:grouping} and {choose:<name>}>"
      performed_by: procedure | human
    figures:                   # a list; one entry per check whose figures the reply carries
      check:      "<the check's name, as the verification reports its outcome>"
      reads:      "<a command printing that check's figures, one `<name> <number>` per line>"
      names:      "<the figures that check is expected to report, as a list>"
      bounds:                  # a list; one entry per figure allowed to decide anything
        figure:   "<one of `names`>"
        min:      "<the least value that keeps the check's outcome>"
        max:      "<the greatest value that keeps it>"
```

The last of those is a block, and what it is read for is
[§ 35](38-s35-the-live-data-step-a-deploy-performs-and.md#35-the-live-data-step-a-deploy-performs-and-the-rails-it-is-performed-under)'s, as
`requires` is § 16's and `advances` is § 4.2's. A target that writes to a live store carries the
part of reaching it that cannot be undone; a target that does not omits the key, which § 35 states
is the ordinary case.

[§ 29](32-s29-the-hosts-run-operations.md#29-the-hosts-run-operations) states what a role may do with a run and
[§ 4.2](07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer) states who may write a status; this section
states what a *target* is. It states no host, no service, no credential, no build step and no health
check — each is [the boundary](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)'s middle column read against this role, and local to a project
([the reasons](../../../../docs/configuration-surface/36-what-a-deploy-role-has-to-do-and-what-its.md#what-a-deploy-role-has-to-do-and-what-its-targets-differ-in)).

⛔ **The key is required, so a configuration that does not state it stops loading** —
[§ 1](04-s1-roots.md#the-surface-is-resolved-beside-the-configuration)'s case of a change that makes a key
required: the absent form is `[]`, written into every configuration this repository carries, and
configurations outside this repository are refused until each writes the key. `[]` is the behaviour
of no target to name: the role stops with this key named and nothing is deployed.

The key is a list and not a block because every fact here is a target's rather than a project's. A
project may carry more than one target, and two of its targets need not agree on what is invoked,
what it advances, or whether it is live.

One name answers for one target across the whole list, `name` being the word a deploy is asked for
by: two entries carrying one name leave the ask undefined, so the second is refused with the entry
that already carries it named.
[§ 31](34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all)'s `refused_on` resolves a name
against this list.

The list is the project's while the repository is the entry's — see [`Which repository a target's
act happens in`](#which-repository-a-targets-act-happens-in) below. The filter that decides which
subset of a grouping a target advances is likewise the entry's:
[`Publishing a grouping`](#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target)
below, stated in the same fence as the rest.

### Which target, and what makes one live

⛔ **A target is live unless the configuration says it is not**, and the key is written in the
negative for that reason. `not_live` is the inversion
[§ 21](24-s21-a-command-that-could-open-a-session-on-a.md#the-machines-named-are-the-ones-that-are-not-live) makes for the machines a session opens a
shell on: a key naming what *is* live goes quiet the day somebody adds a target and does not
classify it.

The key is required of every entry rather than defaulted. A default is marked on the surface or it
is a second copy of a rule in a reader ([§ The file itself](02-the-file-itself.md#the-file-itself)), and a marker inside
the entry fence above would sit on a path whose parent is a list. A project that never looked and a
project that decided would otherwise read identically, which is [§ 2](05-s2-code-host.md#2-code-host)'s
absence-of-signal rule.

`not_live` decides whether the deploy is the person's act, which is the only test
[§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask) admits for an ask. ⛔ **A live
target is reached by an act somebody cannot take back, so the go is asked for per deploy, for this
deploy**, with a previous one clearing nothing. A target the entry states is not live is a stack the
session is the only user of: the act is nobody else's, and a question there is the interruption
§ The loop retired.

Inside a run of [§ 63](70-s63-the-check-and-fix-of-a-deploy.md#the-fix-the-new-deploy-and-the-go)
the target is deployed once for each round of fixes, and each of those deploys is one this rule asks
about: the person's start of the run is no go, and a go given for an earlier round is none for this
one. Outside one the rule is the same, for the one deploy that was asked for.

One exception is the act's: a `dispatch` carries a go wherever it is made, because
[§ 29](32-s29-the-hosts-run-operations.md#a-dispatch-and-a-re-run-are-the-only-writes-and-each-carries-its-own-go)'s refusal sits on the operation and reads nothing here.

A target free to run is a machine the session is the only user of, which is what the word means
here: a staging environment other people use is asked about, so *not production* is not the test and
the surface does not offer it as one.

### The three shapes a target is reached by

`invoke` states which; a project whose deploy is one script is one case of the table below. A
project may have no script in the repository at all, its deploy being a configuration a hosted
service executes or a run the host makes, and one that has a script may run several commands.

| `invoke` | what the role does | what the entry states |
|---|---|---|
| `command` | runs it, in the root `command_root` names, with [each choice](#a-choice-made-for-one-run-and-how-its-value-reaches-the-target) put in its place | `command`, and `command_root` where it is not the code root |
| `dispatch` | asks [§ 29](32-s29-the-hosts-run-operations.md#the-run-operations-and-what-each-absence-does) for one, against `ref`, sending `inputs` | `workflow`, `ref`, `inputs` |
| `by_hand` | runs nothing, names the workflow, the ref and every input, and **reports no deploy made** | `workflow`, `ref`, `inputs` |
| `not_implemented` | runs nothing, and **stops with the entry's `reason`** wherever the target is asked for | `reason`, and nothing beside its `name` |

`by_hand` is a project's ruling about who may perform the act and never the port's absent case. § 29
already states what a role does where `dispatch` is unavailable, and the words are the same; what
differs is that this is configured — an act that spends a version for ever may belong to a person,
and a role that dispatched it anyway would be overriding that project's own rule with a capability.

⛔ **`not_implemented` is a target the project has named and nothing reaches yet**, and it is a
shape rather than an omission because the two read differently to whoever asks: a target left out
of the list answers a deploy of it as a name the project does not carry, and the person asking
cannot tell a planned target from a misspelled one. ⛔ **The entry carries its `name`, `invoke` and
a non-empty `reason`, and every other key is refused with its own name** — a command, a batch, an
advance, a grouping and a liveness each describe how the target is reached, and a target nothing
reaches has no answer to any of them, so a value written there would be a fact nothing reads.
⚠️ **`not_live` included**, though every other shape requires it: whether a target is live is
stated when it is implemented, which is the edit that replaces this shape with one of the other
three. Asking for such a target — to deploy it, to read its batch, to advance its items — stops
with the reason, and the reader lists every one among what is unavailable, so the target is named
before anybody asks for it. ⚠️ **`reason` is read beside no other shape**, and is refused there by
the rule below.

`inputs` is the inputs this target *always* sends; an input a run may choose is
[`choices`](#a-choice-made-for-one-run-and-how-its-value-reaches-the-target)' instead. The host's
own default for an input can be the wrong one: unsent, the run builds the branch production serves
from a workflow dispatched off another, and reports success throughout. The hazard is an input
omitted, which is why the always-sent set is configuration.

A command is stated whole and the procedure supplies no part of it, by
[the boundary](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls), and the root it runs in
is [§ 1](04-s1-roots.md#a-command-root-is-not-a-code-root)'s. A `command_root` this project does not declare is
refused at the load, exactly as § 17's list is.

⛔ **A key an entry states that the shape never reads is refused with its own name, in both
directions** — a key the shape wants and the entry leaves out, and a key the entry carries and the
shape never looks at (a ref beside a command that takes none). A key this section does not declare
at all is refused the same way, by the rule [§ 1](04-s1-roots.md#a-command-root-is-not-a-code-root) states for a
named root's blocks.

### A choice made for one run, and how its value reaches the target

`choices` declares every input a run may choose, so one target covers every combination of them.
Each entry states its `name`, the `values` it may take and the `default` a run choosing nothing
takes. The key is omitted where a run chooses nothing, and such a target is read and invoked exactly
as one was before the key existed.

| the key | what it states | what is refused where it is written |
|---|---|---|
| `name` | letters, digits, `_` and `-`, opening with a letter or `_` | a name another choice carries, and a name `inputs` always sends |
| `values` | a list of strings, each on one line | a value written twice, and one that is not a string — a word the file format reads as a boolean or a number is quoted |
| `default` | one of `values`; a list of them where `joined_by` is stated | a default outside `values` |
| `joined_by` | that a run may choose several values, and the text between them | an empty one, and one that appears inside a value |
| `warnings` | what the go says when a value is chosen | a value the choice does not carry |

⛔ **A selection is resolved by the reader, before the go, and nothing outside the declaration is
resolved at all.** A choice the target does not declare, a value it does not allow, one value where
several were handed to a choice stating no `joined_by`, and a value named twice are each a stop
naming what is allowed. Several values are joined in the order `values` states them, whatever order
they were handed over in, so one selection has one spelling.

**How a value reaches what is invoked:**

| `invoke` | where the value goes |
|---|---|
| `command` | in place of `{choose:<name>}`, everywhere the command carries it |
| `dispatch` | as a typed input of that name, beside the ones `inputs` always sends |
| `by_hand` | named with the workflow and the ref, as every input is |
| any shape, for a choice a live data step's side places | as the side that step's phases fall on, [§ 35](38-s35-the-live-data-step-a-deploy-performs-and.md#a-side-chosen-for-one-run-and-the-go-that-names-it)'s — and on a `dispatch` or `by_hand` target, as no input |

⛔ **On a `command` target a value is held to words a shell reads as themselves, and that is the
quoting.** Every value and every `joined_by` is ASCII letters, digits and `_ . / : @ % + , = -`, and
a value opens with a letter, a digit, `_`, `.` or `/`; anything else is refused at the load. It is
not quoted at the substitution, because a command may already place the word inside quotes and
[§ 1](04-s1-roots.md#a-command-root-is-not-a-code-root)'s form may place the whole command inside another: quotes
added here would close those. A value needing a space is a word the project's own command maps.

The command and the declaration agree in both directions: a declared choice neither the command nor
a live data step's side places would be shown in a go and reach nothing, and a placed name no choice
declares would reach the shell as written. Each is refused with the name. A choice reaches
`command`, `batch`, a step's `command` under `after_verified`, and a live data step's `order` and
`sides`, and no other key of the entry: a placement written anywhere else, a live data step's own
commands included, is refused too. One `batch`
places is held to the plain words above whatever the target's shape, since
[the batch](#what-the-batch-command-is-handed-and-what-its-answer-is-matched-against) runs in a
shell on every shape. `batch` need not place a choice, and a name it places that no choice declares
is refused.

The go shows every choice with the value taken, whether it was chosen or is the default, and every
warning declared for a value taken. A go is for the values it showed: a different selection is a
different deploy and is asked for again. On a target stating `not_live: true` there is no go, and
the values and their warnings are in the reply.

### What runs before the target is confirmed, and what it may not do

⛔ **The preflight writes nothing.** It reads the tree and holds it to what the entry's
[`tree`](#what-the-tree-must-be-for-the-deploy-and-for-the-advance) states, it reads the target's
stated preconditions and whatever the project's own command checks for itself, and it stages
nothing, checks nothing out and touches no machine: several sessions stand in one checkout, and a
deploy needs no working tree of its own.

`requires` is [§ 16](19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)'s list
and this facet writes no second grammar for it. What a target's entry does with it is name it: a
precondition the command does not check itself — a credential file the repository may not hold, a
client library, a provisioned host. ⛔ **An absent one is a stop naming it, and never an empty file
written over a working one**: a store that is by construction outside the repository is
[§ 28](31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)'s shape, and a missing source is a named
absence.

What is about to be invoked is established before the target is confirmed, so a stop here is earlier
than the go. A command that is not there, a `command_root` that cannot be entered, a workflow the
host's registry does not carry: each stops the deploy with the thing named. ⚠️ **The registry case
is not the file being absent** — a renamed workflow present on the dispatched ref and absent from
the host's own registry is refused by the host, so presence on the ref is necessary and not
sufficient.

A target's first irreversible write may precede its own gate. Such a target advances a long-lived
branch before anything else runs, because the run it is about to start asserts the released commit
is contained in that branch and refuses otherwise — with the version already spent. That write is
the project's step and not the preflight, and what the surface asks of it is that the window it
opens is named, and that a failed deploy is not repaired by moving the branch back.

### What the tree must be, for the deploy and for the advance

`tree` states what the tree a deploy runs from must be, and each condition says what it holds. The
key is omitted where nothing is required of the tree, and such a target reports what is uncommitted
and holds nothing on it — the behaviour every target had before the key existed.

| `condition` | met where |
|---|---|
| `clean` | git reports no change in the tree — staged, unstaged or untracked; what the tree ignores is not read |
| `on_branch` | the branch checked out is the one `branch` names |
| `at_remote_tip` | the tree's commit is its branch's upstream as last fetched; a branch with no upstream does not meet it |
| `primary_checkout` | the tree is the repository's primary checkout rather than a linked tree |
| `at_commit` | the tree's commit is the one the invocation names; an invocation naming none does not meet it |

| `holds` | a condition not met |
|---|---|
| `deploy` | stops the deploy in the preflight, before any go is asked for, and nothing is invoked |
| `advance` | lets the deploy run and holds every item's advance, the grouping's mark included |
| `both` | does both |

⛔ **The vocabulary is closed, and a condition outside it is refused where it is written**: each word
is a reading the carrier knows how to take, and one it cannot take would hold nothing. A project may
stop its deploy on these readings where another lets the deploy run and holds the advance — so what
a condition holds is the entry's to state, and neither is derived from liveness. `branch` is stated
where the condition is `on_branch` and refused beside any other, and one condition stated twice is
refused.

The tree is the directory the target's command runs in, and only a `command` target states one. A
`dispatch` or a `by_hand` target is built by the host from `ref`, so `tree` beside either is
refused with the shape named.

⛔ **The reading writes nothing, and that includes git's own bookkeeping.** No fetch, no pull, and
the index is not refreshed as a side effect of reading it. So `at_remote_tip` is read against
the upstream as last fetched, and the report says so: bringing the tree up to date stays the
project's own command, run before the deploy is asked for.

A condition not met names itself and what it held — the condition, what the tree held instead, and
whether the deploy or the advance is what it stops. ⛔ **A condition that could not be read is not
met**, by [§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish).

A condition that holds the advance is read twice: in the preflight, so the go shows that no item
will move, and again where the advance is made, for the reason
[`The batch`](#the-batch-and-the-two-ways-of-assembling-one-that-are-wrong) reads an item's role
there: a command that changed the tree changes the answer.

### The batch, and the two ways of assembling one that are wrong

`advances` is one of [§ 4.2](07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer)'s roles, or `none`, and
a role no status maps is refused with the key named — [§ 32](35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards)'s
refusal for its own `to_role`, for the same reason: an advance to a role this project has no status
for is a move with nowhere to land. A target may be one that must advance no item, so `none` is a
value a project states.

The writer is not checked here; that is left to the port. § 4.2's guard is on the ask, it names the
writer in its refusal, and `never` is a legitimate configuration in which the move is reported
rather than made — so a reader that demanded `writer: deploy` would refuse a project whose
credential is a person's own account, on a target it really does deploy.

The role an item must already hold is derived and not a second key: it is the status immediately
before `advances` in § 4.2's own order. It holds for a project whose ladder has no deployed status
at all too, whose target steps an item straight from code-landed to terminal. A project whose batch
is drawn from further back would make it a key. `requires_role` is not that key: it is a bar over
the publishing set rather than the role the batch is drawn from, and what it changes is whether a
short item holds the whole target — [`Publishing a grouping`](#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target) states the distinction where it
states the key.

⛔ **`batch` is a command, and the batch is what it returns intersected with what the tracker says
now.** The command is handed the identifiers
[below](#what-the-batch-command-is-handed-and-what-its-answer-is-matched-against) states and answers
which of them this deploy carries; the item's role is read from the tracker where it is advanced and
never from a value read earlier, which is [§ 32](35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards)'s rule. An
identifier the command returns whose role is something else is named and not advanced.

⛔ **The command is asked whether an item's code is in what is being deployed, and never what changed
since the last deploy.** A range answers *no* for an item whose code landed earlier and whose role
has since moved back — the item [§ 32](35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards) exists to catch.

Neither half alone is the batch. The tracker's answer alone advances an item whose code never
reached what was deployed. The command's answer alone advances an item the tracker no longer holds
in that role. And nothing here checks the command, which is [§ 12](15-s12-ordering.md#12-ordering)'s position for its own: the
surface states what the command is asked, and the role names what the command was handed — and,
where the tracker could not be read, says that the command is the batch's only source of candidates,
so that *nothing owed* and *nobody looked* are not one sentence.

### What the batch command is handed, and what its answer is matched against

The command is run once per purpose, and the purpose decides which identifiers it is handed. Each
run hands it the identifiers on its input, one per line, in the directory `command` runs in on a
`command` target and at the code root on any other; it prints the identifiers this deploy carries,
one per line, a leading `#` read as no part of one.

| purpose | run where the entry states | handed | what it returns is |
|---|---|---|---|
| `advance` | an `advances` role | every item the tracker holds in the role immediately before `advances` — the role above derives | the batch, before the role is read again where each item is advanced |
| `precondition` | a `requires_role` role, with `grouping: none` | every item the tracker holds in a role short of `requires_role`, in § 4.2's own order | the items holding the target: short of the bar, and carried by this deploy |
| `report` | neither | nothing | what the deploy carried, reported and advanced nowhere |
| `check` | any role or none: a deploy never runs it, and [§ 63](70-s63-the-check-and-fix-of-a-deploy.md#63-the-check-and-fix-of-a-deploy-repeated-until-no-defect-is-left)'s run asks for it by name | every item the tracker holds, in whatever role, accepted ones included | every item the target serves, whichever deploy brought it |

A bar over a grouping is never this command's to answer: the grouping's own items are that set, as
[`Publishing a grouping`](#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target)
states, and the command is run for the advance alone. ⚠️ **The precondition is handed what is short,
and never only what the advance draws from** — every item the advance draws from may already have
passed the bar, and a bar read over those alone holds nothing.

Both differences are named, in both directions, for every purpose that handed anything. An item
handed and not returned is in the role and not in what this deploy carries — named with its title.
An identifier returned and not handed is named and not acted on, and one the tracker holds and the
port could not place is named as unplaced, by [§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish).

**What the run hands it beside the identifiers**, each where the command places it:

| placed as | what reaches the command |
|---|---|
| `{deploy:target}` | the target's `name` |
| `{deploy:commit}` | the commit this deploy serves, as the run established it — an object name, seven to sixty-four lowercase hexadecimal characters |
| `{deploy:purpose}` | `advance`, `precondition`, `report` or `check`. ⚠️ A command that acts on the word has to know all four: one that refuses `check` exits other than zero, and the run that asked stops, naming the command and the purpose |
| `{deploy:grouping}` | the grouping value the go shows, by [its own rule](#the-grouping-value-a-targets-commands-are-handed) |
| `{choose:<name>}` | the value [the run's choice](#a-choice-made-for-one-run-and-how-its-value-reaches-the-target) takes — the one the go shows |

Every value is a word a shell reads as itself, for the reason a choice's is, so nothing is quoted at
the substitution: a placement § 33 does not state is refused at the load, a `{deploy:target}` on a
target whose name is not one plain word is refused there too, and a commit that is not an object
name is refused before anything runs. A command placing nothing and reading nothing on its input is
run as written, and its answer is matched exactly as any other's.

The tracker's half is read through [§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s
`search_items`, across every state, under a bound the carrier states, and each item is placed by the
port against `statuses`. A read at its bound is reported as possibly short. Where the capability is
absent the command is handed nothing, what it returns is the only source of candidates, and nothing
it left out can be named — said in those words, by the rule above. ⛔ **A read that failed is a stop,
and so is a command that exited other than zero**: neither is a batch that carried nothing.

### What a deploy verifies, and what it reports

⛔ **What the deploy returned is not what it delivered.** A command that exited zero, a build the
host reported successful and a run that concluded green are each a fact about the invocation —
[§ 29](32-s29-the-hosts-run-operations.md#a-dispatch-and-a-re-run-are-the-only-writes-and-each-carries-its-own-go) states this for a dispatch and it is
no different for a command. A green build can ship half of what it was asked for, a container can be
reported healthy while it refuses every request, and a suite can exit zero having run less than it
looks like.

What is verified is the project's and is named. A tier
[§ 31](34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all) classifies as needing a deploy
may be run after one, and which tiers a change launches is not this role's to decide — this role
reports which ran, by name, and reports a tier that skipped as *the gate did not run* rather than as
*the gate passed*.

A command finishing is not a step finishing, and a step still in flight is neither done nor failed.
The report says what was still running and on what readings. A step that failed holds the items
resting on it rather than the deploy.

The report names what it could not establish, by
[§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish). This role adds the list: every item the batch
left behind and why, every verification that was skipped rather than passed, every step still
running, and what the deploy left standing — a spent version, a branch ahead of what the target
serves, work queued behind the command that queued it.

### A run put in the background, and what is handed over while it runs

⛔ **`background` states that a target's command is run detached, and `log` states where its output
goes.** It is a block on a `command` target alone, a dispatch being a run the host already holds and
[§ 29](32-s29-the-hosts-run-operations.md#29-the-hosts-run-operations) already watches. The key is omitted where the command is run in
the foreground, and such a target is invoked exactly as one was before the key existed.

| the key | what it states | what is refused where it is written |
|---|---|---|
| `log` | the file the run's output and errors are written to, relative to the directory the command runs in, or absolute | a value that is not a non-empty string, and the block beside a shape other than `command` |

⛔ **The procedure performs the run and the project states only where its log is.** The command is
started detached, with its output written to `log`, and the status it exits with is written to a
file of its own. A log the command writes for itself is not this key: a command that put itself in
the background would end before its work did, which is the failure [`What a deploy verifies`](#what-a-deploy-verifies-and-what-it-reports)
already names.

It is for a deploy that runs in the background and hands over a command to follow its log. ⚠️ **What
it rests on has not been verified on a live deploy here.**

The run, in order, and each row is a rule:

| the order | what happens | what may not happen yet |
|---|---|---|
| 1. the start | the command is started detached; a record of the run is written to the store [§ 11](14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe) names, beside the target's name, before anything waits | a second start of a target whose recorded run reads as still running |
| 2. the hand-over | the person is given the log's path and a command that follows it | any wait. ⛔ The log is handed over **before** the role waits, so a person can follow a run the session is blocked on |
| 3. the wait | the record is read until the run has ended, for a bounded time per call; a call that reaches its bound reports the run still running | reading an outcome. ⛔ A run still running is neither delivered nor failed |
| 4. the outcome | the status the run exited with is read, and what [`What a deploy verifies`](#what-a-deploy-verifies-and-what-it-reports) reads follows from there | — |

⛔ **Nothing advances while the run is in flight.** The advance below, the `after` steps and the
grouping's mark each follow the outcome, and a run whose outcome could not be read holds all three
exactly as a run still running does.

⛔ **A run that ended with no status recorded is reported as lost, and never as delivered or
failed.** Its process is gone, or the number it ran under now belongs to another process, and
nothing wrote how it exited, which is
[§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)'s case: the record names the log, and what the
log says is a person's to read.

⛔ **A session that ends before the run does leaves the record behind, and the record is the report
of the run in flight.** It names the target, the command, the directory, the log, the process and
when the run started. A later session reads it before starting the target again, and reads the
outcome from it rather than starting a second run. ⚠️ **What it cannot carry is a machine other
than this one**: the process is read on the machine that started it, and a record read elsewhere
reports the run lost.

⛔ **The one consumer is `deploy_run.py`**: `start --target <name>` performs rows 1 and 2,
`wait --target <name> --up-to <seconds>` rows 3 and 4, and `status` reads every record in the
store without waiting.

### What an advance requires, and what holds it

Which verifications the advance of a target's items rests on is the target's own fact, and
`advance_requires` states it. Reporting a skipped tier as *the gate did not run* says what happened;
it does not say whether the items move. Without this key the move is made wherever the verification
came out *clean*, and no reading of that word separates a check that passed from one that never ran.

Each entry names one check, by exactly one of two keys:

| key | what the check is | what the load holds it to |
|---|---|---|
| `tier` | a [§ 31](34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all) tier the verification runs | a tier `test_tiers` states; under `carrier: none` every tier is refused, since there is none to name |
| `reading` | a reading the project's own verification reports under: an exact served commit, every service's image | a non-empty name; what the reading is, and how it is taken, is [the boundary](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)'s middle column and the procedure states none of it |

One name answers for one check across the list, so a tier and a reading carrying the same name, or
one name written twice, are refused with the entry that already carries it named. An entry carrying
both keys or neither is refused, and so is a list carrying nothing: an empty list reads exactly like
a target nobody thought about, which is the reading an omitted key already gives. The key is refused
beside `advances: none`, by the rule [`The three shapes`](#the-three-shapes-a-target-is-reached-by)
states for a key the entry never reads: a target that moves nothing has no advance for a check to
hold.

**Every check comes back with one outcome, and only one outcome releases the advance:**

| outcome | what it means | releases the advance |
|---|---|---|
| `passed` | the check ran over what was deployed and its reading agreed | yes |
| `failed` | it ran and its reading disagreed | no |
| `skipped` | the run reached it and did not run it | no |
| `deselected` | the run was configured not to reach it | no |
| `unread` | no outcome was read for it — the default for a required check nothing reported | no |
| `running` | it was started and has not finished | no |

⛔ **A required check with any outcome other than `passed` holds the advance, and the role names it
with its outcome.** What it holds is the advance of every item in the batch, never the target and
never the grouping's mark, for the asymmetry [`What a change in the batch owes this
target`](#what-a-change-in-the-batch-owes-this-target-and-where-the-step-falls) states for an
`after` step: the deploy has already been made, and the move is the one act that can still be
withheld. A verification covers the target rather than one item, so it holds the whole batch, where
an `after` step holds only the items whose change owes it.

Where the target names its checks, one it does not name is reported with its outcome and
holds nothing, whatever the outcome is.

A target that omits the key requires no check by name, and the stated default is that a `failed`
outcome still holds the advance. Every other outcome is reported and holds nothing. That is the one
reading of *clean* every configuration written before the key already meets, so a project stating
nothing new advances exactly the items it advanced before. ⚠️ **Under the default a skipped,
deselected, unread or still-running verification is reported and moves the items anyway**; a project
for which that is wrong names the check.

The verdict is the carrier's and not the role's: the role hands each check's outcome to `config.py
--advance-for <target> --reading <name>=<outcome>`, and what comes back names every check, its
outcome, whether it was required, and which of them hold the advance. An outcome outside the table
above is refused rather than read, since a word the carrier did not recognise and a check that
passed must not come out alike.

### Several targets in one run, and the one advance they share

One release may go to several targets, and an item's status may follow one of them while the
others carry the same work: target A stating `advances: deployed`, target B `advances: none`. Taken
as two runs, the first advances the batch once A is verified, while B may still be building, and
the deploy writer may not step an item back. **So an invocation may name several targets, and they
are one run**: taken in the order named, and the batch advanced once, after the last.

⛔ **Each target is taken as a run of one takes it**: preflighted, asked for its own go, its own
live data step performed under § 35, invoked and verified. A target reads its own preflight
immediately before its own go, since a command an earlier target ran may have changed the tree.
What is new is only where the advance falls.

**Every name is resolved before anything is asked or run.** A name the list does not carry, a
target `not_implemented`, a name given twice and a refusal a run of one would make are each refused
ahead of the first go, the refusal naming its target: a refusal after the first deploy is a
release half made. A choice reaches every target of the run that declares it, written
`<choice>=<value>`, or one target, written `<target>.<choice>=<value>`; a choice no target of the
run declares, and a scoped one naming a target outside the run, are refused. The grouping value
reaches every target of the run naming a grouping, and one handed where none does is refused.

**Each target comes out of the run with one outcome, and only one releases the advance:**

| outcome | what it means | releases the advance |
|---|---|---|
| `verified` | its delivery was read, its run ended, no check it reported is still `running`, its own `--advance-for` verdict holds nothing and no tree condition holding the advance is unmet | yes |
| `held` | its own `--advance-for` verdict, or a tree condition holding the advance, holds | no |
| `running` | a check, or the run put in the background, has not finished | no |
| `unverified` | no log was read for it, or its run was lost | no |
| `failed` | the invocation failed | no |
| `declined` | its go was declined | no |
| `unanswered` | its go went unanswered | no |
| `stopped` | it stopped before its go | no |
| `handed_over` | it is reached `by_hand`, so nothing was deployed or verified here | no |
| `unread` | no outcome was handed for it — the reading of a target missing from the verdict | no |

⛔ **No item moves until every target of the run is `verified`.** A target that holds holds the
advance of the whole batch, and the role names it with its outcome. A target that fails, is
declined or stops does not end the run: the next target is still taken, and its go shows the batch
already held.

⚠️ **A target stating `advances: none` contributes no move and still holds.** Its own
`--advance-for` verdict cannot carry that: `advance_requires` is refused beside `none`, so such a
target always takes the default, under which a still-running check holds nothing. The outcome above
is the run's own reading and does not rest on that verdict alone.

The batch is what the advancing targets assemble, and each advances by its own `advances`, in the
order named, under [`What an advance requires`](#what-an-advance-requires-and-what-holds-it) and
the advance's own rules unchanged. An item an `after` step of any target of the run is holding is
not advanced. The grouping's mark follows the one advance, under
[`Publishing a grouping`](#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target)'s
rules for each target that publishes.

A single name is the run of one, and nothing here changes it. Nothing records a held run across
sessions: a batch held because a later target was still running is advanced by a later run naming
the targets again, as a held advance of one target is today.

The plan and the verdict are a carrier's and not the role's: `deploy_targets.py plan` resolves the
names, the routed choices and the grouping value, and `deploy_targets.py verdict` takes one outcome
per target and answers whether the batch advances, every holding target named. An outcome outside
the table is refused rather than read.

### What runs after a verified deploy, and what a failed step leaves standing

⛔ **A target may state the steps it runs once its verification is clean, and `after_verified`
states them** — a tag, a fast-forward of a branch, a rebase of the next one. Without the key such a
step could only be folded into `command`, where it runs **before** the delivery is read, so a tag
would name a deploy nobody had verified yet. ⚠️ **These are the target's steps and not a change's**:
the steps a change in the batch owes are
[`What a change in the batch owes this target`](#what-a-change-in-the-batch-owes-this-target-and-where-the-step-falls)'s,
collected per change, and the two keys do not stand in for each other.

| the key | what it states | what is refused where it is written |
|---|---|---|
| `name` | the name a step's outcome is handed back under: letters, digits, `_` and `-` | a name another step of the target carries |
| `command` | the whole command, on one line | a `{deploy:<word>}` other than `commit`, `target` and `grouping`, `{deploy:target}` on a target whose name is not one plain word, and a `{choose:<name>}` no choice of the target declares |
| `performed_by` | `procedure` runs the command; `human` hands it to the person running the deploy, who answers whether it was done | anything outside the alternation |

⛔ **The steps run in the order the list states them, and none runs unless the verification is
clean.** *Clean* is the advance verdict
[`What an advance requires`](#what-an-advance-requires-and-what-holds-it) gives over the same
outcomes, and not a second reading of them: a verification holding the advance runs no step, and
the report names the checks that held it. ⚠️ **The key is refused beside `invoke: by_hand`**, where
this procedure makes no deploy and reads no verification for a step to follow.

⛔ **A step reads the deploy through three placements and the run's choices.** `{deploy:commit}`
is the commit the deploy serves, as the run established it, and a step placing it with no commit
handed over is a stop; `{deploy:target}` is the target's name; `{deploy:grouping}` is
[the grouping value](#the-grouping-value-a-targets-commands-are-handed). `{choose:<name>}` is the
value the go showed for that choice, and ⛔ **a choice a step places is held to the plain words a
`command` target's are**, whatever the target's shape, since a step's command reaches a shell on
every one. A step runs where the target's own act runs, which is the rule its `batch` already has.

**Every performed step comes back with one outcome, and only one lets the next step run:**

| outcome | what it means |
|---|---|
| `done` | the step finished, and its effect stands |
| `failed` | it ran and did not finish what it states |
| `running` | it was started and has not finished |
| `unanswered` | no outcome was read for it, which a step nothing reported is |

⛔ **The first step that is not `done` is where the sequence stops, and every step after it is
reported not run.** ⛔ **A step that failed is reported with what it left standing, and the deploy is
not reported failed**: the target already serves the commit, the steps done before it have taken
effect, and the steps after it did not run. Each of the three is named. ⚠️ **A failed step holds
neither the advance nor the grouping's mark**, the verification those rest on having been read
before any step ran.

⛔ **The plan and the report are the carrier's.** The role hands over the verification's outcomes,
the run's choices and the commit, with `config.py --after-verified-for <target> --reading
<name>=<outcome> --choose <name>=<value> --deployed-commit <commit>`. What comes back is each step
resolved, where it runs, who performs it, and whether any runs. Handed each performed step's outcome
with `--step <name>=<outcome>`, it names where the sequence stopped and what was left standing.
⚠️ **A target that omits the key runs nothing after its verification**, which is what every
target did before the key existed.

### A check's figures, and the bound that lets one decide anything

⛔ **An outcome says whether a check passed; the figures behind it say how much it covered**, and a
deploy reply that carries only the first hands a reader a `passed` over three cases and a `passed`
over three thousand as the same fact. `figures` states where each check's figures are read from,
and the reply carries them beside the outcome.

**What the command prints is the one contract a project writes to**, in the form
[§ 16](19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran) already uses for a
count: the procedure reads numbers and never output, so no runner or report format enters the
toolkit, and a project whose verification prints something else states a command ending in
whatever turns it into this:

```
<name> <number>
```

- **One figure per line**, the name a single word of letters, digits, `_`, `.` and `-`, and the
  number an integer or a decimal. Blank lines are read as nothing.
- ⛔ **A line this grammar cannot read refuses the whole command's reading**, and so does one name
  printed twice or a command that exited non-zero: a line nobody can parse may be the figure, and a
  reader that skipped it would report a number it did not read. Every figure the entry names is then
  `unread`, with the reason.
- ⛔ **`names` is what makes a missing figure visible.** A figure the entry names and the command did
  not print is reported `unread`, never left out — an omission reads exactly like a check with
  nothing to report. A figure printed and not named is reported and decides nothing.
- ⚠️ **The command runs at the target's code root, through a shell**, the same trust as the
  commands `host.checks` already states, and after the deploy rather than beside it — the figures
  are about what the verification read of the target, which exists only once it has run.

⛔ **No figure decides a verdict unless the entry states a bound for it.** Every figure is reported
and nothing is judged, which is § 16's rule for every count above its one floor, arriving here; a
project that wants a figure to hold the advance says so with `bounds`, and the bound is the whole of
the judgement — `min`, `max` or both, numbers, `min` no greater than `max`, one bound per figure,
and each naming a figure `names` carries.

| a bounded figure reads | what it does to the outcome handed for its check |
|---|---|
| inside its bound | nothing: the outcome is what the verification reported |
| outside its bound | a `passed` becomes `failed` — a check that passed over too few cases did not pass; any other outcome is kept |
| `unread` | a `passed` becomes `unread`; any other outcome is kept |

⚠️ **A check handed no outcome is handed none still**, whatever its figures read, which
`--advance-for` already reads as `unread`.

⛔ **A bound only ever lowers an outcome**, and the lowered outcome is what is handed to `--advance-for`
([above](#what-an-advance-requires-and-what-holds-it)), whose table then decides whether it holds —
so a bound on a check the target does not require is reported and still holds nothing under a target
that names its checks. ⛔ **And `bounds` is refused beside `advances: none`**, by the rule
[`The three shapes`](#the-three-shapes-a-target-is-reached-by) states for a key the entry never reads:
a target that moves nothing has no outcome for a bound to lower. `figures` without bounds is accepted
there, the reply carrying them either way.

⛔ **A target that omits `figures` reads none**, and the reply says it reads none rather than that a
check reported nothing: every configuration written before the key behaves exactly as it did.
⚠️ **What reads the figures and applies the bounds is the carrier's**: the role runs
`figures.py --target <target>` with each outcome it read as `--reading <check>=<outcome>`, and what
comes back names every figure, its value or why it is unread, its bound, and the outcomes to hand
on. It also keeps each figure in the clone's record store, under `figures`, with the target, the
commit and the time, for the review of
[§ 61](68-s61-the-review-of-what-mjolnir-recorded.md#what-becomes-a-finding) to compare. A figure that
could not be kept is said so and changes no outcome.

### Publishing a grouping, and the precondition that holds the whole target

Marking the grouping released and advancing its items are two acts, because they have different
writers. A version may be marked released by hand while its items are advanced programmatically in
the same pass, so the grouping's writer there is `never` and the items' is not. The grouping's
writer is [§ 4.8](07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)'s `closed_by`, and each item's is the one [§ 4.2](07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer) states on the status
`advances` names. Each is honoured independently, so a refusal on one half says nothing about the
other: the items move and the close is reported for whoever writes it, or the close is made and the
moves are reported.

**The publishing set** is what the precondition is read over and what the advance is narrowed to:

| the entry says | the set is |
|---|---|
| `grouping: <a name § 4.8 carries>` | the items the tracker holds in that grouping, read through [§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s `grouping_items` |
| `grouping: none` | the candidates `batch` is handed, which is the set [`The batch`](#the-batch-and-the-two-ways-of-assembling-one-that-are-wrong) above already states |

Which grouping's *value* this is about — which release, which time box — arrives on the role's
invocation, under either value of § 4.8's `current`. That key states what the value could be read
from: `stated` means it arrives, and `discoverable` means the tracker itself marks one and a
procedure reads it. The second read is not performed here: a publishing ask handed no value is
refused against that key, naming it. § 3's `read_current_grouping` reads the mark where a tracker
implements it, and only `jira`'s sprint does; it answers the *open* grouping, which is the one
being filled rather than the one being published. So a target under `discoverable` is handed its
value exactly as one under `stated` is.

A target naming a grouping under a project whose carrier is `none` is refused with both keys named,
there being no set for the name to mean.

⛔ **`requires_role` holds the whole target, and it is not the role an item must hold to be
advanced.** The role an item is advanced *from* stays derived, and an item outside it is named and
not advanced while the deploy goes ahead. This one has the opposite sign — any item in the
publishing set short of the role named here, in § 4.2's own order, holds the target and nothing is
invoked. The refusal names every such item, not the first.

Inside a run of [§ 63](70-s63-the-check-and-fix-of-a-deploy.md#the-fix-the-new-deploy-and-the-go)
such a target stops the run with every item short of the role named, and nothing is deployed or
moved to get past it. Outside one the deploying role stops as it does on any deploy.

The procedure cannot produce that state, which is what makes this a precondition and not a step.
§ 4.2 maps the role to a status somebody else writes — the person who ordered the work, judging a
change against the item's own criteria, or a lower environment's own deploy. What the procedure does
is hand that person the readings, which is
[§ 41](44-s41-what-a-deployed-item-is-judged-against.md#41-what-a-deployed-item-is-judged-against-and-the-readings-a-person-is-handed)'s role: that
role is refused the write exactly as a target is. It is
[§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)'s `answered_by`
one state later: a verdict somebody else records, blocking a step the procedure would otherwise
take.

It has two shapes: a live target may carry only items a person has already accepted, or it may
refuse to run while any item whose code is on the integration branch has not reached the lower
environment's own role. It is stated and not derived from `advances`: a project that states nothing
here has no precondition.

⛔ **`excludes` leaves an item out of every set the target reads, by a label or a type the item
states, and never by its title.** A project files the release's own work — the backup, the deploy,
the release itself — into the grouping it ships, and those items close only after the deploy they
gate; read by the bar, they would hold the release for as long as releasing it takes. An item
carrying any label under `labels`, or any [§ 4.1](07-s4-work-item-facets.md#41-type) type under `types`, matched whole, is
taken out before the bar is read and before the batch command is handed anything: it holds nothing
and it is not advanced. A type is read where § 4.1 carries it: the item's own type under `native`,
the prefixed label under `label`; `types` under `carrier: none` is refused, no item carrying one. A
title is prose and changes, so a rename would leave an item out that nobody decided to. Every item
left out is reported, with the label or type that left it out, so the exclusion is read rather than
silent. An item whose labels could not be read is not left out, and one whose native type an answer
did not carry is unplaced — it holds the bar and is not advanced, which is the reading that holds a
release instead of clearing it or moving what the target meant to leave alone. A target stating no
`excludes` leaves nothing out, and one stating it beside `requires_role: none` and `advances: none`
is refused, there being no set for it to narrow.

`publishes` is the target's own fact and is never read off `not_live`. A project's lower target
advances a subset and marks nothing, and the one that publishes is the one whose entry says so;
reading it off liveness is the inference [`Which target`](#which-target-and-what-makes-one-live)
writes its own key in the negative to prevent. `publishes: true` beside
`grouping: none` is refused with both keys named.

This key is not [§ 34](37-s34-the-files-that-carry-a-version-and-what.md#34-the-files-that-carry-a-version-and-what-cutting-a-release-writes)'s
`publishes_packages`. That one says whether cutting a release spends an artifact nobody can take
back, which is what makes the cut a person's; this one says whether reaching a target marks
the grouping those items were planned into. A project may state either without the other. § 34
leaves closing whatever a release corresponds to out of its question, and this subsection answers it
for a target: what marks the grouping here is a deploy, asking as `deploy`, and the subset a
*release* closes is vocabulary neither facet carries.

⛔ **A tracker with no tool for marking a grouping released hands that step to a person, and the
deploy continues.** The run names the step and the grouping, continues, and the report records
the grouping as still open. § 3 states the fallback. An address where a person does it is the
tracker's own and [the boundary](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls) bars
this procedure from composing one, so the report names the grouping and its value and stops there.

An item an automation has already advanced is left alone rather than written twice. An item already
holding the role `advances` names — or one past it in § 4.2's order — is named and not written to,
read at the point it is advanced, by `The batch` above's rule.

A project carrying no grouping publishes nothing and says so: `grouping: none` on every target,
`publishes: false`, and the release writes the items the batch carried, advanced to the role the
entry names. That is not a deploy that writes nothing on the tracker at all, and the report says
which of the two the project is.

### The grouping value a target's commands are handed

The grouping value the invocation carries — `5.7`, never the name the entry keys its grouping on —
is the one the go shows. A command that builds, migrates or tags per version is handed that value
by placing `{deploy:grouping}`, so it never derives the version again from the branch it happens to
be checked out on. Two derivations nothing compares are how a go approving `5.7` from a tree on
`release/5.8` builds, migrates and tags `5.8`.

| where it may be placed | beside what else |
|---|---|
| `command`, on a `command` target | the run's choices; no other `{deploy:<word>}` |
| `batch` | [the batch's own placements](#what-the-batch-command-is-handed-and-what-its-answer-is-matched-against) |
| each `after_verified` step's `command` | [a step's own placements](#what-runs-after-a-verified-deploy-and-what-a-failed-step-leaves-standing) |
| each `figures` entry's `reads` | nothing else |
| a live data step's `backup.run`, `backup.verify`, `preview.run`, `preview.nothing_pending_run`, `rehearse` and `apply` | nothing else |

⛔ **A placement on a target whose `grouping` is `none` is refused at the load**, with its path
named: no run has a value to hand it, so the command would run with the placement's own text where
the version belongs. A live data step's `record` places nothing, refused the same way: it is read
by a check on the change, where no deploy and no go exist to name a value
([§ 35](38-s35-the-live-data-step-a-deploy-performs-and.md#35-the-live-data-step-a-deploy-performs-and-the-rails-it-is-performed-under)).

The value is a word a shell reads as itself, for the reason a choice's is, and nothing is quoted at
the substitution. One that is not, or one handed to a target scoped to no grouping, is refused
before anything is resolved. ⛔ **A command placing the value with none handed over is a stop
before the go**, and so is a batch or a live data step placing it; a figure command is refused
where it would be read, and a step after the verification only where it would run. Every carrier
that resolves one of these commands takes the same value, as it takes the same choices.

Where a live data step places the value, the go names it, and a reading prepared under one value
licenses no write under another, by the rule a chosen side is held to
([§ 35](38-s35-the-live-data-step-a-deploy-performs-and.md#a-side-chosen-for-one-run-and-the-go-that-names-it)).

A target placing nothing is handed nothing and runs as it did before the placement existed.

### What a change in the batch owes this target, and where the step falls

The steps are [§ 20](23-s20-the-sections-a-pull-request-body-must.md#20-the-sections-a-pull-request-body-must-carry)'s and this subsection states
none of them again. What is here is what its `when` means against *this* role's act, which is the
invocation [`The three shapes`](#the-three-shapes-a-target-is-reached-by) above names.

| the entry says | performed | and an unperformed one |
|---|---|---|
| `when: before` | after the preflight and **before the invocation** | holds the whole target: nothing is invoked, and the run names the step and the change it was collected out of |
| `when: after` | after the invocation's delivery has been read | holds **the advance of the items whose change owes it** — never the target, and never the grouping's mark |

The asymmetry is the act's irreversibility. A deploy already made cannot be unmade, so an `after`
step that held the publication would report a release the target is already serving as unreleased;
what is still withholdable at that point is the move, which
[`Publishing a grouping`](#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target)
above already makes a separate act under a separate writer. An item whose change is confined to a
shared library can never satisfy its promotion gate on its own and is advanced by hand after the
release — so what that step gates is one item's own move.

⛔ **A `human` step is asked for separately from the go, and before it.** A go is an authorization
and a step's answer is an attestation about work that either happened or did not, which
[§ 7](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads) already holds apart; and a target stating
`not_live: true` is asked for no go at all while its changes may still owe a `human` step.

No key states which root a step's own command runs in. A step is the project's own text in a body
rather than a configured command, so [§ 1](04-s1-roots.md#a-command-root-is-not-a-code-root)'s names reach it
through nothing — a section stating a command states where it runs, and a role does not assume
the code root. The target's own `command_root` is not that answer: it places the invocation, which
is a different command.

⛔ **Unanswered is never optimistically assumed, in either row.** Silence holds what the row says it
holds, and [`What a deploy verifies`](#what-a-deploy-verifies-and-what-it-reports) above is where
the report of it belongs: the step, the change, and the answer as it came back — never *the deploy
succeeded, so the step must have been done*.

### Which repository a target's act happens in

The list is the project's and the repository is the entry's. `code_root` is a name
[§ 1](04-s1-roots.md#a-projects-code-is-not-always-one-repository)'s `roots.code` carries, required of every
target where that collection carries several and refused where it carries one — the direction
[§ 4.7](07-s4-work-item-facets.md#47-code-root) takes for a work item, for the same reason: on a project with two
repositories the plausible answer is the first root and it is wrong half the time.

A target's act is not where its items' code is, and neither derives the other. § 4.7 answers which
repository a *work item* belongs to and is read off the item; this answers where the act `invoke`
names is performed, and is read off the target. One deploy's batch may carry items from both
repositories, where one board is kept over the two.

The key is not a list per root: what a target resolves against is not a directory ([the reasons](../../../../docs/build-surface/07-where-a-deploy-lives.md#where-a-deploy-lives)),
which holds the classification. Nesting the list under the directory would key it on an axis targets
do not divide on, and the one-name-per-target rule above would have to hold across two lists rather
than inside one — [§ 1](04-s1-roots.md#a-command-root-is-not-a-code-root)'s own rule for a command root's name.

⛔ **Every reference an entry makes into a repository is resolved in the one this key names, and
never against a union over the project's repositories:**

| what the entry states | where it is read | what a union would admit |
|---|---|---|
| `workflow` | that root's own `checks` ([§ 2](05-s2-code-host.md#2-code-host)) | a target naming a run in a repository its own act never reaches |
| `command_root` | that root's own `command_roots` ([§ 1](04-s1-roots.md#a-command-root-is-not-a-code-root)) | a name one repository declares, written on a target in the other |
| `code_root_runs_nothing` | that root's own flag, so a `command` target naming no `command_root` under a root that runs nothing is refused | nothing at all — § 1's flag against a command with nowhere to run reaches a target through this key and through no other |
| `ref`, and the repository a dispatch is made against | that root's `host.repo`, named to [§ 29](32-s29-the-hosts-run-operations.md#29-the-hosts-run-operations) as the root | a dispatch made against whichever repository a project-level read answered with |

The last row is a stop rather than a wrong answer, which is why the key is required. A command root
is stated relative to one repository, so on a project with two the reader refuses a project-level
read of the block rather than answering with the first — and resolving the entry's command is
the first thing the deploying role does. A target with no repository named is therefore a role that
cannot start.

A project with one repository writes nothing new: the name is refused on an entry, every reference
resolves where the one root is, and the single form's root is the root every target's act is in.
