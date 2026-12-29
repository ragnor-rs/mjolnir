## 4. Work-item facets

### 4.1 Type

```yaml
work_item:
  type:
    carrier: native | label | none           # required; absent_reason
    label_prefix: "type:"        # when carrier is label
    values: [bug, feature, task]
    absent_reason: "…"           # required when carrier is none
```

Native on one tracker, absent on another. The procedure asks for "the type" without knowing which
carrier answers. A tracker stating native types is not a project carrying its type in them: a host
may state types for every repository, whoever owns it, so what it states is offered as vocabulary
and the carrier stays the project's to state.

**Where the carrier is `native`, the type a filing states goes on with the create, and it is the
tracker's own word.** On a tracker that also creates items without one, a type it does not state is
refused by name with nothing filed; one that did not land is a failed filing naming the item that
now exists, never a create made again; a native type stated under any other carrier is refused, the
type having one carrier; and a filing that states none is filed without one. **A tracker that
will not create an item untyped refuses a filing that states none**, since picking one would be
choosing what the work is.

```yaml
  type_branch_prefix:
    bug: bugfix
    feature: feature
```

The branch prefix is a **function of type**, and its range differs between projects: how many values
it has, and whether one type resolves to one of two prefixes by a stated test. A map, never a
boolean.

**A function is total over `values`, and the reader refuses a gap naming the type.** A type with
no prefix is an item nobody can cut a branch for, and the gap surfaces once the branch is already
named — the thing nobody goes back and corrects.

### 4.2 Status — an ordered set of `(name, role, writer)`

```yaml
statuses:                                    # required
  - { name: "…", role: initial,     writer: procedure }
  - { name: "…", role: in_flight,   writer: procedure }
  - { name: "…", role: code_landed, writer: automation }
  - { name: "…", role: deployed,    writer: deploy }
  - { name: "…", role: accepted,    writer: orderer }
  - { name: "…", role: terminal,    writer: deploy }
  - { name: "…", role: dropped,     writer: procedure }
```

The two vocabularies, stated once:

```yaml
    role:   initial | ready | in_flight | code_landed | deployed | accepted | terminal | dropped
    writer: procedure | automation | deploy | orderer | sweep | never
```

**A project maps a subset; an absent role is legitimate.** Vocabularies differ in length and
meaning, not only in wording.

**A role is mapped by at most one status.** The procedure asks the port to advance to a role, so
two status words answering one role leave the move undefined, and there is no first-match rule to
fall back on. The port refuses it naming `statuses` rather than acting on the first.

