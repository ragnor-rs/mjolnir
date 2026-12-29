## 3. Tracker port

```yaml
tracker:
  kind: github-projects | github-issues | jira | trello | none # required; port: adapters
```

The shared procedure names **the port and never a tracker**. Each `kind` carries its own block,
stated below and shown in full in `examples/`. `github-issues` is plain issues with no board, no
status field and no `in_flight` role — the cheapest real configuration, named here because this
repository runs on it, and the first kind whose adapter is built.

Three properties of the port the procedure depends on:

- **Capabilities are queried, not assumed**, and every absence has a fallback stated in the
  table below rather than left to the role that meets it.
- **Closing is declarative on one tracker and imperative on another.** `link_for_close` and
  `advance_on_merge` are separate operations, either of whose capability may be absent: a keyword
  in a pull request body closes the item on merge in one system; another needs an explicit
  transition and no keyword; a third has no link at all and the item moves separately.
- **A write may be forbidden by policy rather than by capability.**

### What each kind's block carries

**A key here is required by the `kind` beside it and not by every project**, which is why the
marker carries the condition — `# required_when: tracker.kind = trello` — rather than the bare
`# required`. The reader enforces **the marked lines** below: a block whose kind requires a key it
does not carry is refused at configuration time, naming the key and the kind, instead of loading
clean and failing at the first operation.

```yaml
tracker:
  kind: github-projects
  project:
    owner: "OWNER"              # required_when: tracker.kind = github-projects
    number: 0                   # required_when: tracker.kind = github-projects
  status_field:
    name: "Status"
    resolve: by_name
```

```yaml
tracker:
  kind: jira
  site: "https://<site>"        # required_when: tracker.kind = jira
  project_key: "KEY"            # required_when: tracker.kind = jira
  transitions:
    resolve: by_name
    fields:                     # what a move to one status carries
      - status: "<a status word>"
        field: "<the field's name>"
        value: "<the value>"
  create_fields:                # the fields the site requires before it will create an item
    - field: "<the field's name>"
      value: []                 # absent: the filing states it
  relations:                    # absent: nothing is linked but a dependency
    related:
      type: "<link type>"
```

```yaml
tracker:
  kind: trello
  board: "<board id>"           # required_when: tracker.kind = trello
  lists:                        # a Trello state is a list
    resolve: by_name
```

The three blocks are written at the same depth on purpose. A key shown inline — `lists: {
resolve: by_name }` — declares the block and not the key inside it, so the inline spelling would
have left the surface declaring `status_field.resolve` and not its two counterparts.

The Jira block carries two required keys, because neither half of that address is derivable from
the other. A project key names a project *within* an installation and says nothing about which
installation answers; the site says which one and nothing about which project. And the project key
is not merely a label there: an item's key resolves across a whole site, so it is also what an
adapter holds a key to before reading or writing — a key from another project answers perfectly,
and every write against it lands in somebody else's backlog.

