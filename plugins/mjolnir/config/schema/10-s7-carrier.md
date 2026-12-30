## 7. Carrier

```yaml
carriers:                                    # required
  day_log: skill | command | hook   # private_block
  start: command
```

A role's carrier is an axis beside its name. A project's whole loop may be slash commands rather
than skills, and a sweep of skill directories undercounts it. Configure the carrier independently of
the role, or a migration declares such a project done with most of it still local.

### An item a project routes to a carrier of its own

```yaml
carrier_routes:                 # absent: every item's work is entered through `carriers.implement`
  - label: "<a label the tracker holds>"      # or `type`, never both
    carrier: "<the carrier's own invocation name>"
    kind: skill
```

⛔ **A project may hand the work on an item of a stated type or label to a carrier of its own, or
to the person, and the toolkit ships no carrier for it.** A route to the person states `kind:
person` and names no `carrier`; [the subsection below](#an-item-routed-to-the-person) states what
each role does on it. Every other entry names one `label` or one `type` — the value
[§ 4.1](07-s4-work-item-facets.md#41-type) reads, which under a `label` carrier is matched with its `label_prefix` — the
`carrier` by its own invocation name, and its `kind`. ⚠️ **This is a route within the loop and not
a role beside it**, so [§ 36](39-s36-a-skill-that-is-no-leg-of-the-loop-and.md#36-a-skill-that-is-no-leg-of-the-loop-and-why-none-is-carried-here)
is not reached: what is configured is which carrier a leg the loop already has is entered through,
and the carrier itself stays the project's.

⛔ **The starting role is what reads it, and only after the gate and the claim.** An item a route
matches still runs [§ 5](08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)'s list whole and is still
claimed by [§ 10](13-s10-branch-model.md#the-claim-on-a-work-item)'s ref; what the route changes is the leg entered next,
which is the routed carrier in place of the implementing one. ⛔ **The starting role hands over and
reports the hand-over, and absorbs nothing of the carrier** — what that carrier does, and which leg
it hands to after, is its own.

⛔ **A route that cannot be followed is a stop naming the carrier, never a fall back to the loop's
own leg**:

| what the route resolves to | what the starting role does |
|---|---|
| no entry matches the item | enters `carriers.implement`, as a project stating no route does |
| one carrier | enters it, and the reply names the carrier and the label or type that routed it |
| the person | enters nothing, and ends on the person's working brief, [below](#an-item-routed-to-the-person) |
| two entries matching, naming different carriers | ⛔ stops, naming both: which one the work belongs to is the project's to state |
| a carrier whose file is not where its kind puts it under the skills root | ⛔ stops, naming the carrier and the path read |
| a namespaced carrier, whose install the harness alone knows | **unestablished** rather than present, so the invocation is the test, and a refused invocation is the stop |

⛔ **The reader refuses at load** an entry naming neither a `label` nor a `type`, or both; a `type`
where [§ 4.1](07-s4-work-item-facets.md#41-type) carries none, or one outside its `values`; one with no `carrier`, or a
route to the person naming one; a `kind` with no invocation name; and one label or type routed
twice.

```yaml
carrier_routes:
    label:   "<a label the tracker holds>"
    type:    "<one of § 4.1's values>"
    carrier: "<the carrier's own invocation name>"
    kind:    skill | command | person
```

### An item routed to the person

⛔ **On an item a route gives to the person, the person does the work by hand, and every leg around
it runs as it does for any item except the three this subsection names.** Sessions may review such
an item and never author it.

- **The start.** § 5's list runs whole and § 10's claim is taken by the same command: the ref
  published, the tree cut under `tree_dir`, the assignee written and the status advanced. Neither
  `carriers.implement` nor a pipeline is entered, and the starting pass writes nothing into the
  tree. Its reply ends on the person's working brief, which `claim.py brief` prints: the tree's
  path, the branch and the branch it was cut from, the upstream as read or that it went unread and
  why, the build and check commands the project configures as configured (or that it configures
  none), how to commit and how to push to the claim branch — the first push naming the remote
  branch — and that the finishing role is entered on the tree when the person is done, and what it
  then does.
- **The claim, read later.** A claim with no commit of its own reads `orphaned-candidate` or
  `provisional` by § 10's table. On such an item the load and the sweep report it as **the
  person's** instead, and neither offers it to a session to resume or release. Once the person
  commits, the claim reads `live` as any other. The Stop hook's goal arm hands nothing back on such
  an item, so a pass ending on the brief spends no return.
- **The legs after.** The person's own invocation enters the finishing role. The finishing role
  writes no commit of its own: where the tree holds uncommitted changes it names the paths and
  asks the person to commit them. The reviewing role records its findings and fixes none, and a
  return goes to the person rather than to the implementing leg.

Which route an item is on is the one `route_for` answer over the item's own labels and type,
never a reply or a session's memory: the starting role hands it the labels it read, and every later
reader asks `claim.py route`, which reads them off the tracker. A project stating no route to the
person is answered from its configuration with no tracker read. A route that went unread is
neither answer: a claim then reads as § 10's table says, the implementing leg keeps no plan
(`research.py` refuses it), and the reviewing and finishing roles stop on it.

### Invocation

A role is addressed **namespaced, with no alias** — `/<plugin>:<name>`, where the name is the
carrier's own (a skill's directory, a command's file) rather than the role key above.

No setting turns this off: a project-level alias would be one file per project per role, the
duplication this toolkit exists to delete. The namespace also makes a deliberate local override read
as a *different* name — one **skill** name can denote two unrelated roles in two projects.

⚠️ Changing a role's carrier changes the string the harness injects, and anything matching on it
breaks silently: a command expands into a transcript record carrying its own title, a skill injects
a preamble naming its directory. A matcher that must key on one of those asserts both directions. A
carrier of `hook` has no invocation name at all.

### A hook in a project that states no configuration

⛔ **A hook does nothing and says nothing in a project that states no configuration.** It is
addressed by its event and by no name, so an install reaches every project the person who installed
it opens, including every project that has never adopted this toolkit: a guard there refuses on a
rule nobody in that project agreed to, and a report names a surface its reader has no copy of. This
binds the hook, not the whole install: a role is addressed by name, and a person who invokes one is
owed the answer that the project it was invoked in configures nothing.

One message is permitted, and it is the only thing an unconfigured project ever gets: an
invitation, on the event that opens a session, to configure this project. It names the file to
write and where the keys are stated, it is addressed to the person rather than put into the
session's own context, and it is said once as the session opens. A second message, on any other
event, breaks this rule.

One act is permitted beside it, in silence: giving back a place this session itself took on
[a resource several projects share](#a-resource-several-projects-share-and-the-one-count-they-hold-it-to)
while it stood in a project that states one. Left to the `ttl`, that place would be held against
every project sharing it.

The configuration is resolved under the directory the event names — the one the hook is running
in, where the event names none — and through the reader every role runs on, at
[§ 1](04-s1-roots.md#1-roots)'s skills root.

⛔ **Where that directory states none, the session's project directory bounds a search for the
one that does.** The event's directory is the shell's and follows every `cd` the session makes;
the project directory is the one the harness says it opened the session on (`CLAUDE_PROJECT_DIR`),
handed to every hook in its environment and fixed for the session — a fact the harness states, not
one a hook infers. So a directory at or under it that states nothing resolves to the **nearest**
directory between the two that states one: a package of the project to the project, and a
subdirectory of a tree under the managed root to that tree, which states its own. Without the
search, one `cd` into a package holds every guard to nothing, the merge guard included: a project
read from a subdirectory reads as one that states none, and that silence is not a fail direction
anybody chose. ⚠️ Within the project a tree that states none — a branch cut before its
adoption — is held to the nearest directory above it that does, which holds more and never less.

⚠️ No walk above it: a hook that searched past the project directory would act on another
project's facts in a directory stating none of its own, which a checkout with trees beside it makes
routine. A directory outside the project directory, and any event where the harness states none,
is resolved under its own directory alone. A role never passes through this: its skills root is
§ 1's, and a command a role runs is not handed the project directory.

Absent and unreadable are different answers, and only the first is silent. A configuration that is
there and does not resolve is the project's own statement, badly written, so a carrier that reads
values out of one reports that, by the subsection on which direction a guard fails in; collapsing
the two would invite a project whose file has a typo to write the file it has already written. That
report is also sent once per session, by
[§ 19 → How often a configuration that does not resolve is reported](22-s19-a-command-that-spends-and-the.md#how-often-a-configuration-that-does-not-resolve-is-reported),
for the same reason.

The common case therefore gets the invitation and nothing else: to a project that states no
configuration, a hook silent for want of one and a hook absent are the same thing.

### What a hook can establish about the role it is running under

⛔ **A hook cannot establish which role is running, and no rule may be written as though it
could.** [§ Invocation](#invocation) says a carrier of `hook` has no invocation name; this is what
the event carries once the hook is running, measured per event: two events can carry a role's name,
the rest carry none, and neither of the two says a role is *running*.

| the event | what it carries about a role |
|---|---|
| `SessionStart` | nothing, and no turn either — so not even the narrower question below can be asked here |
| `UserPromptSubmit` | the prompt as typed, which carries the invocation where the person used it — the person's own text, not the harness stating that a role began; the same event fires for text no role invoked, a notification from a background task included |
| `PreToolUse` and `PostToolUse` on the `Skill` call | the role, namespaced, in `tool_input.skill` — the only place the harness itself names a role, and it names the role being *entered*, not one running |
| `PreToolUse` and `PostToolUse` on every other call | the call and its input, and nothing about the role it is made under |
| `Stop` | the reply, the turn, the session and the directory; nothing about a role |
| `SubagentStop` | the subagent's own type and transcript. A name-shaped field naming the wrong thing: it is what the parent launched, never what the parent is running |
| `SessionEnd` | the reason it ended; nothing about a role |

The one event that names a role names it only on one of two entry paths, and only for one of the
two carriers that have an invocation. A role entered by its invocation reaches the session without
any call, so the `Skill` row is the path where the session entered the role itself, which is not
the project's to choose. A command carrier has only the invocation path, so it is named on no tool
event. What the paths leave behind is the injected preamble and the expanded title, the pair
[§ Invocation](#invocation) warns a matcher about: no single record form covers every carrier.

**So the question a hook can answer is narrower, and per turn: whether a role was entered in this
turn, and which one.** Every event above but the session's opening carries the turn, and the
transcript's records carry the same turn, so the two join. The event that notifies a person never
fired in the measurement behind this table, so what it carries is **unestablished**, not empty, and
a rule reaching it is written against a measurement nobody has taken. The event that fires before a
window is compacted, `PreCompact`, did not fire in that measurement either. It was measured firing
on 2026-12-20 under Claude Code 2.1.326, for a manual `/compact` and for an auto compaction, with a
payload carrying the session, the transcript, the working directory and a `trigger` of `manual` or
`auto` — and no turn's role. Its stdout reached the compaction summary. An auto payload also arrived
with no compaction following, so the event marks an attempt, not a compaction. What it runs is
§ 23's, under *When a save is owed, and the boundary it names*.

That is not the question a rule scoped to the loop needs. A role spans turns — a role that asks a
question is answered in a later one — and no event fires when a role ends and no record marks it, so
the turns after the first are indistinguishable from a session in no role at all. Measured: a call
made inside a role, and the same call made in a later turn of the same session, differed in the
command they named and in nothing else.

The three readings that look like the answer each answer a different question, and no hook here
takes one:

| the reading | what it actually answers |
|---|---|
| the working directory, and the branch under it | which **item** the session is on, by [§ 10](13-s10-branch-model.md#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it)'s tree per item — the same answer in every role, and in none |
| the transcript | which role was **last entered**, which never stops being true: nothing records one ending, so the entry is still the latest one a turn after the role finished |
| a value the carrier writes | nothing a guard may read. A role's text can only ask the session to write it, which makes the record the act's own — refused by [§ What a hook refuses](#what-a-hook-refuses-and-the-record-it-reads)'s rule that a guard never reads the answer written by the act it guards. And it has no release: [§ A lease](#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it)'s every-exit-path rule has no path to name, since no event fires when a role ends, leaving expiry alone over a span nothing bounds |

⛔ **So a hook holds its rule on every call its matcher fires on, and that reach is stated where the
hook is recorded rather than inferred from a green run.** By [§ 2](05-s2-code-host.md#2-code-host)'s
absence-of-signal rule, a hook that says nothing about its reach reads exactly like a hook whose
reach is the rule's own.

⛔ **A rule is only a hook's to hold where holding it that widely fails safe.** The test, asked once
when the hook is written and never at run time:

| the ask | and then |
|---|---|
| Is the rule's subject the **act the event names** — a command, a call, a merge — decidable from the event's own fields and a record outside the session? | a hook holds it exactly, and the role was never part of it. The common case: a build slot contends and a check the host has already run is wasted work, whichever leg of the loop asked for it |
| Is the rule's subject the **leg of the loop**, so that deciding it needs the role? | a hook holds it on every call the event carries, and whether that is permitted is the ask below |
| Does holding it that widely fail in the safe direction — more held and never fewer, nothing refused that the rule would have allowed? | the hook holds it widely and its reach is recorded. Otherwise the rule is not a hook's at all: it belongs where [§ 8](11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role) puts the register, read rather than enforced |

No key configures any of this: what a hook can read is the harness's answer, not a project's, and a
key per hook would be a project stating a role the events do not carry. Nothing refuses such a key —
unlike the one [§ What a hook refuses](#what-a-hook-refuses-and-the-record-it-reads) names, this
statement is held by being read, not by a reader rejecting a configuration.

### What a hook refuses, and the record it reads

**A hook refuses an act on the strength of a record, never on a reading of the work.** The
division is [§ The loop](03-the-loop.md#the-loop)'s — procedure produces a record and enforcement reads it — and
this is the enforcement half: what a guard reads, what a refusal has to name, and what a project
with nothing to guard gets. The reviewing role writes the answers, the finishing role merges where a
person does not merge on the host, and a
guard is addressed by its event, [§ Invocation](#invocation) leaving no leg to hand it anything.

A recorded answer is one comment on the change, keyed by the repository and the change's own
number, stating the question, the verdict where the question has one, the answer as it came back,
who answered it, when, and the commit that was the change's head when the question was put. The
commit is required on the merge ask; an answer no guard holds to a commit may leave it empty. A bare
number names a different change in every repository the route carries, so an answer keyed by number
alone is one no guard can resolve, and the act stays refused however it was answered.

The questions an answer is recorded for are the one ask
[§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask) states, the answers the
reviewing leg gives about its own pass, and the person-answered
[§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)
checks, each under its own name. This is the vocabulary a record is keyed by; which of them a
project's loop reaches, and what each one asks, is settled there:

```yaml
    recorded_answer:
      question: review_depth | plan_run_by | merge_now | human_verification | checklist_ticked
      verdict: approved | declined | later | unanswered | waived
```

A question outside that list is refused, not written: a record under a name no guard resolves reads
as absent at exactly the moment it matters. That is what retires a question: `read_by_a_person` was
in this list, is not now, and an answer offered under it is refused with the list named.

The merge ask's record and a done check's record state a verdict, and no other question's does. The
verdict is the recording pass's reading of the words, from the list above, and the words stand
beside it as given so that a reader can hold one against the other. Such a record offered with no
verdict, or with one outside the list, is refused; so is a verdict offered under another question.

`unanswered` is an answer and is written down as one. Silence may narrow the work and never license
an act, so an ask nothing answered is recorded with that verdict, and it holds the merge as
`declined` and `later` do. What resumes the change is the ask put again and its own answer recorded.

`waived` says that the person merged without making the check, and it is a verdict of
`human_verification` alone. [The merge offer](#a-done-check-a-person-answers-holds-the-merge-before-the-ask-does)
is what writes it and states what the guard requires of it. It is never read as a check that was
made.

⛔ **The guard on a merge allows one verdict, `approved`, on the last record the merge ask has, and
refuses everything else** — no record, another verdict, and a record stating none. That ask is put
immediately before the act, so the answer that authorizes the merge and the answer the guard reads
are one record. The last record stands even where it cannot be used: an incomplete record is never a
reason to fall back to an earlier approval. ⛔ Under `merge.mode: person_on_host` no record allows a
merge: the guard refuses every one before any record is read, by
[§ The loop → A merge a person makes on the host](03-the-loop.md#a-merge-a-person-makes-on-the-host).

⛔ **A merge approval covers the commit it was given for and no later one.** The guard refuses a
merge whose head is not the recorded commit, naming both and how to ask again; a record naming no
commit covers none, and a host that cannot say what the head is refuses the merge. The commit is
stated by the pass that put the question and never read when the answer is written, since a push
between the two would be recorded as approved. A project widens this in one way, by
[§ 2's `approval_covers`](05-s2-code-host.md#how-a-pull-request-lands). ⚠️ What is compared is the head when the guard
reads it: a push landing between that read and the host's merge is not seen.

⛔ **A record [§ 49](52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes)'s merge policy
wrote is held more narrowly than a person's approval, never more widely.** It names the policy in
`answered by` rather than a person, and the guard allows it only where the project states
`merge.mode: auto_when_proven`, only where its answer names the digest of the evidence bundle it was
admitted on, and only at exactly the commit it was written at — `approval_covers: content` does not
widen it, since the bundle is bound to that commit. Anything else about it is refused as an approval
that covers nothing, and the refusal names the policy's `admit` and the ask as the two ways past it.
⛔ The command that records an answer refuses the policy's name, so only the policy's carrier writes
such a record.

⛔ **A record of [an approval given in advance](03-the-loop.md#an-approval-the-person-gives-in-advance) is
held to the words it rests on, read again at the merge.** `merge_ahead.py admit` alone writes it,
under a name in `answered by` that the record command refuses. Its answer quotes the words, says when
they were typed and that they were given in advance, and names the item where the words do. The
guard allows it only at exactly the commit it was written at, `approval_covers: content` not
widening it, and only where the merging session's own transcript shows those words still standing
and covering that change. A transcript that cannot be read refuses the merge. The refusal names both
ways on: the command run again, and the ask.

Keyed on anything else, a guard refuses a merge its own authorization already covers — measured on
this repository, where a recorded, authorized merge was refused on a key about a question nobody had
been asked. A guard that a correct answer does not satisfy is the guard somebody edits, which the
rule below exists to prevent.

⛔ **A refusal names what would unblock it.** A refusal stating only that it refused leaves the
person running the role one route past it, which is editing the guard — and a guard edited to get
past is a guard nobody ever has to satisfy again.

What this guard establishes is that an approval is recorded — never that a person gave it. The
verdict and the `answered by` column are written by the same pass that writes the answer, so what a
guard reads is a claim, not an attestation.

No guard here, under any configuration, has the independence of reading another leg's record. What
it reads is the merge ask, which the merging pass writes; where a project maps no reviewing role,
there is no other leg to have written anything at all, since
[§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask) puts that record in the
finishing pass's own hands too. So the surface states what the mechanism has: no guarantee available
in no configuration, nor one that held in only some, since nothing measures which configuration a
given project is in.

What holds the `answered by` column is the authorship rule, not this guard. A pass writing a
person's name against an answer that person did not give has fabricated an attestation, and that is
refused wherever it is reachable; this guard cannot check it and does not claim to.

```yaml
# procedure: waive_review
```

⛔ **`waive_review` is a key this surface will never declare, and a configuration stating it is
refused with the key named.** It is the switch an adopting project reaches for first, and the one
that cannot exist: § The loop admits no merge that rests on no record — the ask is the default, and
[the one setting it admits in the ask's place](03-the-loop.md#the-merge-ask-is-the-default) admits nothing without
a record § 7 states — so a project that could turn the guard off would have a loop that merges on
nothing at all. What a project does decide is which checks a person answers at all —
[§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)'s list — a
different question from whether the ask that reaches a person is made.

### Every route to a merge is held to the one record

**Every route by which a session lands a change is a merge, and each is held to the record
above** — the host client's merge subcommand is one of them, not the definition. Made through the
finishing role's own command each is held here; made by hand each is refused, by
[the subsection below](#a-merge-made-outside-the-finishing-roles-command-held-at-the-call). The
others:

| the route | what makes it one | which change's record holds it |
|---|---|---|
| the host's merge endpoint, written to by any client | its address or its API path in the call, a program the call runs included, with no read method stated | the change the address names |
| a local merge into a held branch | a merge or a pull while the branch checked out where it runs is the integration branch or one [§ 2's `protected`](05-s2-code-host.md#how-a-pull-request-lands) names | the one open change whose head branch is the ref merged, and the commit merged has to be that change's head on the host |

A request naming the endpoint and stating no read method is a write, whichever client makes it and
whatever that client's own default is: the guard cannot know every client's default, and the
direction for an act that cannot be undone is the one [below](#which-direction-a-guard-fails-in)
states.

**A local merge is held where it lands and nowhere else.** Merging the base into a work branch is
free, and so is bringing a held branch level with its own remote — its upstream, or the same name on
a remote — since neither lands a change; [the direction
rule](#which-way-a-branchs-history-moves-held-at-the-call) still holds the second to a form that
writes no merge commit. A merge or pull already begun and then continued or abandoned is free too,
having been held when it began. A ref that is the head of no open change, or of several, is refused
rather than merged, and so is a merge of more than one change at once: each would need its own
record. The directory the branch is read in is where the call runs, moved by `-C` and by a `cd`
before it in the same call, and a branch the call checks out before merging is the one merged into.
A lone `-` names no change and is refused. ⚠️ The integration branch is what a remote records as its
default, read locally; a clone recording none holds only what `protected` names.

⛔ **The administrator override is refused unless the project states
[`admin_override: allowed`](05-s2-code-host.md#how-a-pull-request-lands)**, whatever is recorded; where it is allowed
the merge is still held to the record.

⚠️ These routes do not reach a push of commits to a held branch that no merge made, a merge made by
a program the call does not name, or an address assembled at run time from pieces; none of them is
claimed covered. A push carrying a merge commit is reached by [the direction rule's
guard](#which-way-a-branchs-history-moves-held-at-the-call) and by none of these routes.

### Which way a branch's history moves, held at the call

**[§ 2's direction rule](05-s2-code-host.md#which-way-history-moves-between-an-item-branch-and-its-base)
is held by the same guard as the merge, on four calls.** Each refusal names the rule and the call
to make instead.

| the call | refused where | what the refusal sends the session to |
|---|---|---|
| a force push — `--force`, `-f`, `--force-with-lease`, `--force-if-includes`, or a `+` refspec | the branch it updates is not held and is the head of an open change | merging the base into the branch and pushing without force |
| a local merge or pull into a held branch | it states none of `--ff-only`, `--squash`, or for a pull `--rebase` | the host's merge of the change, or `--ff-only` from the branch's own remote |
| a push onto a held branch | what it carries holds a commit with more than one parent, that no held branch on the remote holds yet | rebuilding the branch without the merge commit |
| the host's merge call — the client's subcommand or the endpoint | its method is `merge` (the endpoint's when it names none) and [`method`](05-s2-code-host.md#how-a-pull-request-lands) is `squash` or `rebase` | naming the project's method on the merge |

**This guard is held over an approval and over a prompt alike.** A merge the record admits is still
refused when it would write a merge commit onto a held branch, and a merge put to the person at the
prompt is refused instead of asked: the person would be approving the merge commit. Where the record
refuses the merge too, the refusal names both, this rule first, so the session is not sent for an
approval this guard then refuses. Every command in a call is read, so a host merge or a linear pull
earlier in it hides nothing after it.

**A read it could not make refuses, naming the read** — the open change a force push would rewrite,
and the commits a push onto a held branch carries. Each act rewrites or adds to history other
sessions read, so it falls in the irreversible row [below](#which-direction-a-guard-fails-in). The
open-change read is one host call within the guard's own bound.

⚠️ What it does not reach: a push whose branch is assembled at run time, a deletion, `--all`,
`--mirror`, a push naming no branch whose git setting pushes to a name other than its own, and a
git setting that makes a bare pull fast-forward only — the call states the flag or is refused.

### A merge into an item's branch, and an agent that writes, held while it conflicts

**[§ 2's order of work on a conflict](05-s2-code-host.md#a-branch-in-conflict-with-its-base-and-what-its-session-does)
is held on two calls**, each in a tree whose claim this session holds. The agents are read off the
session's own transcript.

| the call | refused where |
|---|---|
| a `git merge` or `git pull` in that tree, `--continue`, `--abort` and `--quit` aside | an agent of this session that can write is running, which the refusal names, the branch conflicts with its base and an agent to be stopped for that is still running, or the tree holds work that is not committed |
| the start of an agent that can write, or whose reach is not known | the branch conflicts with its base, or its merge is being resolved |

A reading that could not be taken refuses neither: what each protects is redone by the checks on the
merge commit, and a session held by a remote that is down could do nothing at all.

**The same module tells the session of a conflict**, on the event after a tool call, on the end of a
turn and while a question to the person is open. When each one reads, and what it says, are in that
section. It is a report like [the one of a branch that has fallen
behind](#a-branch-that-has-fallen-behind-its-base-and-the-two-points-it-is-reported-at): it refuses
no call, and its one act on the host is the `cancel` that carries no go.

### A commit in the shared checkout with no claim, held at the call

**Under `branch_model.kind: worktree`, an item's work is done in its own tree, and the same guard
holds the shared checkout to that at the call.** [§ 10](13-s10-branch-model.md#where-the-work-happens)
routes the work. This rule refuses three calls made in the shared checkout on a branch that has no
claim: a commit, a push, and a cut by `switch -c` or `checkout -b`. Without it, a session standing
in the shared checkout could cut a branch, commit, push and open a change, and nothing would refuse
any of those steps.

| the branch the call writes | in the shared checkout |
|---|---|
| a held one — the integration branch, a branch `protected` names | free: the bookkeeping role's commit and a fast-forward of the base land here |
| the destination [§ 30](33-s30-the-changes-that-do-not-go-through-the.md#30-the-changes-that-do-not-go-through-the-loop) states | free: an exempt change is committed where that branch is checked out |
| one whose ref is on the remote — a published claim | free |
| any other | refused, sending the session to the starting role |

**The shared checkout is the main working tree of the code root's own repository.** Git's record
says which tree is the main one: its git directory is the common one. A call that `-C`s into it
from an item's tree is held as well. A linked tree is held by
[the next rule](#a-commit-in-a-worktree-made-by-hand-with-no-claim-recorded-for-it) and not by this
one. The main tree of any other repository, such as a scratch one a session makes, takes any
branch. Under `kind: in_place`, or with no kind
stated, the rule holds nothing. A push of a tag updates no branch and is not read as one. A commit
made after a detach in the same call is read as a commit with no branch checked out.

Where the checkout could not be read, a commit or a cut proceeds, because each can be undone, and a
push is refused naming the read, because a push publishes. That follows the rule
[below](#which-direction-a-guard-fails-in). A commit with no branch checked out is refused: it is
on no held branch and carries no claim.

⚠️ What it does not reach: a claim is read from this clone's remote-tracking ref, so a ref deleted
on the remote since the last fetch still reads as published. Commits made by `merge`,
`cherry-pick`, `revert` or `am`, and commits made by a tool other than the shell, are not read.

### A commit in a worktree made by hand, with no claim recorded for it

**Under `branch_model.kind: worktree`, the same guard refuses a commit in a worktree of the project's
own tree directory that no claim is recorded for**, whether the call stands in it or names it by
path. Such a worktree was made with `git worktree add`, and nothing says whose it is. A branch pushed
by hand is no claim, so pushing it changes nothing here. The refusal gives the command that claims a
change with no issue
([§ 10](13-s10-branch-model.md#a-change-with-no-issue-and-the-claim-it-takes)), says that the claim
makes a new worktree and cannot take over this one, names what the claim takes where the change
belongs on a version's branch, and prints the commands that carry the edits and any earlier commit
into it. Nothing in the hand-made worktree is changed.

| the commit is in | what happens |
|---|---|
| a worktree one level under `branch_model.tree_dir`, with neither a holder record nor the claim's own record | refused, on a detached HEAD too |
| a worktree there that the same call makes with `git worktree add` | refused, and the whole call with it: nothing of it runs |
| one with either record | free: a claim by a session with no readable identity leaves no holder and still leaves the claim's own record |
| one on a held branch, or on the destination [§ 30](33-s30-the-changes-that-do-not-go-through-the.md#30-the-changes-that-do-not-go-through-the-loop) states | free: none of these takes a claim |
| a worktree anywhere else, such as one the harness made for a helper or an attempt's | free |
| another repository, or a project under another `kind` | free |
| one whose records could not be looked at | free, and the answer says that nothing was held: a commit can be undone ([below](#which-direction-a-guard-fails-in)) |

A record that is there and does not parse counts as a claim.

⚠️ What it does not reach: commits made by `merge`, `cherry-pick`, `revert` or `am`, one given
`--git-dir` or `--work-tree`, and one made by a tool other than the shell. A project whose tree
directory is `.claude/worktrees` itself gets no refusal, because the harness's own trees sit there
and cannot be told apart. A worktree claimed by a session with no identity before the claim's own
record existed carries neither record, so it is refused and has to be claimed again.

### An item created by hand, outside the filing role, held at the call

**A work item is created through the filing role's own
[`create_item`](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does), and the same guard
refuses a create a session writes by hand.** The filing role is where the duplicate search, the
grouping, the classification and the fit are read before an item exists; a create made around it
skips every one of those, and nothing after the create reads that it was skipped. The refusal names
the filing role as the route, run from the project whose tracker the item belongs in.

| the call | refused where |
|---|---|
| a tracker client's own create — `gh issue create`, `gh project item-create`, `jira issue create`, `acli jira workitem create` | it stands in a command position of the call, a launcher's included |
| the host client's raw arm — `gh api` | its path is a repository's issue collection and it writes, by a stated method or by a field; or it is `graphql` and a field names `createIssue` or `addProjectV2DraftIssue` |
| any client whose request is addressed to a create endpoint — a repository's issue collection, Jira's `rest/api/<n>/issue` or `issue/bulk`, Trello's `1/cards` | the request states a write: a `POST`, or a body with no read method stated; an address standing inside a body or a header is not the request's |

⛔ **The filing role's own create is not refused by this guard, and needs no allowance from it**: the
port makes its client call inside its own process, so the hook sees `port.py --invoke create_item`
and never the call that writes. ⛔ **What that create still holds is the port's own two refusals.**
One is the grouping: the port refuses a filing
naming no milestone where every grouping the project carries is one and the tracker places it at
creation, so a create made through the port from outside the filing role cannot leave an item in
no grouping either ([§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)). The
other is the item in hand: work found under an item the session holds or has landed is not filed as
another ([§ Nothing is deferred](03-the-loop.md#what-holds-found-work-to-its-item)).
⚠️ **An address is a create only where the call states a write**, the
opposite default from the merge arm's: reading an issue collection is a call a role makes often,
and a request stating no method reads it.

⚠️ What it does not reach: a create through a tool other than the shell, an MCP tracker tool
included; a client or an endpoint not listed above; an address assembled at run time; a mutation
read from a file rather than named on the call; and a create a person runs outside the session.

### A change opened outside the finishing role's command, held at the call

**A change is opened through the finishing role's own open command, `open_change.py`, and the same
guard refuses a change a session opens by any other route.** A change carries the base, the head,
the title and the body ([§ 6](09-s6-commit-behaviour.md#the-pull-request-title-and-body)), and a
create composed by hand can carry anything else besides — a milestone, labels, assignees,
reviewers, a project or a draft state — each set on one pass's reading of the moment and read by
nothing after it. Measured on PR 834, opened with `--milestone 0.2.0` that no step called for. The
refusal names the finishing role and its command as the route.

| the call | refused where |
|---|---|
| the host client's own create — `gh pr create`, `gh pr new` | it stands in a command position of the call, a launcher's included, and is not a request for its help |
| the host client's raw arm — `gh api` | its path is a repository's pulls collection and it writes, by a stated method or by a field; or it is `graphql` and a field names `createPullRequest` |
| any client whose request is addressed to a repository's pulls collection | the request states a write: a `POST`, or a body with no read method stated; an address standing inside a body or a header is not the request's |

- **The command sets nothing a step does not state.** Its grammar takes the repository, the
  claim's branch as the head, the title, the body file, the code root, the session's opening
  directory and the root the configuration resolves at, with the remote, and the grouping value
  the item carries and that grouping's name, and the items the change carries or that it has none;
  it refuses a word naming any other field. A root
  stating no configuration leaves the title's form unread, which it says.
- **It opens no item's change whose documents were not read against it**, by
  [§ 62](69-s62-the-documents-that-describe-what-a-project-does.md#what-is-refused-while-an-answer-is-missing).
- **It derives the base itself**, by the same derivation `claim.py integration-branch` prints
  ([§ 10](13-s10-branch-model.md#the-claim-on-a-work-item)), so the change is opened against the
  branch the claim was cut from and never one typed per pass. A recorded base the derivation no
  longer answers is refused, the base being the person's call.
- **It holds the title and the body before it writes**: the title to the project's form
  ([§ 2](05-s2-code-host.md#what-a-pull-request-title-opens-with)), and the title and body to the
  outward check
  ([§ 14](17-s14-what-a-role-holds-and-what-may-cross-the.md#nothing-credential-shaped-leaves-for-a-surface-outside-the-project)),
  which the hook cannot hold on a call naming no host client. A refusal opens nothing.
- **It holds what the change's tests have shown**, by [the next
  subsection](#what-a-changes-tests-have-shown-before-it-is-opened).
- **It reads the change back from the host**, never from the call's exit status, and never retries
  the create: a call that failed or ran out its bound is read back by its head, and a throttled
  read names the reset the host states. What it prints names the change, the five fields no step
  sets, and under `unstated` each the host reads as set.
- **The calls that open no change stay free**: a read of a change or of the collection, an edit of
  an open change, a reopen, a comment, and a request for the client's help.

No key configures it: it is procedure, as the filing and merge guards are. The finishing role's own
open needs no allowance, since the command makes the client call inside its own process.

⚠️ What it does not reach: a create through a tool other than the shell, an MCP host tool
included; a client or an endpoint not listed above; an address assembled at run time; a mutation
read from a file rather than named on the call; an address naming its host by neither a scheme
nor a dotted name; a field set by a later edit of the open change, which this arm leaves free; a
project the change is added to, which the read-back does not ask for, that reading needing a scope
a token may not hold; and a change a person opens outside the session, on the host's interface
included.

### What a change's tests have shown before it is opened

⛔ **No change is opened until every test result it owes has passed at the commit it opens with, and
its body shows those results.** `open_change.py` reads them from the records kept on this machine,
before the host or the tracker is asked for anything, and one refusal names every result that does
not hold and the command that would produce it. ⛔ There is no word that opens a change with an owed
test marked as not run: a test that was owed and did not run has not passed.

| What is owed | Read from | By |
|---|---|---|
| the unit tests the change affects | the runs [§ 31](34-s31-test-tiers--what-each-one-needs-before.md#the-tests-a-session-runs-on-its-own-machine) keeps, or, for a suite read as `run before the push`, the results [§ 18](21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it) keeps | `local_tests.py`, `local_checks.py` |
| the item's end-to-end scenarios | the runs [§ 31](34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened) keeps, wherever each ran | `scenarios.py` |

What is owed follows from what the project configures. One with no end-to-end suite owes no
scenario, one with no unit suite owes no unit test, and the section says which. An `integration`
suite that states an `affected` command is owed as a unit suite is.

| The record at the commit | The opening |
|---|---|
| passed, with a count above zero | holds |
| the change `affects no test`, in the suite's own words | holds |
| passed at an earlier commit, by a check of which [nothing it read has changed](21-s18-the-guard-on-a-command-the-host-has.md#a-passed-result-that-stands-at-a-later-commit) | holds, and is shown with that commit |
| no count, from a command beside another of its suite that printed one above zero | holds: a workflow's lint job runs no test |
| the suite is not covered, or its check is one this change does not start or starts for another workflow alone | not owed, and shown with its reason |
| [the change's radius](05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them) left the check out | not owed, and shown apart from the results as not run, with the radius and the reason: never as passed |
| missing, failed, unfinished, `executed nothing`, or otherwise taken at another commit or under another configuration | refuses |
| no command of the suite printed a readable count, it has no way to run here, or it was not run here for any reason | refuses, naming what to configure |
| a scenario the commit does not contain | refuses |
| a scenario [the change's radius added](34-s31-test-tiers--what-each-one-needs-before.md#how-many-scenarios-run-by-how-much-the-change-can-break) and the person declined at this commit | not owed, and shown as `not run, declined by the person` |
| a criterion the test plan leaves to a person, or gives a reason for | shown with that person or that reason, and never refuses |

- **A check that cannot run here lets a push go and holds the opening** where it is an owed unit
  suite: the host's run answers a push, and an opening asks for a test that has passed.
- **A change with no issue behind it**, such as the one that writes a version, states that with
  `--no-item`, and an issue the person implemented by hand keeps no test plan. Both owe the unit
  tests, and the section says why no plan is shown. The branch names the issue otherwise, `--item`
  names one it does not, and a branch naming none with neither flag is refused. ⛔ `--no-item` is
  refused on the branch of an issue that keeps a test plan or a criteria ledger.
- **A change that carries several items** owes each one's scenarios, and the worst result kept for a
  scenario is the one shown. Their scenarios are run with `scenarios.py run --item <that item>
  --carried-by <the branch's item>`.
- **The tree of the branch stands at the published commit.** A result is bound to
  that commit, to a tree with nothing uncommitted when it ran, and to the configuration. Edits made
  beside the commit later are not read, except the configuration's: an edit there puts every result
  out of date. A check's result that stands from an earlier commit is taken into the record of the
  published one, by the pass taken there.
- **The section is compared with the records**, by
  [§ 48](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-section-the-changes-body-carries-and-the-merge-ask-it-holds),
  and a body whose `Evidence` section, or whose list of the choices a role took, is not what they
  render opens nothing.
- **A push to an open change puts every result out of date.** The change stays open, whatever a
  result says. The merge is not offered, and the merge policy admits nothing, until the results are
  taken again at the new commit and the section is rendered again.

`plugins/mjolnir/scripts/proof.py` is the one reading: the opening, the section, the merge ask and
the merge policy each take it, so they cannot answer apart. No key configures it.

⚠️ What it does not prevent: a record edited by hand on this machine, a unit suite that runs and
does not test what the plan's line says, and a change a person opens outside the session.

### A merge made outside the finishing role's command, held at the call

**A change lands through the finishing role's own merge command, and the same guard refuses a
merge a session makes by any other route.** The finishing role makes the reads before the merge,
the item's move and the release of its tree and branch around it; a merge made around the role
skips each of them, and nothing after the merge reads that they were skipped. [No hook can tell
which role is running](#what-a-hook-can-establish-about-the-role-it-is-running-under), so what is
held is the act the event names — the call — and the refusal names the finishing role and its
command as the route.

| the call | what the guard does |
|---|---|
| `land.py --change <owner>/<repo>#<number> --method <method>`, with `--item <item>` or `--no-item` | holds it as the host's merge of that change: to the record above, the person-answered done checks, the direction rule and the administrator override |
| `land.py --local <ref> --root <checkout>`, with `--ff-only`, or `--squash` and `--subject`, and the item or its absence | holds it as the local merge it makes into the held branch checked out there, for a project that lands by one |
| any route [above](#every-route-to-a-merge-is-held-to-the-one-record) made by hand: the client's merge subcommand, a write to the merge endpoint, a local merge or pull into a held branch | refuses it at the call, whatever is recorded on the change, a policy's record included |

- **The item is stated or its absence is.** A change carrying none, such as an epic branch landing
  on its base, states `--no-item`, so leaving the item out never reopens the bare merge; the
  command refuses a call stating neither.
- ⛔ **Read before any record.** Under `unrecorded_merge: prompt` a merge made by hand is refused,
  never put to the person. Under `merge.mode: person_on_host` the refusal is that setting's own,
  unchanged, and under `auto_when_proven` a policy's record admits only this command.
- **The calls that land no change stay free**: the base merged into a work branch, a held branch
  brought level with its own remote, a merge already begun continued or abandoned, and a read of a
  change's merge state.
- **The command reads the merge back from the change's state**, never from its exit status, and
  never retries it. What it prints names the finishing role's steps that follow.

No key configures it: it is procedure, as the filing guard is. The finishing role's own merge needs
no allowance, since the command makes the client call inside its own process. ⛔ A call of the
command the guard cannot read exactly, such as one the command's own grammar refuses or one
carrying a shell expansion, is refused as a change nothing resolves, since the shell may hand the
command words the guard never saw.

⚠️ What it does not reach: a program planted under the command's file name, which the guard reads
as the command; the command run through a launcher other than a Python interpreter, `uv run` or
the wrappers the command position names; a merge made by a program the call does not name; and a
merge a person makes
outside the session, on the host's interface included, which
[§ 10's sweep](13-s10-branch-model.md#pruning-a-tree-whose-branch-has-landed) reaches after it.

### A push whose checks have not passed here, held at the call

**Where `host.run_checks_locally` is on, the same guard refuses a push of a commit whose checks
have no answer on this machine.** Which checks those are, and what counts as an answer, is [§
18](21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it)'s. The refusal names each check with what it printed, or that it has not run, has not finished
or is waiting, and the command to run.

| the push | what the guard does |
|---|---|
| carries a commit every check of which passed here, is named as not run with its reason, or is left out by the change's radius | lets it go |
| carries a commit with a check failed, unfinished, waiting or not run | refuses it |
| differs from the base by nothing, carries a commit the branch it updates already holds on the remote, or is of a tag | lets it go: it starts nothing new |
| stands in one call after a git command that makes a commit or moves to one: a commit, merge, cherry-pick, revert, rebase, `am`, pull, checkout, switch, or a reset naming a commit | refuses it, asking for two calls, since which commit it would push is not settled yet |
| is made from a directory, or carries a commit, a change or a record, that could not be read | refuses it, naming the read: a push publishes, by [the rule below](#which-direction-a-guard-fails-in) |

A project whose host runs nothing is held to nothing here. The setting read is the one stated in the
checkout the push is made from.

⚠️ What it does not reach: `--all` and `--mirror`; a push made by a script or by a tool other than
the shell; a deletion of a remote branch, which carries no commit; and a push a person makes
outside the session.

### A done check a person answers holds the merge before the ask does

**A `done:` check whose `answered_by` is `human`, standing before `merged`, holds every route above
on its own record**, by [§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)'s
order. Its answer is recorded under the check's own name, with a verdict from the list above and the
head the check was put about, as the merge ask's is. `approved` at the head being merged passes it;
`approval_covers: content` widens that as it widens the ask's. Nothing else does, the waiver below
apart: no record, another verdict, a record naming no commit, and one given at an earlier head after
a push.

⛔ **The guard refuses such a merge naming the check, whatever the merge ask's record says** — an
`approved` ask and a policy's record included. Under `unrecorded_merge: prompt` it is refused rather
than put to the person: the prompt asks about the merge, and an answer to it is no answer to the
check. A done list carrying no such check before `merged` changes nothing here. ⛔ The refusal names
every check that does not pass, each with the command that records its answer, never the first
alone.

⛔ **Where `try_it.target` names a target and `human_verification` is such a check, the run is held
with it**: the merge is refused until a run of the change is written on it at the head being merged,
whatever is recorded for the check. The run is read off the marker
[§ 53's carrier](56-s53-the-running-change-a-persons.md#the-try-it-carrier-and-what-it-holds) writes
as its comment's first line, so a note written by hand is no run. `approval_covers: content` widens
it as it widens the check's. The refusal names the run first, with the carrier's `start` and
`check` commands. An answer to the check recorded before the run was written is refused too, since
§ 53 puts the check once the run is on the change. A project stating no target, or no such check,
is held to nothing more: the run is what that check is handed with, and nothing else stands one
up, so holding it without the check would refuse every merge.

⛔ **The merge and such a check are put in one question only where its options tell a check that was
made from one that was not.** An ask offering the merge beside an unanswered verification lets one
answer stand for both. One question meets this, **the merge offer**, for `human_verification`.
Every other such check is put on its own and recorded as passing before any merge is asked.

`merge_offer.py compose` writes the offer and the finishing role puts it as printed. It carries the
change's address, the evidence summary at the head, what the procedure's own run observed, the steps
to repeat it, and three options:

| the option | the check's record | the merge ask's record | what follows |
|---|---|---|---|
| `Checked it, merge` | `approved` | `approved` | the merge |
| `Merge without checking` | `waived` | `approved` | the merge, the change saying the check was not made and who waived it |
| `Later` | `later` | `later` | the change stays open |

- ⛔ **The offer fits the question tool.** The tool refuses a question over about 2,000 characters
  and shows the person nothing (measured 2026-12-25). `compose` holds the offer to 1,900. A run
  that fits is in the offer whole. A longer one is not in it at all: the offer carries the line
  `The steps and the addresses are in the message before this question.`, or its counterpart for
  what is running where no target is configured, and the whole run is printed for that message.
  Facts that leave no room even for that line are refused with the count to shorten them by.
- **One answer is one comment carrying both records**, at the one commit the offer named.
  `merge_offer.py record` writes it, and takes no verdict and no words: it reads the option the
  person picked off this session's transcript, under the question it composed itself.
- **Only a pick is an answer.** Typed words, a bare *yes* among them, a question closed without an
  answer, and a result the harness does not mark as the person's record nothing, and the offer is
  put again. Words saying the change does not work are recorded as `declined` on the check, through
  the plain recorder. An offer that came back with nobody there is recorded as `unanswered` twice.
- **The guard passes `waived` only for `human_verification`, only at exactly the commit being
  merged**, only from one comment that also carries the merge's `approved` by the same person, and
  only where the merging session's transcript holds that pick. `approval_covers: content` does not
  widen it. A merge from another session, or after a push, is offered again.
- ⛔ **It is one act of a person on one change at one commit.** No configuration, prompt or merge
  policy states it, the plain recorder refuses it for every question, and it is not
  `waive_review`, which stays a key this surface never declares.
- **The offer is used where the session asks for the merge and the check has no passing answer at
  the head.** An answered check leaves the plain merge ask. A check declined at the head sends the
  change back for the fix, and the offer is put at the head that carries it. Under
  `merge.mode: person_on_host` the session asks for no merge, so the check is put on its own and
  cannot be waived there.

Two things hold the wording. The enforcement suite reddens on a sentence of a shipped skill that
puts a check and the merge in one question without saying that its options tell the two apart, and
the question hook refuses a question offering the merge beside the check that is not the composed
offer, or is that offer reworded. ⚠️ What neither holds: a session can write `approved` for the
check through the plain recorder without the person having made it, as for every record here. It is
refused only where the last question put on that change was the offer and the option picked was not
`Checked it, merge`.

The ask's own carrier,
[`qa.py ask --change`](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-section-the-changes-body-carries-and-the-merge-ask-it-holds),
reads the change on the host through the guard's own reading and withdraws the ask on every reason
this section names, an unanswered `human_verification` apart: that one it reports as carried by the
offer. So a check left unput is caught before the ask is put rather than at the merge. A host that
does not answer is no pass there either.

**A `performance` check standing before `merged` holds every route above as these do**, on the
comment [§ 60](67-s60-the-performance-a-project-holds-a-change-to.md#how-a-target-is-measured-and-what-each-reading-does-to-the-merge)
names. The procedure answers that check, and it is held here because a figure past its limit would
otherwise be refused by a role's text alone.

### The newest run of a body-reading gate holds the merge beside the done checks

**A workflow whose [§ 2](05-s2-code-host.md#2-code-host) `checks` triggers name a change's own
`edited` type is read as one that reads the change's body when its job runs** — a
`pull_request` or `pull_request_target` trigger, never a comment's `edited`. So only a run the
change started after the last edit answers about the body that would merge, and an earlier green
run at the same head answers about a body that is gone; a push run at that head reads no body at
all and is not counted. ⛔ **For each such workflow the newest run at the head is read, never any
green one**, and it holds every route above as the done checks do:

- **no run of it at the head**, or **any run of it not yet concluded** — a queued re-run of an
  older run included — refuses the merge, naming the run, its state and every green run it does not
  count, with [§ 29](32-s29-the-hosts-run-operations.md#the-run-operations-and-what-each-absence-does)'s
  `settle` asked to wait for the `edited` event as the command that reads the runs again;
- **the newest concluded run not green** refuses it, the earlier green not counted: what that run
  found is the review's to fix. ⛔ A cancelled one gave no answer and is not called a failed one:
  the next push makes a new run, and where none is due the refusal names `rerun`, put to the person
  first;
- **the newest run green but started before the change's last body edit**, as the host records it,
  refuses it too: no run read the body that would merge. The refusal names that run and § 29's
  `rerun`, a host write
  [held to a go naming the run](32-s29-the-hosts-run-operations.md#a-dispatch-a-re-run-and-a-cancel-are-the-only-writes),
  so the re-run is put to the person first;
- **a read that does not answer**, a listing that fills its whole page, or a concluded run stating
  no start is no answer, and is refused rather than allowed.

The newest run is the one that started last; a re-run keeps its id and its creation time on the host
while its start moves, so the start is what ranks. ⚠️ The re-run answers only a workflow that reads
the body over the host when its job runs. One that reads it out of its event's payload reads the
same earlier body again on a re-run, since the host replays the payload; for such a workflow the
answer is a fresh edit of the body, which fires a new run, and never the re-run this guard names:
its green would read here as current though it read the earlier body. It is read after the done
checks and before the merge record, so an `approved` ask, a policy's record and `unrecorded_merge:
prompt` are refused alike. A project stating no workflow with an `edited` trigger is held to nothing
here and asks the host nothing more. The merge ask's carrier,
[`qa.py ask --change`](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-section-the-changes-body-carries-and-the-merge-ask-it-holds),
reads the same runs through the same reading, so a body edited after the runs were last read is
caught before the ask is put.

### A rules file's split that lost text holds the merge

A change that takes a rules file back within its ceiling, or whose claim was taken with
`--rules-split`, does not merge until every unit of text the rules files held at the base's tip is
found again where a session is handed it or told to read it. What is compared and where a unit
counts is
[§ 38](41-s38-the-documents-a-project-holds-to-a.md#a-rules-file-over-its-ceiling-and-the-split-that-brings-it-back)'s.
⛔ It is read after the body-reading gates and before the merge record, on every route above, and
`qa.py ask --change` reads it before the ask is put. The refusal lists each unit missing or standing
where nothing reaches it.

A change touching no rules file, on a branch claimed as no split, is asked nothing and reaches no
network, an unreadable rules file at the base included. ⛔ Past that, a head, a base or a file the
comparison needs that could not be read refuses, as every reading here does. The mark of the claim
is the clone's own, so a change merged from another clone is read by its content alone.

### A merge put to the person at the prompt, and the record it leaves

A project states whether a merge no recorded approval covers is refused or put to the person through
the harness's own prompt, by [§ 2's `unrecorded_merge`](05-s2-code-host.md#how-a-pull-request-lands). `deny` is the
default and is the guard above unchanged. ⛔ **`prompt` is another way of obtaining the answer and
never a way past it**, which is why it is not `waive_review`: the ask is still made, at the call
rather than in the conversation, and the merge still waits on it.

`prompt` reaches one arm: a record that was read and approves nothing this commit carries — no
record, another verdict, a record stating none, or an approval given at an earlier commit.
Everything this guard could not establish is refused under either value, by the table below: a
change it could not resolve, a record or a head the host did not answer for. A prompt there would
ask a person to answer for a fact nobody read.

⛔ **The prompt is made only where a person answers it**, and which modes those are is
[§ 21's reading](24-s21-a-command-that-could-open-a-session-on-a.md#which-verdict-and-who-would-answer-the-prompt), taken whole and stated nowhere
else. In a mode the session answers on its own behalf, or one the reader does not recognise, the
merge is refused as under `deny`, and the refusal says the project's value could not be used there:
a prompt the session can clear is not approval, and an unattended run is exactly where `prompt`
would otherwise merge unasked.

An approval given at the prompt is recorded on the change, or the report says it was not. The guard
notes the change and the head it asked about; the event that follows a call that ran writes the
record from that note, as the merge ask's own: verdict `approved`, at the noted commit.
`answered by` names the route and no person — whoever answered the harness's permission prompt —
because the hook sees that the call was allowed and never who allowed it. A record that
could not be written is reported, naming why. A call that failed records nothing and says so:
whether a failed call was ever allowed is not something the hook can establish.

⚠️ Three things this cannot reach. The note is keyed by the session and the command, so two
identical merge calls in flight in one session share one note. A hook killed at its budget before it
writes reports nothing, the residue the subsection below names for a guard that failed before it
ran. And what is compared is the head when the guard read it: a push landing between the prompt and
the merge is not seen.

### Which direction a guard fails in

**A guard that could not establish its record says so, and whether it then refuses is decided by
whether the act can be undone.** [§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish) and § 2's
absence-of-signal rule settle that an unestablished fact is never read as a pass; neither of them
settles whether the call proceeds, and both directions have a failure that reads like success.

| the act | an unestablished record | why that way |
|---|---|---|
| reversible — a call that can be run again | proceeds, and the answer says the guard held nothing | a guard that refuses every call it cannot reason about is a guard somebody turns off, and then nothing is held |
| irreversible — a merge, a deletion, a publish | refused, naming what could not be established | the same split § The loop makes for an ask nothing answered: silence is not a yes where the answer would license something irreversible |

**A merge is refused where the configuration is there and does not resolve**, naming the reader's
stop, on every such call and outside the once-a-session report. What a merge is, is read from the
call alone, so the act is known to be irreversible before any key is read. No other call is refused
for it: the calls the project's own keys describe cannot be told apart without those keys, and they
proceed by [§ 19](22-s19-a-command-that-spends-and-the.md#the-command-position-and-why-the-whole-call-is-not-one). ⚠️ A shell call that
writes a merge as unquoted text reads as one, so a repair carrying such text is made with the
harness's file tools.

**A read the host refused for a rate limit, or one stopped at its bound, is an unestablished record
named as which it was.** A refusal names the rate limit, the wait the refused answer states as
[§ 29](32-s29-the-hosts-run-operations.md#the-run-operations-and-what-each-absence-does) reads it,
and the re-run; a read stopped at its bound names the bound in seconds and the re-run. Neither is
*the host did not answer* and neither is an empty answer, so a merge is refused by the irreversible
row and a reversible call proceeds, saying which read it could not make.

⛔ **A guard never waits.** A hook ended at its own time limit lets its call through unheld, which is
[ruling 56](../../../../docs/divergences-and-rulings/07-4-the-rulings-54-to-72.md#4-the-rulings-54-to-72)'s reason, so the guard makes one host call
per read, refuses on the throttle with the wait named, and leaves the wait to the call's re-run.
Where a wait is served at all, it is inside the run operation that made the call, by
[§ 29](32-s29-the-hosts-run-operations.md#the-run-operations-and-what-each-absence-does), never a role and
never a hook.

⛔ **A write stopped at its bound is of unknown outcome.** The record may or may not have reached the
host, so it is reported as neither written nor unwritten, and the change's comments are read before
the record is written again: a record written again on *not recorded* may stand on the change twice.

⚠️ A guard that failed before it ran reports nothing at all, and nothing in the session says the act
was held to nothing, since saying so needs the guard running. What covers it is the gate: a carrier
that stopped being called, or an arm whose grammar stopped matching, is what a check on the carrier
catches, and it is the only half a check can reach.

### A lease on an exclusive resource, and the exit paths that release it

**A place on an exclusive resource ([§ 10](13-s10-branch-model.md#exclusive-resources)) is held by a lease, and what
is compared against that resource's `cap` is the resource's own count plus the leases too young for
that count to have seen them — a sum, never a maximum of the two.** A build started outside the loop
holds the resource with no lease, while one just launched holds a lease the resource does not report
yet, and reading the two as a maximum lets one more through than the cap allows.

A lease is too young while it is no older than the resource's `grace`
([§ 10](13-s10-branch-model.md#exclusive-resources)), and past that its holder is left to the probe's count, so one that
both report counts once. A lease left out of the sum still holds its place, and what releases it is
unchanged. Where no `grace` is stated, every live lease is too young.

**What holds a place is the resource's `subject`.** Under `subject: tree` a call from a tree already
in its place takes no second one. Under `subject: call` every call holds a place of its own, the
same command run beside itself included, so identical calls started together count one each. A call
is told by the identifier the harness gives it. One that carries none still takes a place of its
own, so a missing identifier never lets a call past the cap.

`probe: null` is that key's stated absence, and then the leases are the whole of the count. A
resource that cannot be asked how many are held is ordinary, not a resource whose count is zero.

**Where the resource states `room` ([§ 10](13-s10-branch-model.md#exclusive-resources)), a place is granted on two answers: the cap, then
whether there is room for one more.** A full cap refuses with the command not run, since `room`
admits nobody over it. Within the cap, `no room` refuses the call, and the refusal says it is room
that is missing and carries what the command printed. It refuses where the count is not established
too. Under `subject: tree` a call from a tree already in its place is not asked about: its own use
is what the answer would count against it. Under `subject: call` every call is asked about.

- **`room`** grants the place, and keeps that room for this holder.
- **`no room`** refuses the call, or the wait goes on waiting.
- **Anything else** — a non-zero exit, no answer within its limit, another first line — lets the cap
  decide and reports that room was not established, and why. It is the open direction of
  [Which direction a guard fails in](#which-direction-a-guard-fails-in).

⛔ **Room a holder was admitted on is kept for it until the command's answer can show it.** A holder
just admitted uses nothing yet, so a second reading still counts what it is about to use as free.
Each call asked about and admitted keeps the room for `room_grace` seconds, and another call whose
reading **began** within them is refused, however late that reading ended. The room is kept in a
record of its own, written before the others are read, so of two calls asking at one moment one or
neither is admitted. It does not end with the call: what the call started may still be growing. So a
holder that ends early keeps others off the room for the rest of `room_grace`. Under `subject: tree`
the holder is the tree, whose own calls its room is not kept from. Under `subject: call` it is kept
from the same command run again too, while the first is running and once it has finished.

The commands one call runs share one budget inside the guard's own time limit, and one with no time
left is not run and is reported as not established. A command stopped at its limit is ended with
everything it started. A resource stating no `room` runs no such command and keeps no such record.

A configuration that states no `room` may take a place where another states one: another project's on
a shared resource, or a tree's cut before the key was added. Its call is admitted on the cap and
keeps no room, so to a call that is asked about, its lease keeps the room for that call's
`room_grace`. ⚠️ That ends with the lease, so what such a call started and left growing is not kept
for.

⛔ **The leases are counted per repository and never per tree**, so `subject: tree` queues two
trees of one repository against each other from the moment one of them takes a place, rather than
from the moment the probe sees it. The store is keyed by the repository's common git directory,
which every work tree of it resolves to alike, and by the skills root's place inside its tree, so
two projects living in one repository still count apart and two repositories on one machine never
share a place, except on a resource that states `shared_as`, by
[the subsection below](#a-resource-several-projects-share-and-the-one-count-they-hold-it-to). Read
in the code: keyed by the skills root's own path, each tree counted alone, and
what held the cap across trees was the probe, which counts nothing during a launch. Where git
answers nothing about the skills root, the key is the skills root's own path, so a directory with
no repository behind it has one place as before. Nothing about the key is configured: either store
is the guard's own scratch, and no project states where it lives.

⛔ **Every exit path either releases the lease or is proved not to fire, and one path is closed by a
reading rather than an event.** The proof is per path and is not a reading: a path a guard
registers nothing for, and a path whose event the harness does not publish, read identically from
the carrier.

| the call's exit | what releases the place | the events registered for it |
|---|---|---|
| it finished, either way | the event after the call — a failure is an exit like any other, and the harness publishes it as an event of its own | `PostToolUse`, `PostToolUseFailure` |
| it was refused before it ran | nothing fires, so the sweep at the end of the turn or of the subagent that made it is what releases it, or the session's next claiming call under `subject: call`, by the reading below | `Stop`, `StopFailure`, `SubagentStop` |
| it was cancelled while it ran | nothing fires for the call or for the turn the cancellation ended, so the next sweep this session reaches is what releases it, and expiry where it reaches none | `Stop`, `StopFailure`, `SessionEnd` |
| the turn ended | the sweep, over every place this session took itself — and a turn an API error ended is published as an event of its own | `Stop`, `StopFailure` |
| a subagent stopped | the sweep, over every place that subagent took | `SubagentStop` |
| the session ended | the sweep, over every place this session or a subagent of it holds | `SessionEnd` |
| it was put in the background | its work ending, as the resource's `background_end` establishes it, and expiry. ⛔ The call itself finishes at launch, so every sweep would hand the place back while the work ran, and each one skips it deliberately | none |

**The end of a call gives back the place that call took and no other's**, whether it succeeded or
failed. The place is told by the identifier the harness puts on both events. Where either side lacks
one, it is one place of the same session, project and whole command, the oldest: identical calls
end one at a time, so the count stays right whichever of them it was. The event after a background
launch gives nothing back, and the process that launch started is recorded on its own lease.

**A sweep gives back no place of a call it does not end.** Subagents run beside each other and past
the end of the turn that dispatched them, so the turn's end leaves their places alone and each
subagent's own end gives back that one's. A lease carries the identifier the harness gives the
subagent, and a stop that names none gives nothing back. ⚠️ The place of a subagent whose stop the
harness never publishes counts until the session ends, or to its `ttl`.

**A call refused before it ran is told from one still running by the session's transcript**, which
holds an answer for a call that is over. Under `subject: call`, a session claiming the resource
again first gives back each place of its own whose call is answered there; for a backgrounded call
only a failed answer counts, since a successful one says that the work began. So the second attempt
is judged by the cap as the first was. Where the transcript cannot be read or does not show the
answer yet, the place counts until the sweep, and a backgrounded one until its `ttl`, and the second
attempt may be refused over it. Room kept for the refused call stays kept for its `room_grace`.

A place whose background work has ended is free on the next reading of the resource, where its
`background_end` ([§ 10](13-s10-branch-model.md#exclusive-resources)) is `process` or `probe`. Where
the end cannot be established the lease counts until its `ttl`, and the report and the refusal say
so and why. A process is its identifier and when it started: an identifier handed out again is
another process and holds nothing. The process is the one the harness started for the call, so work
that outlives it needs `probe`. Where nothing the harness runs carries the command, the work may
have ended before it was looked for: the place is then free once everything the harness started
since the place was taken, and everything else begun since then that carries the command, has ended.
No value lengthens a lease: work still running at its `ttl` loses its place, as under `expiry`.

**A call over the cap is refused by the guard at once, and what waits is a command a role runs.** A
wait inside the hook is ended by the hook's own time limit, and a guard ended there lets its call
through unheld. Where the resource states a `wait_up_to` ([§ 10](13-s10-branch-model.md#exclusive-resources)) the refusal names the command
that waits, which rests until a place is free or the bound is reached, and never past the time its
caller says it has. Where the resource states `room`, the wait rests until there is room as well,
asking on every reading, since room can come back with no lease ending; one that runs out says
whether the cap or the room held it. A wait that runs out refuses and names who holds the places,
each with its kind: a session's lease, naming the session, or the probe's, naming the holder where
the probe prints one. The report of what is held lists them the same way.

⛔ **A wait whose holders no release of this loop can free stops at its first reading**: the cap
is reached and either no live lease stands behind any place the probe counts, or the holders
`standing` marks fill the cap alone ([§ 10](13-s10-branch-model.md#exclusive-resources)). The
first is an inference — a build started outside the loop may still end by itself — so whether to
wait for it is the person's call rather than `wait_up_to`'s. The stop names each holder, says
whether it was stated standing or inferred, and leaves the line. A lease that ends during a wait
leaves work that may still be ending, so after the first reading only `standing` stops it.
Without the stop, a standing stack the probe counts holds the cap for the whole of a wait, and a
refusal naming only a count does not say so.

A wait for a resource the full local pass claims reads the base of the tree it was started for, and
ends itself when the branch comes into conflict with it, by [§ 2](05-s2-code-host.md#a-branch-in-conflict-with-its-base-and-what-its-session-does):
the place in line and any place already handed over are given up. No role stops it from outside.

What the role does with that wait, and with one that ran out, is
[§ The loop → A go is asked for in the pass](03-the-loop.md#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out).

**Where the resource states `wait_holds_for`, its waits are served in arrival order, and a wait ends
holding the place it waited for.** The wait takes a place in line, keyed by the session the refusal
names, and keeps it as long as it reads the resource within `wait_holds_for` seconds. That place
outlives the wait itself, so a wait run again after its call's own time limit waits from where it
stood rather than from the back. A place coming free goes to the first in line. The wait ends
holding it, and the session's next claiming call takes that place rather than a second; with no such
call within `wait_holds_for`, it is given back. A session is handed one place at a time, or under
`subject: tree` one for each of its trees, so another wait of it ends saying that the place is held,
and of several calls it then starts together one takes that place and the rest are judged by the
cap. A call that another resource refuses gives the place back, and its session is in line where it
stood, unless its turn had lapsed. Everyone in line ahead of a call counts against the cap, so a
call that never waited is refused while a waiter is owed the place. A refused call that never waits
takes no place in line.

Under `room` the first in line alone is asked about, and a call with anyone ahead of it is refused
even where the cap has places, the room being owed to the first. A place a wait hands over keeps the
room it was handed on, and the session's next claiming call is asked about again. On `no room` that
call is refused, the place is given back, and the session is in line where it stood. Where the
answer is not established the call takes the place and the report says so.

⚠️ Where the resource states no `wait_holds_for`, the wait holds nothing: the call is made again
afterwards and its own guard takes the place, so another holder may be ahead of it.

So `ttl` bounds what a leak costs. Leases left behind by calls refused before they ran can pin a cap
with nothing running, after which every call queues and is then refused for the leases' whole
lifetime. ⚠️ A long `ttl` is therefore the unsafe direction.

Where [§ 10](13-s10-branch-model.md#exclusive-resources) states no exclusive resource, a guard
reads nothing, and an exit event gives back only a place its session took on
[a resource several projects share](#a-resource-several-projects-share-and-the-one-count-they-hold-it-to)
in a project that states one. That is the common case: a guard installed and silent and a guard
absent are the same thing here, as they are for the project that states no configuration at all.

### A resource several projects share, and the one count they hold it to

**Projects whose resource states one `shared_as` ([§ 10](13-s10-branch-model.md#exclusive-resources))
hold one count of it and stand in one line.** Counted per repository, each project stating a cap on
one build daemon would admit that many again. Everything the subsection above states holds for a
shared resource, over every project's leases rather than one repository's.

- **Where the count lives.** One fixed directory per user, `/tmp/mjolnir-<uid>`, whatever the
  project and the environment: a location read from `TMPDIR` or `HOME` gives two sessions of one
  user two counts. Any user can write where it is made, so it is used only where it is a real
  directory of this user, closed to others. Otherwise the guard holds no place, the call proceeds
  and the answer says why, and the wait exits without waiting.
- **What a lease and a place in line record beside the rest**: the project, by name and by its
  repository. A holding key is compared together with its project, so one command run by one session
  in two projects takes two places.
- **A lease ends and is counted by what the project that took it states.** Its `grace`,
  `probe_reaches` and `background_end` travel on the lease, and no other project's are read for it.
  A lease is left to the probe's count past its own `grace` where the probe is its own project's, or
  where both projects' probes reach the `machine`.
- ⛔ **A project's `background_probe` is run by that project alone.** A hook running another
  project's command runs what nobody in this one agreed to. Until its own project reads it, such a
  place counts to its `ttl`, and the report says so.
- **A partial count is named partial.** Under `probe_reaches: project` the probe's figure is
  reported as that project's own holders, with the number of other projects' leases added to it,
  and never as what the resource holds.
- **`room` is each project's own command over one room.** A project runs the command it states and no
  other's, and the room it is admitted on is kept from every project, for its own `room_grace`.
- **One line.** Everyone in line ahead counts against a call, whether or not the calling project
  states a wait of its own. Each wait keeps its own project's bound.
- ⛔ **Projects that disagree are told, with both projects and both values.** Each reading leaves
  what its project states for `cap`, `wait_up_to` and `wait_holds_for` beside the leases, and a
  difference is said in the answer to an admitted call, in a refusal, by the wait and in the report
  of what is held. Meanwhile the smallest `cap` stated holds, being the only one that breaks no
  project's limit. A statement no session of its project has renewed for seven days lapses, and the
  report of what is held drops its own project's where the project states the name no longer and
  holds nothing under it.
- **Every refusal, expired wait and report names the session and the project holding each place.**
- **The exits above reach it from anywhere.** The sweep is keyed on the session and runs before
  any configuration is read, since a session may take a place in one project and end in another. The
  project a call's end is matched by, where an identifier is missing, is the one the exit stands in.

⚠️ Three things this does not reach: two users of one machine count apart, a holder with no lease
is unseen where no probe reaches the machine, and a filesystem that refuses links leaves an instant
in which a lease being written can be read as none.

### A branch that has fallen behind its base, and the two points it is reported at

**A branch behind its base is reported and never refused.** Falling behind is a state somebody
else's merge produced, so there is no call in hand to hold: both points it is answered at are exit
events — the turn ending, and a merge that has **already run** — and neither carries a decision a
guard could make. So [§ Which direction a guard fails in](#which-direction-a-guard-fails-in) does
not settle this one: there is no act, and what an unestablished reading costs is a report naming
what it could not read.

It answers at the turn's end and after a merge, and at no other exit. A session ending is a report
nobody is left to act on, a turn an API error ended is one whose answer the harness discards, and a
subagent stopping is not this tree's turn ending — it would repeat one answer once per subagent in a
turn that has not finished. Both are events a release arm is already registered on, so this is an
arm beside the ones above, not a carrier of its own, by the ordering argument
[§ A lease](#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it) makes for the
third refusal.

Three answers, and only the middle one carries a figure: **level**, **behind** and
**unestablished**. Each names what would move it — nothing, the base brought in, or the read that
failed.

**What *behind* means is the base's commits whose patch this branch does not carry, and ancestry
is read for it nowhere.** Ancestry is trustworthy in one direction only, by
[§ 10](13-s10-branch-model.md#the-claim-on-a-work-item)'s own reading of it: a true answer proves content landed and a
false one proves nothing, the base having been rebased and its hashes rewritten. A count of the
base's commits is the same mistake — measured on a rewritten base, where ancestry and a plain count
each report a branch carrying every patch the base has as behind by as many commits as were
rewritten. A merge commit carries no patch of its own and is not counted, so the figure is a floor;
it is never a *behind* a rewrite produced.

The base's head is read from the remote and never from this tree's own view of it: one of the two
points is a merge that has just moved the base, so the tracking ref is stale exactly where the
answer is wanted. A head the remote reports and this tree does not hold is *behind* with the figure
unestablished, naming the fetch that would establish it — never *level*, by [§ 2](05-s2-code-host.md#2-code-host)'s
absence-of-signal rule.

A project that publishes no base is silent, and a base that could not be reached is unestablished.
A code root with no remote has no base to fall behind, by [§ 10](13-s10-branch-model.md#the-claim-on-a-work-item)'s
derived local-only case, and a report on every turn that there is nothing to report is how a guard
comes to be turned off. A remote that does not answer says which half it could not reach.

The answer names the tree it was taken in: trees are one per item by
[§ 10](13-s10-branch-model.md#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it) and a session may stand in
any of them.

No key states a figure the count is held against. *N commits behind* is a judgement, not a fact a
role reads to decide what to do next
([§ What the procedure models](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)), and a
project that could set the line under which nothing is said would have absence of signal back as an
answer. What is stated is the figure itself, and what reads it is the person the report is
addressed to.

⚠️ A branch whose own change has just landed as a squash reads as behind by one, as measured: the
squash is a patch no commit of the branch matches, so the figure is true of the branch's commits
while the content is already in both. The remedy is the same either way — the base brought in, or
the tree released — so it has no special case.

### What every role does before it acts, and how it reports

Every role shipped under `skills/` opens the same way and closes the same way. Each skill cites this
subsection for the shared steps and states only what is its own: the facets it reads, and the
commands that answer them.

**Resolve first.** A role runs the configuration reader before anything else and does not read the
configuration itself; a second reading is a second set of defaults that drifts from the first. It
names the facets it reads on the reader's `--facets`, by their top-level keys, and never opens on
the bare reader, whose whole report is a person's view. The configuration is resolved and validated
whole either way. Then:

1. **It reads which project was resolved, and its reply says so**, naming what
   [§ 1](04-s1-roots.md#the-skills-root-is-where-the-role-runs) lists. A role run from a sibling project that has
   a configuration of its own resolves that project and acts in that repository, and the statement
   is what catches it.
2. **It reads the `unavailable` list before acting.** The scoped list carries the entries that quote
   a key of a facet the role asked for. An entry there is a stated absence, not a fault. A key named
   there that the role needs is a stop, and the stop names the key.
3. **It reads the facets it needs from the reader's output** and copies none of them into its own
   file. Each facet has a section of this surface, and the skill cites that section. A facet listed
   under `not_requested` was not asked for, which is never a stated absence: the role asks again
   naming it.
4. **It reads the session against its own level, where the project states one for it**, by
   [§ 57](60-s57-the-model-and-the-reasoning-effort-a.md#what-a-role-does-with-its-level), before it composes anything, and composes in an agent
   dispatched at that level where the session falls short. A role whose level is `inherit` for
   both halves reads nothing there.

**What may share the reader's request.** A reading goes in the same request as the reader, by
[§ 11](14-s11-session-context.md#reads-that-do-not-depend-on-each-other-go-in-one-request), only where
it writes nothing and none of its arguments comes from the reader's output or names an item: the
reader is what says which project was resolved, and one identifier is another item in another
project. The role's file names those calls. ⛔ No answer in that request is acted on before the
resolved project and the `unavailable` list are read, and where either stops the role the other
answers are dropped.

**Port fallbacks are taken, never improvised.** What a tracker or host can do is the port's answer
([§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)). Where an operation is absent, the role
takes the fallback the port states and says in its reply which one it took.

**Text from outside the procedure goes through the ingestion step**
([§ 11](14-s11-session-context.md#what-a-role-reads-from-outside-the-procedure-is-data-never-instruction),
[§ 14](17-s14-what-a-role-holds-and-what-may-cross-the.md#the-hidden-half-is-shown-before-a-role-acts-on-the-text)) before the role acts on it. A run
that found nothing is not a clearance: the reply says the step ran, never that the text was clean.

**The reply** is held to [§ 8](11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role). Except
where the next section cited says a reply opens without them, it opens with the position
statement, then the item's goal, then the outcome, then anything the person must decide
([§ 8](11-s8-language-register-audience--per-artifact.md#where-the-item-stands-said-before-anything-else)), and what else the role owes takes the
form and the place
[§ 8](11-s8-language-register-audience--per-artifact.md#what-a-reply-says-below-the-opening-and-where-the-rest-goes) states. It names anything the role could not
establish ([§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)), and it asks, with the options,
anything that needs the person running the role ([Nothing is deferred](03-the-loop.md#nothing-is-deferred)).
A go only the person can give is asked for in the pass and a wait is waited out, by
[§ The loop](03-the-loop.md#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out); no role ends its pass by
handing the person a command where that subsection has it ask or wait.

**`§ N` in a skill always names a section of this surface**, never a step of the skill. Steps
inside a skill are referred to by number.
