## The tracker port, part 2

### What the board's host answers

These are the host's own answers to the implementation behind `kind: github-projects`. Each one is a
shape the implementation takes because of what comes back, and none of them is derivable from [the
operations table](05-the-tracker-port.md#the-tracker-port).

| What is asked | What comes back |
|---|---|
| the same field asked for **by name** twice in one query | refused outright — `fieldConflict`, *has an argument conflict* — and legal only with an alias on each. So the implementation asks for none by name: it reads a card's whole value connection once and keys the answer on each value's own field name, which has no alias to get wrong and costs one request rather than one per field |
| a card's values, for a card on a live board | only the columns that **hold** a value: the host-managed ones carry none at all, so a column read as empty and a column the host maintains are the same answer and a write has to be refused by the field's own type rather than by its value |
| a number that names a pull request | the host's own typename says which of the two it is, and a merged pull request answers with a state no `statuses` list contains. A stronger guard than reading a URL for `/pull/`, while the implementation beside this one takes the weaker route |
| a board addressed by an owner's login | resolvable through the owner interface with a fragment per owner kind, so nothing has to know whether an owner is a person or an organisation. Asking the wrong one of the two by name answers an **error** rather than nothing, which is what makes the guess expensive |
| a board with more items than one page | the page's own cursor, and nothing in the answer that says a list is short. The client's paginate flag follows top-level pages and not a nested connection, so the ceiling is silent: a round total is the signature of an unfollowed cursor |
| a project number nothing resolves | `NOT_FOUND` with a non-zero exit, which is why an address the reader accepts and the tracker rejects arrives as a failed call naming the owner and the number rather than as an empty board |
| a field value handed in as one variable — the whole input object the write takes | refused: *provided invalid value*, because the client sends a variable as a string and the host wants an object. So a write takes the value as a **typed scalar**, one document per kind of column, and nothing is pasted into a request |
| a number sent as that typed scalar | refused in turn: the client's typed field parses an integer and leaves anything else a string, and the untyped one is a string by definition, so a `Float` cannot travel as a variable at all. The number is formatted into the document — safe for one reason that does not generalise, which is that it is a `float` by then and a non-finite one is refused before formatting |
| the board's items, read immediately after a card was added to it | the card is **absent**, while the item's own card list already carries it — and the host's own count agrees with the short page, `hasNextPage` false. So the one omission a board read can carry is invisible to anything a reader could check, no guard catches it, and what the operation states instead is the bound: a duplicate check run straight after a filing may not see what it just filed |

The last two arise from writing rather than reading, and every read is green over them, which is why
the live half of a run through this port is a write and not a report.

### What the card tracker answers, and where each answer is read

These answers are *established*, not measured, per
[`schema.md § 11 → A report names what it could not establish`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish).
The implementation behind `kind: trello` speaks the tracker's HTTP interface with a key and a token,
and this repository's shell holds neither, so nothing below rests on running the adapter. Two weaker
sources stand in its place and are **named per row**, because they do not agree everywhere:

- **a live board, through a different interface** — a connector over the same tracker, which reads
  and writes cards but is not the interface the adapter speaks. What it shows about the tracker's
  own shapes is observation; what it shows about an endpoint is nothing.
- **the published reference** — the tracker's own statement about the interface the adapter does
  speak. Authoritative about the endpoint and unverified against a running one.

| What is asked | What comes back | Established by |
|---|---|---|
| where a card's number lives | the card's URL is `/c/<link>/<number>-<slug>`, and the number opens the last segment; the connector's card carries **no** short-id field at all, which is the table's own row | a live board |
| what a card's state is | the board's states are its **lists**, and whether a card is archived is a separate fact — so a card in the project's terminal list is not archived and an archived card is still in a list. Both are reported, never collapsed | a live board |
| what classifies a card | labels, as board-level objects carrying a free-text name. The name need not be unique, and a label may have a name and no colour, so a name is resolved to **at most one** label and an ambiguous one is refused | a live board |
| whether a comment can be posted | **yes**, and this is the one row that refutes [the operations table](05-the-tracker-port.md#the-tracker-port): the connector posts one, lists them, reads one back, and the board's own history names `COMMENT` as an action type | a live board |
| whether a check item can be removed | the connector has `create`, `add_item` and `update_item` — rename and tick — and **no delete**, which is the table's row exactly; the checklist endpoint documents `DELETE /checklists/{id}/checkItems/{id}` | both, disagreeing |
| whether labels can be set at creation | the connector creates a card from a list, a name, a description, a due date and a position, then attaches labels one call each — the table's row; the card endpoint documents `idLabels` on the create and on the update | both, disagreeing |
| what a custom field costs | a board can have none, and the connector addresses one by an option id per type. So the one value § 4.5 names reaches this tracker as the card's own `due`, and a facet pointing anywhere else is refused naming the power-up it would need | a live board |
| how a card is addressed by its number | the card endpoints take an id or a short link and **not** the number; the number resolves only as a nested segment of the board's own card path, which is the slot the documented `filter` keyword occupies. So the adapter resolves a number through the board's card index instead — which is also the only route to an **archived** card by number | both, agreeing |
| whether a collection can be read whole | the card collection names no cursor, and a collection answers at most 1000. So there is no page to follow and nothing to truncate, and the only honest guard is to **refuse** an answer that reaches the ceiling — a board that genuinely holds that many included | the published reference |
| what a refusal looks like | 429 with the limit named, at 300 requests per 10 seconds per key and 100 per token; the key and the token travel as query parameters, which is why every failure message here names them rather than quoting the call it made | the published reference |

Where the two sources disagree the adapter follows the reference, under
[`schema.md § 3 → Who declares a capability`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#who-declares-a-capability),
which makes a capability the adapter's own fact. An operation declared absent that in fact exists
leaves a role taking a stated fallback for ever with nothing reporting it; one declared present that
does not exist comes back as a failed operation naming the call. The second is visible and the first
is not, so the two disagreeing rows — the check-item delete and the labels at creation — are
implemented.

No row rests on a call from that adapter to a running host, so the reference-only rows are the
reference's word and nothing beyond it. What a run of it takes is a board and the pair of variables
[`examples/trello.yaml`](../../plugins/mjolnir/config/examples/trello.yaml) names, and the shell
this repository's own roles are handed holds neither, since nothing here is configured for that
tracker.

The implementation's own suite cannot answer what the host does with a payload, which is why the
read half has to be driven against a live board by hand and recorded on the work item: a
collection past one page read whole, a card's columns out of one query, and the pull-request guard
refusing a pull request's number.

### What the issue tracker answers, and where each answer is read

These answers are *established*, not measured, for the same reason
([`schema.md § 11 → A report names what it could not establish`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)).
The implementation behind `kind: jira` speaks the tracker's own HTTP interface with an account and a
token, and this repository's shell holds neither. Two weaker sources stand in its place and are
**named per row**, because they do not answer the same questions:

- **a live site, through a different interface** — a connector over the same tracker, read
  for the tracker's own shapes and for nothing a site holds. What it shows about those shapes is
  observation; what it shows about an endpoint is nothing.
- **the published reference** — the tracker's own statement about the interface the adapter does
  speak. Authoritative about the endpoint and unverified against a running one.

| What is asked | What comes back | Established by |
|---|---|---|
| what an item's identifier is | the project's key and a number, and the key resolves across the **whole site** — so a key from another project answers perfectly rather than being refused, which makes the project key a guard and not a label | a live site |
| what a state is | a status the item is **in** and a transition that leads there, and a transition's `name` is a separate field from the `to.name` it leads to. So a status word is matched on what a move leads to; matching the verb would match the wrong half on every workflow whose verbs differ from its states | a live site |
| which statuses an item can reach | what the workflow offers **for that item's type**: one type can be offered a few of a project's statuses and another all of them. So a word the project states and this item cannot reach has two readings — a vocabulary the tracker lacks, or a move this workflow does not allow from here — and neither is assumed | a live site |
| what a move can carry | the fields a transition offers, asked for with `expand=transitions.fields` and keyed by the field's id, each with its type and, where it has them, the values it takes; the move's own write takes them under `fields` beside the transition's id. So a field the project states for a move is held to that offer before the write, and one the move does not offer is refused rather than sent. A resolution on a move to a finished status is the case a workflow can require, and what a live site answers to it is not established here | the published reference |
| which types an item can have | a project's own set, which need not match its branch-prefix vocabulary in size — the case behind `type_branch_prefix` being a map rather than a boolean ([`schema.md § 4.1`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#41-type)). And a type is **required at creation**: there is no filing without one, which is the one place this tracker forces a question the code-host trackers leave open | a live site |
| what a dependency's two sides are called | the link type reads `inward: is blocked by` / `outward: blocks`, and the call's `inwardIssue` is the item that **blocks** — the inversion the table's own row names, now with both halves in hand. Read the wording and the dependency is filed the wrong way round, and nothing in the answer says so | a live site |
| how a dependency reads back | the entry an item carries names the *other* side, so an entry holding `inwardIssue` means this item **is blocked by** it. Which is why the adapter's direction is held by a round trip rather than by reading the call: the write and the read are two separate chances to invert it | a live site |
| whether an estimate exists on this tracker | a native composite field, holding a duration as text (`2h`) and mirrored as seconds. The values can come from a closed ladder of size classes mapping to hours rather than being free numbers, and there `estimate` here is *(native field, hours, a closed set)*. Whether an item with no estimate still starts is the **gate** and not the carrier, a statement about the readiness list. Read as the carrier being absent, it would make a configuration claim that a project sizes nothing where its board can size every item | a live site |
| what a search costs | a query with **no restriction is refused outright** — *Unbounded JQL queries are not allowed here*. So the project restriction is the only shape the host accepts, which is also why the state qualifier the plain-issues implementation has to refuse cannot arrive here: every term is quoted into an operand | a live site |
| what a body is | a structured document rather than a string, on the interface version the adapter speaks. So no markdown body is simply sent: the adapter renders headings, paragraphs, bullet and ordered lists and fenced code, states that nothing else survives, and reads a document back the same way — a fuller renderer is a markdown parser, which would be the implementation deciding what a template means | both, agreeing |
| how a custom field is addressed | by an id that is **site-specific**, so a field is named in a configuration and resolved against the site's own catalogue per run. And a name is not unique there, so an ambiguous one is refused rather than resolved by position | both, agreeing |
| what a field holding several values takes | the whole list under the field's id, which replaces what was there; the catalogue states `array` and the element type beside it. An option is a member named by `value`, a user by `id` (read back as `accountId`), and text is itself. A component or a version is shown by `id` in this interface's own example and by `name` in the self-hosted product's, and `name` is what is written here. The reference states no shape for a sprint's elements, so one is refused | the published reference, the `name` form and the replacing in the self-hosted product's alone |
| who moved an item | the history names an author, and **a script running under somebody's token is indistinguishable from that person in it**. So the advance-off-a-merge operation reports whether the last status change was made by something *other than this credential* and refuses to call it automation | the published reference |
| whether the merge is visible here | **no**: the merge is on the code host, and nothing on this tracker ties a status change to one. So `link_for_close` is absent — there is no closing keyword to compose — and the advance operation answers the tracker's half alone, with the other half read from § 2's host | both, agreeing |
| how a search is paged | a cursor in the answer, followed until the host says it is the last page. A page that fills says nothing about whether more exist, which is the same silent ceiling the board implementation pays a cursor-follower to avoid | the published reference |

A transport is a *seam*, so a guard inside it is a guard a substituted transport walks straight past
— the standard being
[`schema.md § What earns a test`](../../plugins/mjolnir/config/schema/03-the-loop.md#what-earns-a-test-and-what-makes-its-red-believable),
where a guard's red has to be believable rather than merely present. With the address and the
credential resolved inside the transport, both guards would be walked past: a site carrying a path
and a shell holding no token would both read as *the call went out and the host answered*. Both
guards sit above the seam, as in the card implementation, and the transport is handed an address and
a credential rather than reading either — so a guard on either is a guard every transport is held
by, the substituted one included.

The same standard,
[`schema.md § What earns a test`](../../plugins/mjolnir/config/schema/03-the-loop.md#what-earns-a-test-and-what-makes-its-red-believable),
holds the port contract's suite: it registers a double against a kind nothing is installed for,
and a kind chosen out of the set the surface states runs out once every kind is implemented,
leaving the block unasserted while reporting a failure nobody could fix. So the kind is **derived**
from a stated word rather than chosen out of the stated set.

What this leaves unestablished: no row rests on a call to a running host through the interface the
adapter speaks, so every reference-only row above is the reference's word and nothing beyond it.
What a run takes is the site and the pair of variables
[`examples/jira.yaml`](../../plugins/mjolnir/config/examples/jira.yaml) names, and the shell this
repository's own roles are handed holds neither.