**The port resolves the role to its status word and hands that word to the implementation.**
The port is the only place the *mapping* is read: a role naming the word would be the thing § 3
forbids, and an implementation re-deriving role-to-word would be a second reader of `statuses`
allowed to disagree with the first.
**Whether the tracker can hold the word is the implementation's to answer, and it refuses
naming `statuses`.** That is the one question the port cannot answer, there being no key on this
surface for how many states a tracker has (§ 3: a capability is the adapter's fact). A project may
not invent a state its tracker has no room for, and that refusal is a defect in the text rather
than a capability that is absent.

**The writer is what makes this correct, not merely configurable.** The procedure asks
the port to advance to a *role*, **as a writer**, and is **refused** where the configured writer is
not the one asking, save an `orderer` move on the person's recorded go (below). Of the set,
`procedure` is what every role but one asks as, `deploy` is [§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes)'s role and the only
other one anything here asks as, `automation` fires off a merge, `orderer` is the person who
ordered the work, and `sweep` is a mechanical path-based test needing no judgement.

The ask carries the writer rather than the port deriving it from the caller, for the reason
[§ 32](35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards)'s reverse move is asked for and never
discovered: a port that worked out who was asking would be answering a question about the session
rather than about the procedure. **The default is `procedure`**, so a role that names no writer
is held as every role was before a deploying one existed.

**Those are the whole of what an ask may be made as, refused before the configured writer is
read.** The rest of the set names parties this procedure is not — a merge's automation, the
person who ordered the work, a mechanical path test — so an ask naming one is a **claim to be
somebody** rather than a request, which is the fabrication
[§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask) rules out. Without that
refusal any caller could write any status by naming that status's own writer, and `never` would be
the only word still refusing anything.

`never` is the strictest real case: the tracker credential is a person's own account, so the
procedure writes nothing and reports.

#### A status several writers reach, a class of item each

A status two parties reach in different cases states `writers` in place of `writer`:

```yaml
statuses:
  - { name: "…", role: terminal, writers: [{ writer: procedure, paths: ["ci/*"] }, { writer: deploy, rest: true }, { writer: orderer, empty: true }] }
```

**An entry states its writer and exactly one class**: `paths`, in
[§ 30](33-s30-the-changes-that-do-not-go-through-the.md#what-a-class-is-and-the-conjunction-that-makes-it-one)'s glob grammar with the forms that
section refuses, `rest: true`, or `empty: true`, the writer of an item answered with no change
([below](#an-item-answered-with-no-change)). Each writer is stated once and `never` is none of
them, being no party holding a class.

**The class is the item's, read off the paths its change touched, and it decides the writer
before the ask is compared with one.** Every changed path is inside the class and never merely one
of them, which is § 30's rule; a change split between two classes is therefore inside neither. The
ask is then held to that one writer exactly as it is to a status's only one, so another writer of
the same status is refused and the refusal names whose move it is.

**An item in no class or in two is refused, and the refusal names no writer**: the move is
reported for a person. A glob stated by two writers is refused where the configuration is read, and
two that merely overlap are not: the reader compares globs as written, so an overlap is
met against the item that is in both.

**`rest` covers a change no other class covers whole, and at most one entry states it.** A
change split between a class and anything else falls to it. **It covers no change nobody
described**: an ask handed no path is refused, since a remainder answering it would claim every
item whose paths a role failed to read.

The paths are handed over with the ask, as the writer is: the port reads no change. What supplies
them is the change that closed the item, or each of them where it has several; a role that could
not read one hands over none and the refusal is the answer. **Paths from the changes it did read
are not the item's**, since they answer about a smaller change. Paths a role hands over that the
change did not touch are trusted, as the asked-as writer is.

A status stating `writer` is asked for no path, and one handed over is not read. What a grouping's
close needs of a classed status is [§ 4.8](#48-grouping--what-a-set-of-items-is-planned-into)'s.

#### A commitment written apart from the move

The two values an item is committed with — [§ 4.3](#43-estimate)'s estimate and
[§ 4.5](#45-due-date)'s date — each take a `writer` of their own, from the set above:

```yaml
statuses:
  - { name: "…", role: ready, writer: orderer }
work_item:
  estimate: { carrier: field, field: "…", writer: procedure }
  due_date: { carrier: native, writer: procedure }
```

**A value stating no `writer` has the writer of the status whose role is `ready`**, so a project
that states none behaves as it always did: where a person admits the item, the gating role writes
neither value. A `ready` status stating `writers` has no one writer before any work exists, so a
value under it with no `writer` of its own is written by nobody.

**The gating role writes a value whose writer is `procedure`, and makes the move only where the
status's writer is `procedure` too.** Where the move is somebody else's, it writes the values, then
reports the move for that writer and names who it is. **Where the move is the procedure's and a
carried value is somebody else's, the move waits for that value** and the report names it: an item
admitted without its commitment reads as gated to every role after it. Where a person makes the
move, the item carries its commitment and stays outside the committed set until the person moves
it. A project stating the key has accepted that cost; one that states nothing still gets the
all-or-nothing rule.

**A value written `procedure` under a `ready` status written `never` is refused when the
configuration is read**, naming the value's key. `never` states that the tracker credential acts as
a person, so any write would read as that person speaking, and a field writer cannot override that.
So is a `writer` on a value whose carrier is `none`, which names a writer for nothing, and one on a
project that maps no `ready` status, where no gate commits anything.

What the gating role reads is one answer, not three keys: `config.py --commitment` reports each
carried value with its writer and where that writer came from, and the move with its own writer.

### An item answered with no change

Some items are answered by something other than a diff — a reading, a confirmed no-fix, an
investigation — and their branch ends with no change. **The ask says so in its own words**:
`--empty-change` beside `--advance-to`, never an empty path list, which stays the unread case of
[§ 4.2](#a-status-several-writers-reach-a-class-of-item-each) and is refused as it is there. An ask
stating both an empty change and a path is refused, as two descriptions of one change.

**`empty: true` is the class that answers it, and at most one entry states it.** The writer whose
entry states it moves the item, held to the ask as any classed writer is. `rest` never answers an
empty change, and a writer that acts on a change — `automation`, `deploy`, `sweep` — never holds
`empty`, which is refused where the configuration is read.

**Where no writer is named for it, the ask is refused naming the status**, and the move is reported
for a person until the project states who makes it. That is a status stating `writers` with no
`empty` entry, and a status stating one `writer` that acts on a change. A status stating one
`writer` that is `procedure`, `orderer` or `never` answers the ask as it answers any.

The empty change is the role's statement, trusted as its paths are. The finishing role makes it,
and holds the answer up to a reader that did not write it before the ask. Where the move to
`terminal` goes through on such an ask, the port closes the item through `close_item`
([§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)) as well, because no merge will. A tracker with
no closed state apart from its status implements none, the move being the close there.

### A status workflow that differs by item type

A tracker may run a different workflow for each item type: one type's states are a subset of
another's, and nobody moves it where automation or a deploy moves the rest. A project states that
under the type facet, one list per type that differs:

```yaml
work_item:
  type:
    statuses_by_type:            # optional; keyed by `values`
      Task:
        - { name: "…", role: initial,   writer: never }
        - { name: "…", role: terminal,  writer: orderer }
```

**The item's own type picks the list, and a type the key does not name keeps `statuses`.** Each
list is held to every rule [§ 4.2](#42-status--an-ordered-set-of-name-role-writer) states for
`statuses`, and a role its list maps no status for is that section's legitimate absence for an
item of that type. The type is read where [§ 4.1](#41-type) carries it. ⛔ **Where the key is
stated and an item's type is unread, a move is refused and an item is unplaced**, never held to
`statuses`, which may be the wrong workflow for it. A key outside `values`, and the key beside
`carrier: none`, are refused at load. So is a status the tracker's workflow for its type cannot
hold, where the implementation publishes its workflows per type (`read_vocabulary`'s
`statuses_by_type`); where it does not, the implementation refuses the word at the move, as § 4.2
states for every word. Neither reads a flattened list.

**A status written `orderer` is the person's, and the procedure makes that move only on the
person's recorded go**, handed with the ask (`port.py --advance-to <role> --argument <item>
--approval <record>`); without one it is refused for the person to make. ⛔ The go names where
the person's answer is written down with who gave it: the merge ask's record on the change
([§ 7](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads)) for the move after a merge,
and for the claim's move a comment on the item, written through the port's `comment`, quoting the
answer. The port reads that one was handed, as it trusts the writer an ask is made as, and never
reads the record: a role handing one no person answered has fabricated an attestation, which no
guard catches. Three roles read it:

- **The claim** puts an `in_flight` status written `orderer` to the person instead of reporting a
  refusal.
- **The finishing role** reads `port.py --after-merge <item>`, with the paths every change of the
  item touched for a status several writers reach. Where the item's terminal move is the person's,
  it is asked beside the merge ask, naming the status and the item by identifier and title, and is
  made on the answer — on a merge a policy admits too, which then asks rather than merging on its
  record. It is never reported as another writer's. ⛔ Where it answers `procedure`, the role makes
  the move itself with the same paths and reports it, and the item is never reported as owed to a
  deploy.
- **A deploy's batch** leaves out an item whose type's list maps no status at the target's
  `advances` role, or maps one the deploy does not write, naming the type. ⛔ An advance to
  `terminal` refused naming `procedure` is the finishing role's missed move: the deploy makes it as
  the procedure, with the same paths, and says so.

### 4.3 Estimate

```yaml
work_item:
  estimate:
    carrier: field | label | card_value | none # required; absent_reason
    unit: points | hours
    values: [1, 2, 5, 8, 13]
    label_prefix: "E:"           # when carrier is label
    band: top                    # when each rung is the top of a band
    writer: "…"
    absent_reason: "…"           # required when carrier is none
    revisit_when: "…"
```

Four carriers, plus a deliberate absence. `carrier: none` with a stated reason is a first-class
setting; an unset carrier is a misconfiguration. Who writes the estimate is covered in [§ 4.2 → A
commitment written apart from the move](#a-commitment-written-apart-from-the-move).

**One rule here is procedure, not configuration, and holds everywhere:** an estimate is a bound
written before the work, and a logged hour is a measurement written after. **Never move a number
between them in either direction** — an item re-sized to match the day is a time log leaking onto
the board, and an estimate copied into a log is a plan reported as work.

### 4.4 Template

```yaml
work_item:
  template:
    carrier: file | none                     # required; absent_reason
    dir: ".claude/templates"
    by_type: { bug: "…", feature: "…" }
    sections:                    # semantic name -> the heading every template here gives it
      outcome: "…"
      acceptance: "…"
      reproduction: "…"
      addendum: "…"              # required_when: tracker.duplicate = append
    declared: []                 # the sections this project requires beyond those three; default: []
    absent_reason: "…"           # required when carrier is none
    revisit_when: "…"
```

The procedure names the **semantic** sections it depends on — `outcome`, `acceptance`,
`reproduction` — and each template declares which of its own headings fills each. That keeps the
heading text, and its language, out of the procedure while letting the procedure still check a
section is present and tick its items later.

**`addendum` is the heading of the dated section a confirmed duplicate gains** where
[§ 3](06-s3-tracker-port.md#a-duplicate-is-folded-into-the-item-never-a-second-item-filed)'s `duplicate` is `append`. It
carries `{date}` exactly once, where the filing's date is written, and the reader refuses one that
does not. No template file carries it, since a body gains it only after it is filed. So it holds
under either carrier, as `declared` below does, and its absence is a refusal only where `append`
is stated.

**How the acceptance section's content is phrased is no part of this key**:
[§ What an acceptance condition is written as](03-the-loop.md#what-an-acceptance-condition-is-written-as) states
the form, and it holds where no template is carried too.

**`sections` is declared once for the project rather than once per template**, so every file
`by_type` names gives one semantic section the same heading. What differs between two templates is
**which** of those sections each one carries — a reproduction on the defect template and none on the
feature template, for example. **That is what identifies the template a body uses**, and the filing
role's cross-check against the type has nothing else to read: the heading text is shared by
construction.

**Every `by_type` key is one of `type.values`, and the reader refuses one that is not.** A
template keyed to a type the project cannot assign is a template nothing selects.

**A project may require sections of its own beyond those three, and `declared` is where it says
so.** Without it, a section a project's filing writes, such as an implementation plan drawn from a
scan of the code, is one no key asks for and nothing checks. Each entry draws on this vocabulary,
stated under the key it belongs to for the reason [§ 20](23-s20-the-sections-a-pull-request-body-must.md#20-the-sections-a-pull-request-body-must-carry) gives for its own: a member of a list
sits at no path a marker can reach.

```yaml
work_item:
  template:
    declared:
      name:     "<the semantic name the project gives the section>"
      heading:  "<the heading a body states it under, in the item's language (§ 8)>"
      fills:    "<what the filing role writes under it>"
      source:   request | code
      required: true | false
```

- **Every key the fence states is written on every entry, and a key it does not state is
  refused with its own name**, by § 20's rule for a body section.
- **`name`** is what a role calls the section, and **it is none of the three the procedure
  names**: a project redeclaring `outcome` would be stating a second heading for a section `sections`
  already maps.
- **`heading`** is the text a body carries, matched as § 20 matches one — the text alone, at any
  level, cased however the body cases it. **Two entries under one heading, or an entry under a
  heading `sections` already maps, are refused.**
- **`fills`** says what goes under the heading, so the filing role writes it from a statement
  rather than from the heading's wording.
- **`source`** says where the content comes from. `request` is the person's own account of the
  work. **`code` means the filing role read the code to write it, and the section then names
  every file it read**, written as a repository-relative path in backticks. A plan sourced from the
  code that names no file cannot be checked against the code it claims to describe.
- **`required`** decides whether a body that lacks the section is refused. A section that is not
  required may be left out, **but where a body carries it, it is held to the same rules as a
  required one**: a heading with nothing under it reads as answered.

**`declared` holds under either carrier.** With `carrier: file` the template files carry the
headings. With `carrier: none` the filing role writes each declared heading itself, as it writes the
procedure's own sections under headings it chooses. **`[]` is the stated absence**, and a project
that declares nothing files exactly as it did before the key existed.

**One consumer holds a body to its template's semantic sections and to the declared ones**, and
the filing role runs it on the body before writing the item:

```bash
python3 plugins/mjolnir/scripts/item_sections.py check --body-file <the body> [--code-root <root>] \
  [--type <the item's type>]
```

**Under `carrier: file` it reads which semantic sections each template carries off the file
`by_type` names**, through the headings `sections` maps, and never off the body's headings alone.
Which template the body owes is decided in this order:

1. **Given the item's type, and `by_type` keying it**, that template, so a defect body leaving its
   reproduction out is refused. A semantic section the body carries and that template does not is
   refused as the type and the template disagreeing.
2. **Otherwise, the templates the body may be using**: those carrying every semantic section the
   body carries. The body owes each section all of them carry. What a body carries cannot tell
   apart two templates where one carries more, so a section only some of them carry is owed only
   where the type is given.
3. **Where `by_type` names no file**, the outcome and the acceptance condition, which are the
   procedure's rather than a template's.

It refuses:

- a body carrying no semantic section at all, which is a note rather than work;
- semantic sections carried together that no one template carries;
- an owed section the body does not carry;
- a semantic section the body carries with nothing under it.

Under `carrier: none` no heading is mapped, and no semantic section is held.

For the declared sections, it refuses a required section that is missing or empty, a carried
section that is empty, and a code-sourced section that names no file. Given `--code-root`, it also
refuses a named file that does not exist there. A template file it cannot read is exit 2 and never
a pass. What it cannot see is whether the files named are the files actually read: a reference to
a real file passes, whether or not anybody opened it.

**`carrier: none` with a stated reason is a first-class setting here, on § 4.3's terms.** A project
whose items already state the sections above has no template file to name, and `revisit_when`
carries the trigger that would give it one.

### 4.5 Due date

```yaml
work_item:
  due_date:
    carrier: native | field | none           # required; absent_reason
    field: "…"                   # when carrier is field
    writer: "…"
    absent_reason: "…"           # required when carrier is none
    revisit_when: "…"
```

The date an item is committed for. Which role writes it is § The loop's statement; that role and
no other, because filing writes the item before anyone has committed to it and starting is
downstream of the commitment, so a date set in either place is a promise made where nobody was
asked for one. Whether that role writes it where a person makes the move is covered in
[§ 4.2 → A commitment written apart from the move](#a-commitment-written-apart-from-the-move).

`native` is the tracker's own due date and `field` is a named field where the tracker has none.
**The carrier says where a date is written, never what the date is.** What computes one is not on
this surface: a table from an item's priority to a date is one project's rule. [`§ 4.6`](#46-priority) carries
the tier and not the table. So a project adopting the gate states the carrier here and supplies the
date itself, through the ask the role owes it.

**A date the item already states wins over anything computed for it.** An external commitment is
recorded when the item is written so the gate can honour it; arithmetic that overwrote it would
replace a promise somebody has already been given.

`carrier: none` is the ordinary setting here — most projects commit to no per-item date — and it
carries its reason like every other absence on this surface.

**The separation § 4.3 states binds this facet too**: the date written here is a commitment made
before the work, the day the work actually landed is a measurement taken after, and neither number
ever moves onto the other.

### 4.6 Priority

```yaml
work_item:
  priority:
    carrier: native | field | label | none    # required; absent_reason
    field: "…"                   # when carrier is field
    label_prefix: "P:"           # when carrier is label
    values: [Expedite, High, Medium, Low]     # ordered, most important first
    writer: orderer              # one of § 4.2's writers
    absent_reason: "…"           # required when carrier is none
    revisit_when: "…"
```

How important an item is **against the other items**, which is the half that makes it a facet rather
than a field: `native` is the tracker's own priority, `field` a named field where the tracker has
none, and `label` a prefixed axis in a flat label list. **No operation is added to
[§ 3](06-s3-tracker-port.md#3-tracker-port) for it** — a label is read through `read_item` and written through
`set_labels`, every other carrier through `read_item` and `set_field`.

**`values` is the whole of what makes two items comparable, and it is ordered, most important
first.** [`§ 5`](08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)'s `queue_position` asks whether work
ranking above this item is ahead of it, a question about two items rather than about one: a carrier
stating what an item holds and not how two of them compare answers it for neither, and a free-text
field is exactly that. The order is the list's own, never the values' spelling and never a label's
colour — nothing that reads a tracker sees a colour.

**The writer is stated per project out of
[§ 4.2](#42-status--an-ordered-set-of-name-role-writer)'s vocabulary, and no role derives a
priority.** `procedure` here means a role writes the value it was handed — on its invocation, or
already on the item — and never one it worked out. Whoever ordered the work may set it instead,
which is `orderer`. A procedure that inferred a tier would be ranking somebody's work, which is
[§ 12](15-s12-ordering.md#12-ordering)'s rule about an ordering, one facet over.

**A value already on the item is never rewritten, whatever the writer is.** `procedure` licenses
the first write and not a correction: re-ranking work somebody has already ranked is the orderer's
call and belongs to no role in the loop. That is [`§ 4.5`](#45-due-date)'s rule about a date the
item already states.

**An item carrying no value is unranked, and is never read as the lowest one** — § 2's
absence-of-signal rule: an axis may label its top tier alone and leave the rest bare, and a missing
label does not mean the item is unimportant. So `queue_position` reports an unranked item as
**unanswered** rather than passed ([`§ 11`](14-s11-session-context.md#a-report-names-what-it-could-not-establish)). A filing role's default is not a value on the item:
a role that defaults its argument to a middle tier and writes nothing for it leaves the item
unranked, and `values` states only what the axis holds.

**What this facet does not carry is the arithmetic from a tier to a date**, and § 4.5 is unchanged
by it existing: such a table is a project's own. A tier here and a date there stay two statements,
and the gating role supplies the date through the ask § 4.5 owes it.

`carrier: none` is a first-class setting, on § 4.3's terms. A backlog ordered by its blockers alone
carries no tier, and so does one whose filing role takes a tier as an argument and has nowhere on
the tracker to put it; `revisit_when` carries the trigger that would give either one a carrier.

### 4.7 Code root

```yaml
work_item:
  code_root:
    carrier: field | label | title_prefix | none  # absent_reason
    field: "…"                   # when carrier is field
    label_prefix: "R:"           # when carrier is label
    roots:                       # every named root of § 1 -> what the carrier holds for it
      app: "app"
      site: "site"
    absent_reason: "…"           # required when carrier is none
    revisit_when: "…"
```

Which of [§ 1](04-s1-roots.md#a-projects-code-is-not-always-one-repository)'s code roots the work belongs to.
**It is a property of the work and not of the project**, which is why it is a facet of the item
rather than a second key beside the roots: the same kind of work lands in either repository
depending on whose code it is. Which of the two a change belongs in is decided by whose code it is,
never by which track asked for it: one track may need a thing whose code is in the repository that
track does not own.

**Nothing else can answer it.** Not the branch — [§ 10](13-s10-branch-model.md#the-branch-name-a-claim-is-taken-on)
composes it from the prefix, the number and the title and carries no repository, and it is cut
after this answer is needed. Not the item's type ([§ 4.1](#41-type)) and not whoever is assigned, by the
rule above. Not the project's own first root, which is [§ 2](05-s2-code-host.md#2-code-host)'s absence-of-signal rule.

**Three carriers, and `native` is not among them.** No tracker this surface carries has a repository
of its own on an item: `field` is a named field, a custom one or a native one repurposed, such as a
component, `label` a prefixed axis in a flat label list, and `title_prefix` the leading text of the
title, which is what a tracker with neither fields nor labels still has.

**No operation is added to [§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does) for it**,
on [§ 4.6](#46-priority)'s terms: a label and a field each ride the operations that facet names. A
title prefix is read through `read_item` and written by the title `create_item` is handed; that no
operation rewrites a title is not a gap, since the no-rewriting rule below makes the write a
once-only act.

**`roots` is total over the collection's keys, and the reader refuses a gap naming the root.**
That is § 4.1's rule for the branch prefix: a root with no value is a repository no item can ever
name, discovered by a role that has already admitted the item. **No two roots may share a value**,
for § 1's reason one level down — two roots answering to one label is the item resolving to both.

**How a value is matched is stated per carrier, and distinctness means whatever the match
means.** A label is the mapped value behind the axis's prefix and a field's is the value itself,
both compared whole. **A title prefix opens the title as a whole word** — never as a bare
*begins with*, which is how a root mapped to `app` took every item whose title opened *appendix*.
So under that carrier the reader also refuses a mapping one of whose values opens another as a
whole word, naming both: every title of the longer root would answer for the shorter one too,
leaving one of the two a repository no item can reach. `-` and `_` continue a word, so `app` and
`app-site` are two values and neither strands the other.

**A carrier an item holds one of is handed one value, and several is a stop.** A field's value
and a title are one string each; a label carrier is the other kind, where every label on the item
is handed over and the prefix picks the axis out. A title handed to a shell unquoted arrives
word-split, and one *word* of it matching resolved the item to a root the title never named.

**The facet is required where § 1 carries several roots and refused where it carries one**, both
with the roots named. Required there because every role past the gate needs the answer; refused
here because a project with one repository is never asked for the fact. It is a rule of the reader
rather than a `# required_when` marker, for the reason `branch_model.tree_dir` is: the condition is
the number of roots rather than a key's value. A root resolved by name answers for itself and not
for an item, and on a project with one root the resolution is that root, whatever an item carries.

`carrier: none` on a project with several roots is a legitimate setting, reported as every
absent-capable facet is: the root arrives on the invocation of each role that needs one and that
role names where it came from, by § 1's rule that a role states what it resolved. A tracker whose
`policy` bars the class this value falls into is the same case — a repository identifier may be a
hosting detail that [§ 3](06-s3-tracker-port.md#a-write-forbidden-by-policy-rather-than-by-capability) keeps off an
item — and the carrier is then `none` for a reason the facet records.

**The gate's own check is [§ 5](08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)'s
`code_root_stated`, and a project whose carrier is not `none` configures it.** Where the carrier
*is* `none` the check is refused instead, there being nothing on an item for it to read; § 5
states both directions.

**What this facet does not carry is a writer**: the fact is stated when the work is described. **No
role derives the value and a value already on the item is never rewritten** — [§ 4.6](#46-priority)'s pair of
rules, holding here with no writer for them to range over. `revisit_when` is where a project records
the trigger: two roles writing this value differently is what would make the writer a key.

Under the title carrier, the branch name's slug is derived from the item's title under a stated
bound ([§ 10](13-s10-branch-model.md#the-branch-name-a-claim-is-taken-on)), and the root's own word is part of that
title — so every branch name opens with it and spends part of the bound on it.

### 4.8 Grouping — what a set of items is planned into

```yaml
work_item:
  grouping:
    carrier: native_milestone | field | label | none   # absent_reason
    kind: iteration | version | milestone    # required when a grouping is carried
    field: "…"                   # when carrier is field
    label_prefix: "G:"           # when carrier is label
    current: discoverable | stated           # required when a grouping is carried
    has_own_acceptance: false    # required when a grouping is carried
    closes_items: false          # required when a grouping is carried
    closed_by: orderer           # required when a grouping is carried; one of § 4.2's writers
    ref_prefix: "release/"       # when a ref is named after the grouping's own value
    ref_absent: refuse | default # with ref_prefix; what a value with no branch is cut from
    default_from: classification | estimate | priority | type | order   # under `current: stated` only; a § 4 facet that lists its values, or `order`
    default_map: {}              # that facet's value -> this grouping's value; with default_from
    default_by: value | position # with default_map; what each of its values names; value when absent
    absent_reason: "…"           # required when carrier is none
    revisit_when: "…"
```

The thing a set of items is planned *into* — an iteration, a release scope, a milestone.
**Every other facet in this section describes one item and this one does not**, which is why it
is the item's facet and still carries keys about the grouping: the facets above are each read off
an item, while this is read off the item *and* off the thing the item names.

**`native_milestone` is the carrier no other facet has**: a tracker whose items carry a milestone
of their own holds the fact there. **No operation is added to
[§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does) for it**, on [§ 4.6](#46-priority)'s
terms: a milestone and a field each ride `read_item` and `set_field`, and a label rides `read_item`
and `set_labels`.

**Where a tracker plans on a board over the items that carry the milestone, the set is the
milestone's and the board supplies the status.** A set read that way leaves things out by nature, so
`grouping_items` says which:

| what it is | where it is reported |
|---|---|
| an item in the milestone with no card on the board | in the set, named under `off_board`; with no status to place it by, it holds [§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target)'s precondition as an item nobody could place |
| an item in the milestone whose card carries no status | in the set, with the reason it could not be placed |
| a draft, which carries no milestone | `outside`, every draft the board holds |
| a card from a repository other than the one the milestone is in | `outside` |
| a change in the milestone, which is not a work item | `outside`, as a count |
| a card whose content the credential may not see | `outside`, as a count |

What is `outside` holds nothing: it is the board's whole rather than a candidate list, since a card
that cannot carry the milestone cannot say whether it was meant to.

**A grouping's name is the project's own, and a name spelled like one of the keys above is
refused by construction rather than by a rule.** The set a named grouping may carry is derived
from this section's own single-form fence, so a grouping named after a key deletes that key from
the set and then refuses every configuration carrying it — with nothing reporting the
contradiction, because both halves are reading the same fence correctly. Measured on `field`:
naming an illustration grouping `field` drops `field` from the derived set, and a `carrier: field`
grouping is then refused for naming a key no grouping carries. So the collection fence below names
its groupings in the placeholder form, as its `field:` values are placeholders.

**`current` is the key a procedure may not do without, and neither value is derivable from the
other.** A grouping the tracker itself marks as the open or dated one is `discoverable`, and a
procedure reads it; one the tracker holds several of at once is `stated`, and the grouping arrives
on the invocation of the role that needs it, or from the default the project maps below. A
procedure that guessed the current grouping under `stated` would put a new item into whichever one
it picked, and a grouping is the one field whose wrong value is invisible on the item itself.

**A stated grouping may have a default the project maps from another facet, and that map is the
project's answer rather than a guess.** `default_from` names the facet, or is `order`, which the
last of these paragraphs states and which takes no map. `default_map` carries
one entry per value of it, so a project whose release scope follows the tier writes that rule once
instead of having it asked for on every item. The value is decided in one order, and a role reads
it through `config.py --grouping-default` rather than applying the map itself:

| what is in hand | the grouping written | what the report says |
|---|---|---|
| a value given on the request | that value, whatever the map says | that it was given |
| no value given, and the source facet's value is a key of the map | the map's value | the rule: which facet, which value, which entry |
| no value given, and the source value is missing or not a key of the map | nothing until a person answers | that it was asked for, and why the map did not answer |
| no value given, and `default_from` is `order` | the first open grouping in the stated order, or nothing until a person answers | which one it is and why, or why it was asked for |

The bullets below are the map's:

- **Only under `current: stated`.** A `discoverable` grouping is named by the tracker, and a map
  beside it would be a second answer free to disagree with the first, so the reader refuses it.
- **The source is a facet of § 4 that lists its `values`, and every key of the map is one of
  them.** The set is read off this section's fences, and a key outside it is an entry no item can
  ever reach. The source facet has to be carried, since a facet with no carrier has no value to map
  from.
- **The source value is the one handed or already on the item, never derived.** § 4.6's rule
  stands: a map from the tier does not license working out the tier, and an item with no tier gets
  the grouping asked for.
- A map of names can go stale, and that is the cost the project accepts by stating one. An entry
  naming a grouping that has since closed fills the field with that grouping's name. The report
  names the rule every time it is used, so the reader of the item sees where the value came from.
- **Neither key without the other**: a source with no map, or a map with no source, is refused
  with both keys named. A project that states neither is asked for the grouping exactly as before.

**A map's value can be a position among the open groupings instead of a grouping's name, and
`default_by: position` says so.** Under `value`, the reading where the key is absent, each entry
names one grouping. Under `position` each entry is one of `first`, `second` … `tenth`, or `last`,
counted when the item is filed over the groupings [§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s
`open_groupings` returns — so the same map keeps naming the nearest unreleased grouping after every
release with no edit. A role reads it through `port.py --default-of`, which decides in the table's
order above and counts the position only where the map answers:

- **The order is the tracker's own**, as `open_groupings` returns it, and never a sort of the
  names.
- **No open grouping is a stop**: nothing is written, and the report says a grouping has to be
  created first.
- **A position past the end takes the last open grouping**, so `second` with one open grouping
  takes that one. The report names the position asked for and the position taken.
- **An open grouping with no place in the tracker's order, or a listing cut by a page bound, leaves
  the position unanswerable**, and the grouping is asked for with every open grouping listed.
- **The capability absent is § 3's fallback**: the grouping is asked for, and the report says the
  open groupings went unread.
- `config.py --grouping-default` answers `position` with the position and no value, the reader
  holding no tracker to count in.

**`default_from: order` takes the first open grouping, and reads no facet and no map.** A project
that works its groupings one after another states it once, and a new item goes into the one being
worked on. A role reads it through `port.py --default-of`:

- **It stands alone.** The reader refuses `default_map` or `default_by` beside it, any `current` but
  `stated`, and a project whose `ordering.record` is not kept in this grouping or states no order
  between its values (§ 40).
- **The order is the tracker's own where it places every open grouping**, and the record's
  `sequence` otherwise, matched by value or name with case set aside.
- **The grouping is asked for, with the reason**, where an open one is missing from the order, where
  the open groupings or the first one's items went unread or were cut by a page bound, and where
  every item of the first one is closed, since a new item would hold a finished grouping open. ⛔ The
  next one in the order is never taken instead.
- **One with no items yet is taken**: it is new and not finished.
- **None open is a stop**, as under a position.

**`closed_by` is [§ 4.2](#42-status--an-ordered-set-of-name-role-writer)'s writer argument one
level up: a role that closes a grouping is refused where this is not the writer that role asks
as.** That vocabulary is read where § 4.2 states it, so a writer added there is accepted here with
no second edit. The writer may be a person, who closes the grouping by hand in the pass that cuts a
release. The act that reads it is [§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target)'s, which marks a grouping released and asks as `deploy` —
so a project whose answer here is anything else gets the close **reported** for that writer to make.
The decidable half is held where the configuration is read: the writer is checked against § 4.2's
vocabulary, and `closes_items` below is refused against the terminal status's own writer.

**`closes_items` is a second question, and where it is true the item's own terminal writer has to
be the same actor.** [§ 4.2](#42-status--an-ordered-set-of-name-role-writer) states who writes the
terminal status, and a grouping whose close also closes what is still open in it writes that status
for every item left — whatever class each is in. So the closer has to be that status's **only**
writer: a configuration naming another actor there, or several with a class each, is refused with
both keys named. It is refused only where `statuses` maps a terminal role at all: a project mapping
a subset is § 4.2's legitimate case, and there is then no status for the close to write.

**`has_own_acceptance` says where the bar lives, the one key here that changes what an item
means.** Where a grouping carries criteria of its own it is a work item with children, so an item
in it does not carry what the whole grouping is judged by; where it is false the bar is each item's
own. A project that says nothing about it has not said false, which is [§ 2](05-s2-code-host.md#2-code-host)'s absence of signal.

**`ref_prefix` makes a ref named after a grouping readable without naming the grouping**, in the
shape [§ 4.6](#46-priority)'s `label_prefix` has; its check is [§ 5](08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)'s
`grouping_ref_exists`. A ref held as a grouping's own value is not a carrier: it is kept in a file
in a tree, which [`§ 3`](06-s3-tracker-port.md#the-trackerless-adapter-and-a-kind-with-no-implementation) declines to grow an adapter for. **`ref_absent`** is what a value whose
composed branch the remote does not hold is cut from: `refuse`, the default, or the remote's
`default`, by [§ 10](13-s10-branch-model.md#the-claim-on-a-work-item); it is refused without `ref_prefix`, and `default` beside a
`grouping_ref_exists` entry for the grouping.

```yaml
work_item:
  grouping:                      # one block, as above, or a block of named groupings
    "<the time box>":
      kind: iteration
      carrier: field
      field: "<the field the time box is held in>"
      current: discoverable
      has_own_acceptance: true
      closes_items: true
      closed_by: orderer
    "<the release scope>":
      kind: version
      carrier: field
      field: "<the field the release scope is held in>"
      current: stated
      has_own_acceptance: false
      closes_items: false
      closed_by: procedure
      ref_prefix: "release/"
```

**A project plans in more than one grouping at once, so the collection is the form and not an
extension of it.** One tracker may carry an iteration *and* a release scope as two fields with two
gate checks, each with its own lifecycle and its own closer; another may carry one grouping that is
both the time box and the release scope. So `kind` is a value and not a key name — two facets named
`iteration` and `version` would hold neither a project with two versions nor a project whose single
grouping is both — and the lockstep case, where a version tracks an iteration one for one, is two
entries whose values happen to agree rather than a rule.

**The single form stays valid and keeps its meaning**, by
[§ 1](04-s1-roots.md#a-projects-code-is-not-always-one-repository)'s rule for the roots collection: a project
with one grouping writes the block above and the reader resolves it to one entry under the key
`grouping`, which is what a report names it by. A `carrier` at the top is what tells the two forms
apart, so a named grouping may not be called `carrier`. What a role asking about one of several is
handed is [§ 5](08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)'s, stated beside the checks that are
handed it.

**The facet is stated by every project, and which form it is written in is a rule of the reader
rather than a `# required` marker.** The key whose absence is refused differs between the two
forms, so a marker on either one would refuse the other — [`§ 4.7`](#47-code-root)'s reason for the
same choice. The refusal names `carrier` and says a block of named groupings answers it too. So a
configuration written before this facet existed stops loading, which is
[§ 1](04-s1-roots.md#the-surface-is-resolved-beside-the-configuration)'s rule for a change that makes a key
required and owes the configurations it invalidates.

**`carrier: none` with a stated reason is [§ 4.3](#43-estimate)'s first-class setting.** A flat
backlog ordered by its blockers is as legitimate as one planned in iterations, and `revisit_when`
carries the trigger that would give it one. **An unset carrier is a misconfiguration**: a project
with no grouping and a project that has not thought about one read identically otherwise. In the
collection form that holds per entry — a named grouping carried by nothing states its own reason,
and is reported as that absence.

Which of these keys has no reader yet: **`has_own_acceptance` is required and held to its
vocabulary and is read by nothing else yet** — every other key in the fence is read where the
configuration is read. **`current` is read in two places.**
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target) reads it to say
*what is unanswered* when a publishing ask arrives with no value for the grouping, and **the
`discoverable` arm's own read is [§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s
`read_current_grouping`**, whose one caller is the filing role putting a new item into the open
grouping. A publishing ask never reads the mark itself, so there the value arrives on the invocation
under either value and that section states the limit. `has_own_acceptance` is the answer to a
question a role has to ask before it publishes a grouping, not derivable from the rest of the block;
a key still unread when that role is written is § 1's retirement argument with a project's own
answer behind it.

### 4.9 Classification — the closed set of labels an item is filed under

```yaml
work_item:
  classification:
    carrier: label | none        # absent_reason
    name: "component"            # when carrier is label; what the axis is called in a report
    values: [backend, frontend]  # when carrier is label; the closed set, written as a list
    at_least: 1                  # when carrier is label; 1 where unstated
    at_most: 2                   # when carrier is label; no upper bound where unstated
    absent_reason: "…"           # required when carrier is none
    revisit_when: "…"
```

The labels a filing role classifies an item with, where those are a closed list the project keeps
rather than whatever the repository's label set holds. A repository's set also carries the host's
own defaults and labels left over from older practice, so a filing that picks from it can classify
an item with a label nobody meant as a classification, or leave it with none. **`values` is the whole
of what may be picked, and `at_least` and `at_most` bound how many of them one item carries.** No
operation is added to [§ 3](06-s3-tracker-port.md#3-tracker-port) for it: the labels are written through `set_labels` and
read back through `read_item`, as § 4.6's `label` carrier is.

**A label the item carries is accounted for by this set or by the key that owns it, and by nothing
else.** The keys that own a label are every other facet whose carrier is `label` (§ 4.1, § 4.3,
§ 4.6, § 4.7, § 4.8), through its `label_prefix` or, where it states none, its own `values`; § 27's
`people` under `key: label`, through its `label_prefix`; the label a
[§ 5](08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list) `label_absent` entry names, and the label a
[§ 7](10-s7-carrier.md#an-item-a-project-routes-to-a-carrier-of-its-own) route names. A label none of those accounts
for is refused, which is what keeps a host default out of the place a classification goes. A value
in `values` that one of those keys also owns is refused at load: two keys would each read the same
label as their own fact.

The reader answers the question for the labels an item carries, and the filing role asks it twice:
when it picks, and when it reads the item back.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --classification-for <every label the item carries>
```

| what comes back | what it means |
|---|---|
| `holds` | the item carries between `at_least` and `at_most` of `values`, and every other label it carries is accounted for |
| `refused` | each problem named: too few, too many, or a label nothing accounts for, with the label |
| `none` | the project states that it classifies with no closed set (`carrier: none`), with its reason; nothing is held |
| `unstated` | the project states no facet, and the filing role files as it did before the key existed |

**A request the set cannot place is reported, never forced.** The filing role picks from `values`
and from nothing else. Where none of them fits the request, it says so in its reply, naming the set,
and it neither invents a label nor files the item with none. Which label the request should have is
then the person's to answer.

`carrier: none` with a stated reason is [§ 4.3](#43-estimate)'s first-class setting: a project whose
labels carry no classification states that, and `revisit_when` carries the trigger that would give it
a set. A project that writes no facet at all files exactly as before, since the facet is new and a
key that became required would invalidate every configuration written before it.