For `github-issues` and `none` this surface states **no block beyond the kind**, and a
configuration naming either and stopping is complete rather than half-written: the first addresses
the repository the host facet already names, and the second addresses nothing at all
([`The trackerless adapter`](#the-trackerless-adapter-and-a-kind-with-no-implementation) below).
Nothing here refuses a key this surface does not declare, so a project may carry one and some do —
a gap in what holds configurations to this surface, not a licence, recorded in
[`docs/single-source-of-truth.md`](../../../../docs/single-source-of-truth/05-what-it-deliberately-does-not-check.md#what-it-deliberately-does-not-check).

**A field the site requires at creation goes with the create, and `create_fields` states which.**
Each entry names the field the way the site does. Its `value` is sent on every filing unless the
filing states one, and an entry with no `value` is one the filing must state: a create missing it
is refused before it is sent, naming the field. The filing may state fields this list does not.
A project writing no such list sends what a filing already sends. Read by this kind's
implementation alone: no other tracker here refuses a create for a field.

**A field a move needs goes with the move, and `transitions.fields` states which.** Each entry
names a status word from [§ 4.2](07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer), a field the way
the site names it, and the value a move to that status sends in it — a resolution on a move to a
finished status, for example. **The move sends the fields stated for its status and no other**, and
none is chosen for it: a transition whose screen requires a field nobody stated fails naming the
transition. A field the transition does not offer, or a value outside the ones it lists, is refused
before the move. The item is then read back with its status and every stated field, and a field that
did not land is reported rather than the move retried. **The reader refuses an entry missing any of
the three, a status no entry of `statuses` names, and one field stated twice for one status.** A
project writing no such list moves an item as it did before the key existed. Read by this kind's
implementation alone, as `create_fields` is.

**A field holding several values is written whole: the write replaces the list**, as `set_labels`
does, and an empty list clears it. Each member takes the shape of the element type the site states,
and an element type the implementation has no shape for is refused by name.

**A tracker's own sprint field is the one exception, and it is written by the sprint's id.** On
`jira` that field is a list of `json` members, recognised by the custom type the tracker gives it
and never by its name, and a write to it takes one sprint's id. A name handed instead is refused
rather than looked up, two sprints being free to carry one. Every other `json` member stays refused.
Which sprint is § 4.8's question: `read_current_grouping` answers the open one with its id and its
name, the id being what is written and the name what a person and a reply read.

**The test a new kind's block is written against**: a key is required when the adapter cannot
address the right tracker without it. An address this reader accepts and the tracker rejects is
the one failure a configuration can be read for; everything past the address, the adapter learns
by asking.

Not required, in each block above: `status_field`, `transitions` and `lists` map a project's own
states onto the tracker's, and whether a project needs one is
[§ 4.2](07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer)'s question — a state nobody moves needs no
mapping, so an absent one is a decision this reader cannot tell from an oversight and does not try
to. `policy` states content rather than an address, and it is below.

### The operations, and what an absent capability does

The operations are a closed set, stated **once per port**: this table is the tracker's, a
table's port being the `# port:` marker on each `kind` line above, read as
[§ 26](29-s26-the-day-logs-destination-port.md#which-section-a-ports-operation-list-is-read-from) states. An operation always exists; its
**capability** may be absent. **No absence is an error**: it takes the third column's fallback,
the role is told which, and improvises nothing. The shapes of the rows, and the operations no shape
is stated for, are in [`docs/configuration-surface.md`](../../../../docs/configuration-surface/05-the-tracker-port.md#the-tracker-port).

| Operation | What the procedure asks for | When the capability is absent |
|---|---|---|
| `search_items` | the items matching a query — terms, or a field's value with no terms at all — across every state the tracker holds, the closed ones included | the duplicate check cannot run, so the filing role **asks** before writing and never reports a check it did not perform; an unsearchable tracker is not a tracker with no duplicates, by § 2's rule that absence of signal is not an answer |
| `create_item` | a new work item, from the body the filing role wrote, carrying [§ 4.1](07-s4-work-item-facets.md#41-type)'s type where that is native and the filing states one, and [§ 4.8](07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)'s milestone where the tracker places one at creation — ⛔ refused naming none where every grouping the project carries is a milestone, so no create through the port leaves an item in no grouping; ⛔ and refused while the session holds an item or has landed one, but on the person's own request, typed or picked on the question the port composes ([§ Nothing is deferred](03-the-loop.md#what-holds-found-work-to-its-item)); ⛔ and refused where its body leaves something out that nothing shows the person left out ([below](#what-a-blocked-item-needs-read-before-its-blocker-is-related-and-before-it-starts)) | nothing is filed, and the run report carries the body and says what it would have created |
| `read_item` | the item's own facts: its body, its state, its fields | the role proceeds on what its argument and its branch already state, and the report names what could not be read |
| `write_body` | the item's body replaced, by a caller that hands over the body it read beside the one to write: ⛔ written only where the tracker still holds the body as read, and read back after the write ([below](#a-body-is-replaced-only-where-it-is-still-the-one-that-was-read)) | the correction goes on the item as a comment, which later legs read, and is read back where `read_comments` exists; ⛔ never a body written with no comparison |
| `set_state` | a move to a **role**, never to a status word (§ 4.2) — an advance, or the step backwards [§ 32](35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards) rules | the move is reported for whoever does make it; § 4.2's writer refusal is the second, stricter reason the same move is not made |
| `close_item` | the item closed as completed, inside a stated-empty move to `terminal` (§ 4) — ⛔ never by name | the move was the close: no closed state is kept apart from the status |
| `item_number` | the identifier the branch name and the pull request carry | the number is read from the argument the role was given, and a role with neither stops rather than inventing one |
| `link_dependency` | one item recorded as blocked by another — ⛔ refused without a reading of the blocked item's criteria against its blocker ([below](#what-a-blocked-item-needs-read-before-its-blocker-is-related-and-before-it-starts)) | the dependency is written into both items' bodies as prose, which is the one case [`An edge is a relation`](#an-edge-is-a-relation-and-a-body-keeps-the-reasoning-about-it) below admits prose carrying an edge at all |
| `read_blockers` | the items one item is recorded as blocked by, each with its own state — ⛔ never a verdict about whether the item may start, the bar being § 5's and not a tracker's | § 5's `no_open_blockers` has no source, so it reports **no answer** and never *no blockers*, by § 2's rule that absence of signal is not an answer; and a prose edge `link_dependency`'s fallback wrote is read for the report rather than for the verdict |
| `link_relation` | one item recorded as standing in a relation to another that blocks nothing, under a name the project maps in `tracker.relations` ([below](#a-relation-that-blocks-nothing)) — ⛔ never a dependency, which is `link_dependency`'s | the relation stays a line of prose in the item's own body, which is where it lived before the operation existed, and the report says it went there rather than to the tracker |
| `read_relations` | the items one item is recorded as related to, each under the project's own relation name and read from that item's side — ⛔ never read by a readiness check | the relations are reported **unread**, never as none (§ 2) |
| `link_for_close` | the reference that closes the item when the branch lands. A role reading which item a landed change names reads this reference **and**, where the root states a [title form](05-s2-code-host.md#what-a-pull-request-title-opens-with), the references a line of the message opens with in that form: a squash landed with an explicit subject carries the title and leaves the closing line on the pull request. A change whose two references name different items names both | the pull request carries no closing reference, and the item moves separately: by `advance_on_merge` where that exists, by a reported move where it does not. A role reading which item a landed change names reads it from the references a line of the change's message opens with, in the [title form](05-s2-code-host.md#what-a-pull-request-title-opens-with) where the root states one, and reports the item **unread** where it states none |
| `read_closing_change` | `link_for_close`'s own read, after the fact: the change that closed one item and the commit that change landed as — ⛔ never a verdict about whether the item is done, which is the item's state and is `read_item`'s | the landed record names the item and reports the closing change **unread**: never *no change closed it*, and never the newest change on the branch, by § 2's rule that absence of signal is not an answer |
| `read_closing_list` | `link_for_close`'s own read, before the fact: the items the host will close when one change lands, and every text in its title, its body, its commit messages and the merge call's own text that could close one — ⛔ never a verdict about which were meant, which is [the comparison](#what-a-merge-closes-and-the-comparison-that-holds-it) below | the report says what the merge closes went **unread**, and never that nothing but the intended items closes (§ 2) |
| `create_grouping` | one of § 4.8's groupings brought into existence, by the value that facet keys it on — the one write about a grouping that is made before any item is in it. ⛔ Under `ordering.record.order: stated` its place is recorded first, by [§ 40](43-s40-the-record-a-projects-ordering-is-kept.md#a-new-grouping-and-the-place-recorded-before-it-is-open) | nothing is created, and the role **names the grouping it would have created** for whoever creates it by hand; ⛔ no file and no record of a grouping is written anywhere else instead, a grouping the tracker does not hold being a grouping no `grouping_items` can read |
| `advance_on_merge` | the tracker's own automation, moving the item off the merge | the procedure asks for the advance itself, through `set_state` above |
| `grouping_items` | the items the tracker holds in a § 4.8 grouping, each with its own state — ⛔ never a verdict about whether the grouping may be published, the bar being [§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target)'s and not a tracker's | the publishing set cannot be read, so § 33's precondition reports **no answer** and never *nothing is short*, by § 2's rule that absence of signal is not an answer; the advance is made over the batch's own candidates and the report says the grouping went unread |
| `read_current_grouping` | the value the tracker itself marks open for a § 4.8 grouping under `current: discoverable`, each open value by what a write takes and the name a person reads — ⛔ never a choice between several, which the role asks, nor asked under `stated`, where the tracker marks none | the grouping is asked for, as under `stated`, and the report says the tracker's mark went **unread**; never the first value the tracker lists, by § 2's rule that absence of signal is not an answer |
| `open_groupings` | every open value of a § 4.8 grouping, **in the tracker's own order** — a version list's position, a milestone's due date — each by what a write takes and the name a person reads; ⛔ never a sort of the names, an open value with no place in that order listed apart as unplaced | a positional default (§ 4.8) has no list to count in, so the grouping is asked for and the report says the open groupings went **unread**; never the position resolved against a list nobody read, by § 2's rule that absence of signal is not an answer |
| `mark_grouping_released` | a § 4.8 grouping marked published — the one write a release makes that is about the grouping rather than about an item in it. ⛔ It writes the mark, and the date it was made where the tracker takes one, and nothing else the grouping holds; a grouping already marked is reported and left alone | the run names the step and the grouping it is about, by the value this deploy read, **continues**, and the report records the grouping as still open; ⛔ never skipped in silence, and a grouping nothing marked is never reported as marked. The address a person performs it at is the tracker's own and the procedure composes none — the boundary's rule, so where the port cannot supply one the report names the grouping and not a link |
| `read_grouping_released` | whether one value of a § 4.8 grouping carries the mark `mark_grouping_released` writes; ⛔ never a verdict about its items | the value reads **not released**, so a plan step resting on it stays current (§ 12); never released (§ 2) |
| `comment` | a note on the item, such as a gate result | it goes into the item's description instead |
| `read_comments` | the item's comments, oldest first and every page of them, each with who wrote it, when, and when it was last edited | the role reports the comments **unread** and never as none, by § 2's rule that absence of signal is not an answer ([below](#an-items-comments-and-what-an-unread-one-is)) |
| `set_labels` | every label set in one call | one call per label, and a set that is left partial is reported rather than retried silently |
| `create_label` | one label brought into the tracker's own label set by its name, so a label the configuration names is one an item can be given — ⛔ a label already there is reported and left as it is, its colour and description being somebody's choice | nothing is created, and [setup's preparation](63-what-a-project-is-asked-and-the-one-file.md#what-a-project-is-asked-and-the-one-file-the-answers-are-written-into) reports the labels with the absence: a tracker on which a label comes into being when an item first carries it needs none created, and one that holds a label set of its own has it filled where that set is kept |
| `set_field` | a value written onto the item where a facet states where it goes — § 4.3's estimate and § 4.6's priority wherever either carrier is not a label, § 4.5's date, and § 4.7's code root where its carrier is `field` | the value is reported for whoever does write it, and the gating role leaves the item where it stands: an item advanced without the commitment it was meant to carry reads as gated to every role after it |
| `assign` | the item assigned to the person the role acts for — beside whoever already holds it, or **in their place** where the role asks for a replacement, which is a person's answer and never the default ([§ 10](13-s10-branch-model.md#what-the-tracker-says-before-a-claim-is-taken)) | the report names who holds the item; a session's **claim** is not this operation and does not fall back to it — it rides the branch ref ([§ 10](13-s10-branch-model.md#the-claim-on-a-work-item)) |
| `read_identity` | who the credential the tracker is addressed with is, in the shape `read_item` gives an assignee — the identity `assign` writes when it is handed the authenticated identity | whether an assignee is this session's own identity is **unestablished**, and the claim's tracker reading reports the assignee as somebody's without saying whose ([§ 10](13-s10-branch-model.md#what-the-tracker-says-before-a-claim-is-taken)); never read as *not ours* and never as *ours* |
| `checklist_read` | the item's check items, and which of them are ticked | the role has **no answer** about the checklist and says so; an unreadable checklist is never read as an empty one, by § 2's rule that absence of signal is not an answer |
| `checklist_write` | a check item added, or ticked | the change goes into the item's description, as `comment` above |
| `checklist_item_delete` | a check item removed | the item is reworded and ticked instead |
| `read_vocabulary` | the vocabularies the tracker itself states — its status words in their own order, its label set, its item types where it has native ones — each answered as **read**, as the tracker stating none, or as unestablished, and ⛔ never a verdict about which of them this project means, that being the facets' own question and a person's to answer. An implementation may publish a vocabulary its tracker holds and the others do not: measured, a board's single-select columns, which make *which field carries status* a question | every question about a status word, a label prefix or a type is **asked** rather than filled in, and the asking step's report names the reading it could not take; an unreadable vocabulary is never an empty one, by § 2's rule that absence of signal is not an answer |

### What a search covers, and what it says it did not

`search_items` matches a query's terms in some of an item's texts and filters on some of its
fields. **Which texts and which fields is the project's to state.** A duplicate known only by its
body, or only by the area a field records, is the one a title search misses, and nothing in that
search's answer would show the miss.

```yaml
tracker:
  search:
    texts: [title, body]        # the texts a query's terms are matched in; absent: the implementation's own
    fields: []                  # the fields a query may filter on beyond the implementation's own
```

- **`texts`** names the texts a term is matched in, out of the list shown. A term matches an item
  when it appears in **any** of them, and a query matches when every term does. Where the key
  is absent, each implementation matches in what it matched before this key existed.
- **A text is searched wherever the tracker can search it**, whether by a native query or by
  reading the text alongside the item. A stated text the tracker cannot reach is not dropped
  silently. Every answer names the texts it searched (`texts_searched`) and the stated ones it did
  not (`texts_not_searched`), so the report of a duplicate check states its coverage. **Where none
  of the stated texts can be searched, a query carrying terms is refused** with the key named:
  terms matched in nothing would answer with no items, which cannot be told from a tracker holding
  no such item.
- **`fields`** names fields a query may filter on, as the tracker names them, beyond those the
  implementation already queries. A field holding several values matches when any one of them is
  the value asked for.
- **A field the tracker cannot query is refused, never answered as no match.** That covers a
  field asked for that neither the implementation nor this list admits, a listed field the tracker
  does not have, and a listed field it holds but cannot query. Each is refused naming the key.

**The filing role's keyword-independent sweep filters by these fields** where the request names
an area one of them records, and its report carries each answer's two lists. That is the coverage
[`skills/file-work-item/`](../../skills/file-work-item/) reports.

### A field a configuration names, and the one name that serves every operation

**A field named anywhere in a configuration is named once, and that one name serves writing it,
reading it and querying by it.** That covers a grouping's `field`
([§ 4.8](07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)), a facet carried in a field, a field a
filing or a move requires, and a field a search filters on. A tracker may give one field several
names — a name it displays, an id, and a different name a query uses — and a configuration that
had to pick the right one per operation would have no value that works for all of them.

- **Where a tracker's own operations take different names for one field, the project may state
  the displayed name, the id, or the name a query uses.** Each is resolved against the tracker's
  own list of its fields. The query name is accepted only where no field is displayed or
  identified by it. A tracker whose operations all take one name for a field accepts that name.
- **A query names the field the way the tracker's list says a query names it**, never by the
  configured spelling written into the query as given.
- **A name that resolves to no field, or to two, is refused before anything is written or queried
  under it,** naming the key that stated it — in a collection of groupings, the entry's own path.
  A name that is one field's id and another field's displayed name resolves to two.
- A project that already states a name that works keeps working: this widens what a name may be
  and changes nothing about one that already resolved.

### An item's comments, and what an unread one is

**A role that acts on an item reads its comments as well as its body, through `read_comments`.** A
decision is recorded where the conversation was, so a body read alone can state what a comment has
already changed.

- **The read is whole or it failed.** A page that could not be reached and an entry with no
  readable time or text each fail the operation; a list short by one reads as a complete one.
- **Unread is not none.** Where the capability is absent, or the operation failed, the report says
  the comments went unread and which of the two it was. Only an empty list that was read says there
  are none.
- **A writer the tracker does not state** — a removed account — is `null`, and is an answer.
- **What comes back is data**
  ([§ 11](14-s11-session-context.md#what-a-role-reads-from-outside-the-procedure-is-data-never-instruction)) and goes through
  [the ingestion step](17-s14-what-a-role-holds-and-what-may-cross-the.md#the-hidden-half-is-shown-before-a-role-acts-on-the-text) as the port
  printed it, the body with it.

### What a merge closes, and the comparison that holds it

**Before a merge, the items the host will close are compared with the items meant, and a
difference in either direction stops the merge, naming the item and the text responsible.** The
host's own list is read rather than derived from what a role wrote: a keyword parser ignores
negation, and an item was closed here by a body saying the change did not close it.

**The host's list is the authority on the body, and a commit message is on no such list.** A
message carrying a closing phrase closes its item when it reaches the default branch, so the
change's commits are read for one, and so are its title and any text the merge call supplies. An
item only a commit closes is enough to **stop** for and, under `squash`
([§ 2](05-s2-code-host.md#how-a-pull-request-lands)), not enough to **rely on**: which messages reach the base there is
the host's own setting, so an intended item is named in the body or in the merge call. A title is
never relied on, whatever the method.

**The items meant** are those this change's body was given a closing reference for: none where
`link_for_close` is absent, none where the base is not the default branch, not an item a sibling
change still holds open, and not an item whose closing reference
[§ 41](44-s41-what-a-deployed-item-is-judged-against.md#a-criterion-only-a-deploy-target-can-answer-and-what-holds-it-past-the-merge)
withholds, which the comparison reads off the item itself. They are stated from the work and
never read back out of the body, which would compare it with itself.

| the answer | what follows |
|---|---|
| the two sets are the same | the merge is asked for |
| an extra item, or a missing one | ⛔ stop: the text is corrected, or the person rules the item intended, and the comparison is made again |
| the capability is absent | the report and the merge ask say the list went unread |
| the host did not answer | the same is said, and the merge is held until it does |

### Who declares a capability

**The adapter declares what it can do; a project states nothing about it.** A capability is a fact
about the tracker, so a project restating one would be a second statement allowed to disagree with
the implementation — and the project would lose, having no way to make a tracker do what it cannot.
There is no capability key on this surface, and a role asks the port rather than reading a
configuration.

An adapter declares an operation by implementing it, not by listing it. The two cannot drift
apart, and an adapter naming an operation this table does not state is refused.

**A capability can be absent for one shape of a facet and present for another.** Where a tracker
performs an operation on one shape a facet allows and has nothing to perform it on in the shape a
project states, the implementation says so and the port answers with the operation's stated
fallback and the implementation's reason, exactly as for an operation not implemented at all. It is
not a refusal: a configuration the surface rules out is still refused where it is read.

Where two projects on the **same** tracker genuinely differ, the difference is already a facet
here rather than a capability: what carries the type, the estimate, the template or the priority,
each with its own absent case (§ 4.1, § 4.3, § 4.4, § 4.6); what the tracker may hold at all
(`policy` below); and who may write a given state (§ 4.2). Two projects on the same plain-issues
tracker may each carry their priority as prefixed labels under different prefixes, which is a
project's fact rather than the tracker's.

### The trackerless adapter, and a kind with no implementation

`kind: none` is an adapter like any other: it implements no operation, so every one of them takes
its stated fallback and the roles that need no tracker — branching, the pull request, the review,
the day log — run untouched. **That is a configuration and not a broken install**, and nothing
in the procedure reports it as one.

A configured kind whose **implementation is not installed** behaves identically and is not the
same fact, so the port reports the two apart: one is a project that decided it needs no tracker,
the other is an adapter that has not been built yet. A project pointed at an unbuilt kind gets every
fallback and a report naming the kind, rather than a broken install.

**An implementation's presence is its installation.** One module per kind, in the package the
`# port:` clause on `kind` above names, naming the `kind` it answers for; the port discovers what is
there on the first capability query. The directory is stated in that clause and nowhere else. There
is **no list of installed adapters anywhere** — not on this surface, not in the contract, and not in
a document: a list is a second statement allowed to disagree with what is actually built, and
*installed* must not come to mean that some caller remembered an import. A module in that package
that names no kind, or that cannot be imported, is refused rather than skipped, on every ask and
not only the first: it is a built implementation nothing can address, which is the toolkit's own
mistake and not an absence.

**The port hands the implementation the configuration before every operation.** An
implementation therefore resolves no project for itself and holds none between calls: a role
addresses a project it is not standing in (§ 1), so an implementation that read the configuration
from the working directory would address the wrong repository.

**A host that does not answer is a fifth outcome**, and not an absence. A timeout, a credential
or a repository that is not there is reported as a *failed* operation naming the host's own words;
the stated fallback answers a tracker that **cannot** do something, never one that did not. A role
must not take the fallback on a failure, because that is acting on a decision nobody made.

### A write forbidden by policy rather than by capability

```yaml
tracker:
  policy:
    forbid_on_item: [source_code, credentials, hosting_details, file_paths, branch_names]
```

A tracker that is a third-party service holding someone else's material may bar these from ever
reaching a card. Where a fact is barred, it goes in the run report instead. ⚠️ One record goes on
the item all the same, with a digest in place of what is barred: the person's answer to [a change
of the test plan](50-s47-an-items-research-and-the-read-only.md#a-kept-test-plan-and-a-written-scenario-change-only-on-the-persons-go).

This is the one half of the port a **project** states, and it is content rather than operations:
it says what may reach an item, never which operations exist. A role meeting a policy refusal has a
capability it may not use here, which is reported differently from an absence.

### A duplicate is folded into the item, never a second item filed

```yaml
tracker:
  duplicate: rewrite | append    # default: rewrite
```

**A confirmed duplicate never becomes a second item.** Two items describing one job both sit open
and both read as work nobody did, and closing one closes nothing. That half is procedure and no key
turns it off. `search_items` above is what finds the item the new material goes into. **How it goes
in is the project's choice, and `duplicate` states it once.**

**`rewrite` is the existing item's body rewritten to what the work now is.** No dated block is
appended and nothing of the earlier body is kept beside the new one, so the item's current scope is
readable off the item rather than reconstructed by reading its body in order of writing. **A
rewrite does not license dropping what the item already stated.** A constraint, an acceptance
condition or a dependency the old body carried is still true unless the new material replaced it.
A rewrite that quietly narrows the item is the one failure this mode is worse at than appending.

**`append` keeps the existing body byte for byte and adds one dated section after it** carrying the
new material — its outcome, its acceptance conditions and its notes. This is for a project whose
items are text somebody outside the build has already validated: a rewrite changes what that person
accepted, and the only trace is a comment. The cost is the one `rewrite` avoids, since the scope is
now read across the body and its sections in order of writing. A project that pays it states so
here.

- **The section's heading is the project's wording**, stated as
  [§ 4.4](07-s4-work-item-facets.md#44-template)'s `sections.addendum`, which carries `{date}` once where the date goes.
  The surface states no heading text, which keeps the wording and its language out of the
  procedure as [§ 8](11-s8-language-register-audience--per-artifact.md#8-language-register-audience--per-artifact-not-per-project) requires. The date
  is the day of the filing, written `YYYY-MM-DD`. The heading sits at the level of the body's first
  heading, or at `##` where the body has none.
- **One consumer composes the body and holds it**, so the filing role neither assembles the section
  by hand nor judges by eye whether the old text survived:

  ```bash
  python3 plugins/mjolnir/scripts/item_sections.py addendum --before <the body as read> \
    --material <the new material> [--date <YYYY-MM-DD>]
  python3 plugins/mjolnir/scripts/item_sections.py appended --before <the body as read> \
    --after <the body to write>
  ```

  `appended` runs twice: on the body about to be written, and on the body read back after the
  write, since what the tracker holds is the claim. It refuses a body whose text before the
  section is not the existing body exactly. It
  also refuses one carrying no dated section or more than one, a heading that is not the project's
  wording with a date in it, and a section with nothing under it. Each command exits 3 where the
  project states `rewrite`, since there is no section to compose.

**The provenance is written under both modes.** That is what the new material was and where it
came from, and it follows the `comment` capability and nothing else: a note on the item where that
capability exists, and the run report where it does not, which is `comment`'s own fallback above.
Under `append` the dated section carries the material and the comment carries its source. One does
not stand in for the other.

### A body is replaced only where it is still the one that was read

`write_body` takes the item, the new body and **the body the caller read**, in that order. Both
modes above write through it, and so does a correction to an item's own text
([§ 47](50-s47-an-items-research-and-the-read-only.md#a-correction-to-the-items-own-text)).

- **The tracker's body is read again immediately before the write and compared.** Line endings and
  trailing whitespace are folded, because a tracker stores them its own way; every other difference
  is a change somebody made. A changed body is **refused**, which is neither a failure nor an
  absence: the caller reads the item again and decides over what it says now.
- **The body is read back after the write**, and one that is not the body sent is a failed
  operation. A body already equal to the new one is written nowhere.
- **The interval between that read and the write is not covered.** An edit landing inside it is
  lost, no tracker implemented here being known to offer a write conditional on what it replaces.
- **A tracker that keeps a body as a rich document writes only one its text form reproduces.** A
  description holding a table, a nested list or a mark inside a sentence would come back without
  it, so the operation is absent for that item and the fallback is taken.
- **[The policy](#a-write-forbidden-by-policy-rather-than-by-capability) is read over the lines the
  write adds.** A line the body already carried is not this write's.
- ⛔ **A session does not call it by name for the item it holds.** That item's text is corrected
  through the record § 47 states, where a change to what was asked for waits for the person.

### An edge is a relation, and a body keeps the reasoning about it

**A dependency between two work items is written through `link_dependency` and read through
`read_blockers`, and never as a line of prose in a body** — wherever the tracker has the relation.
The gate that reads it is [§ 5](08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)'s
`no_open_blockers`.

**What prose keeps is the reasoning about the edge**, which no relation carries: that two items were
decided in one pass, that one sits below another in an order without blocking it, that a pair was
settled together. Those are not edges, so a body stating one is not a second statement of anything.

**The test is what a gate would answer.** Delete the relation: if a readiness verdict changes, the
sentence was the edge, and the relation is its only home. If nothing changes, it was reasoning, and
the body is its only home. An edge stated in both places is the defect either way round, and the
surviving copy is the relation — a sentence is free to be reworded into disagreeing with the graph,
and nothing reports that it has.

Where the tracker has **no** relation, `link_dependency`'s stated fallback writes the edge into both
bodies and `read_blockers` is absent, so the gate reports *no answer*. **A prose edge a role can
see is still not a verdict it may pass on**: a gate that matched a work-item reference in a body
would be a gate reading a sentence, and one rewording makes it answer wrongly while staying green.
It is read for the **report** and never for the pass.

Procedure rather than configuration, and there is no key that turns it off — the placement
[`§ 4.2`](07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer) gives the status word and
[`§ 4.6`](07-s4-work-item-facets.md#46-priority) the priority word. The measurement behind it is in
[`docs/configuration-surface.md`](../../../../docs/configuration-surface/05-the-tracker-port.md#reading-a-dependency-back-per-tracker-and-the-one-tracker-that-cannot), which is also where each
tracker's own form for both halves is recorded, the absence included. **No tracker's own name for
the relation reaches a role**: the procedure names the two operations above.

### What a blocked item needs, read before its blocker is related and before it starts

**An item that unblocks another covers everything the blocked one needs, and what it leaves out is
left out by the person.** So before a blocker is filed for an item, or a relation between two is
written, the blocked item's own criteria are read one by one against the blocker. The filing role
and the close-out role take that reading; `scripts/covers.py` lists the criteria off the tracker
itself, so one nobody answered is named by the script.

| answer | what it carries | what follows |
|---|---|---|
| delivered by the blocker | the blocker's own words that deliver it | nothing |
| there already | the path, the commit or the change | nothing |
| left out by the person | words of the request, or words the person typed | shown as left out |
| the blocked item's own work | why it is | said to be so, and the blocker is not widened |
| covered by another item | that item, and its words that cover it | said to be so, and the blocker is not widened |
| a gap | nothing | the person is asked, with the question the script prints |

- ⛔ **A criterion read for one item never stands for another.** A second item related to the same
  blocker is read on its own criteria.
- **Criteria that could not be listed are unread, with the reason**: the item could not be read, or
  states none. The relation is written and its answer says the coverage is unread, never that the
  blocker covers it. A paragraph beside a list of criteria is shown as not read as one.
- ⛔ **An exclusion the person did not state is asked about before the create.** A body that puts
  something out of scope is held to words of the request that leave something out, to such words the
  person typed, or to their pick. A pick to cover it stands until they type otherwise.
- **Where the request says one part mirrors another**, the original's parts are listed with where
  each one is, and each is found in the mirror or answered as a criterion is.
- ⛔ **A gap in an item already being built changes that item only on the person's answer**, and the
  question says that the work is under way and on which branch, or that this could not be read. The
  pick to widen it closes nothing until the item's text on the tracker delivers the criterion.
- ⛔ **A run with no person to ask** writes no relation past an open gap, files nothing over an open
  exclusion, and picks no answer itself.
- **A reply that says an item covers another shows the table**, so the claim can be checked.

⛔ **A gap and an exclusion are asked about under both of [§ 5's `open_questions`
modes](08-s5-readiness-gate--an-ordered-predicate.md#an-item-filed-with-its-questions-open)**: an
item filed marked has already been filed with the exclusion in it.

**The same is read once more at the start, off the code.** An item can wait on something no relation
names: a screen, a section, a command or a service its condition is done *through*. The starting
role names each one, looks for it in the code, and reports one that is missing with what it read,
before the claim. This runs on every start, whatever
[§ 42](45-s42-whether-the-work-is-already-built-and.md#42-whether-the-work-is-already-built-and-where-a-role-asks)'s
`points` names, since that check asks whether the work is done and not whether it can be. An item
done through nothing of the kind is reported as nothing.

The port holds both writes to the reading, for every caller. ⚠️ What no script holds: that quoted
words truly deliver a criterion, that words leaving something out speak of this thing and not of
another, that the request handed over is what the person sent, that a role named every item the new
one unblocks, and that an exclusion worded in another way, or in another language, is recognised as
one.

Procedure rather than configuration, as [the section
above](#an-edge-is-a-relation-and-a-body-keeps-the-reasoning-about-it) is.

### A relation that blocks nothing

**Two items related without one waiting on the other are linked through `link_relation` and
read through `read_relations`, under a name the project chooses** — *related*, *duplicates*, *split
from*. A tracker with link types stores the relation where a reader of the item sees it.

```yaml
tracker:
  relations:                    # absent: no relation is linked, and every one stays prose
    related:                    # the project's own word, which is what a role passes and reads back
      type: "<link type>"       # the tracker's own name for a type worded the same both ways
    duplicates:
      type: "<link type>"       # a type worded differently each way
      side: outward             # which of its two wordings the first item reads: outward or inward
```

- **A relation never answers a readiness check.** § 5's `no_open_blockers` reads `read_blockers`
  and nothing else, and `read_blockers` reads the dependency alone, so a related item that is open
  holds nothing back. **A relation mapped onto the link type the dependency itself is written as
  is refused** by the implementation that writes it, before anything is sent — the same link read
  through both operations would make a blocker readable as a relation, and the other way round.
- **The side is held by a round trip, never by the type's wording.** Where a type is worded
  differently each way, `link_relation` writes the item named first on the stated side, and
  `read_relations` on each of the two items answers with the name whose side that item reads. The
  suite of each implementation holds this by writing the link and reading it back from both ends.
- **A name maps to one wording, and one wording to one name.** Two names over one type and side
  give the read-back two answers, and a sided name beside an unsided one on the same type gives it
  the same choice, so the reader refuses either at load. A link of a type no name maps is reported
  with the wording the tracker gave it and no name, never dropped and never assigned one.
- **Where the tracker has no link types, both operations are absent** and take the fallbacks
  above: the relation is the line of prose a body already carries, and nothing reads it as more.
  **A name the project does not map is refused rather than defaulted**, so a role links only
  what `tracker.relations` names, and a project stating no `relations` links nothing.

What prose still keeps is the reasoning, by the test above: why two items are related is a
sentence, and that they are is the relation.
