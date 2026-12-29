## 12. Ordering

```yaml
ordering:
  carrier: command | none                    # required; absent_reason
  command: "<prints the takeable items, most takeable first>"   # when carrier is command
  absent_reason: "…"           # required when carrier is none
```

Which item a role takes when its invocation names none.

**The procedure derives no ordering and invents none.** Every store it could derive one from
answers a different question: a priority tier states importance and not sequence, a dependency graph
states which items *may* be taken rather than which of them to take, and a backlog's own listing is
whatever the tracker sorted by. Which item to take next is never the toolkit's judgement.

**So the ordering is read from wherever the project already keeps it, through a command
the procedure runs and does not interpret.** The contract is the output: the command prints the
takeable items, **most takeable first, one identifier per line**. Blank lines are not items. The
order is taken as given and never re-sorted.

`command` is a command the procedure runs as given, never a path it prefixes with anything. It is
run from the skills root, like every path on this surface (§ 1), and the procedure reads its output
rather than its exit status beyond failure.

**`carrier: none` is an answer and not a stop.** A project that keeps no ordering has a role that,
invoked with nothing, **says exactly that and asks for an item by number** — never a silent fallback
to whatever the tracker happened to list first, by § 2's rule that absence of signal is not an
answer. ⛔ A command that failed is no such answer: an ordering that could not be read is reported
as unread, per [§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish), and the
role ends there.

**Why a command and not an operation on the port.** § 3's operations are a closed set of things
every tracker is asked for, and this is a fact about a tracker on one project and about a document
on another, which may live outside every tracker and every tree.

**An ordering is not a gate.** § 5 asks whether *this* item may start; this says which item to offer
first, and a project may configure either without the other. So a gate's `queue_position` does not
read this facet: `carrier: none` here is an *answer*, so a check reading it would stop meaning
anything on a project that keeps no ordering, where § 5 refuses the same gap in [`§
4.6`](07-s4-work-item-facets.md#46-priority) outright. That check compares the priority § 4.6 carries.

### A start with nothing named, and the plan the person stated

The ordering answers which item is most takeable. It cannot answer what the person said the session
is for. [§ 24](27-s24-session-restore--the-readings-a-pass-is.md#the-plan-a-person-stated-for-the-next-session) records that plan as free text in the
person's words, and a plan may name an item, a set of items, or work that is no item at all, such as
a release. A start that read the ordering alone claimed its first free candidate over a plan naming
other work, measured on 2026-12-11 (#595): the plan named a set of items and then a release, and
the start claimed an item outside the set and had to give the claim back.

⛔ **A start with nothing named works the current milestone, or it ends.** Where the project keeps
an ordering, no step of it asks which work to start, goes on into a later milestone, or proposes
one. It is procedure with no key. ⛔ Before any of it, named item or none, a session that already
holds an unfinished item is declined, by
[§ 10](13-s10-branch-model.md#an-item-in-flight-in-the-session-and-the-start-it-stops). Every case
below is settled before the readiness gate, so a start that ends leaves no ref, no assignee and no
tree.

**The current milestone** is the first open value of the ordering record's grouping, in the order
[§ 40](43-s40-the-record-a-projects-ordering-is-kept.md#the-order-between-groupings-and-what-a-pass-over-them-reports)
states. A closed one is passed over: closing a milestone is what moves the work on.

| Case | What the start does |
|---|---|
| An item is named on the invocation | Takes that item. Naming it already chose it, so neither the plan nor the milestones are read against it |
| No plan is recorded, a retired one counting as none, or the plan is spent | Takes the first free item of the current milestone, and its reply says in one line that no plan is recorded, or names the spent plan with its date and branch and each item with its status |
| A plan is recorded | Follows it where the table below says so, and otherwise works the current milestone and says why the plan was not followed |
| Nothing in the milestone being worked can be taken | Ends, naming each open item of it with what holds it: its claim's ref, its route, the stop the readiness list reads |
| The milestone being worked has no open item and is still open | Ends, saying so and that closing it moves the work on |
| The order leaves out an open milestone | Ends, naming the milestone, the configuration file, the key and its line. The place is never guessed, and the milestone is never put last |
| The plan, the order, the ordering or the milestone's items could not be read | Ends, naming which and why. ⛔ An unread plan is never read as *no plan*: a skills root git places no repository at is this case |
| The project states no order between milestones | Takes the first free item the ordering lists, and ends where none is |
| The project keeps no ordering | Asks for an item by its identifier, as above. ⛔ The one case that asks |

**Free** is an item the ordering offers whose claim is free, that no `carrier_routes` entry matches
(§ 7) and that the readiness list admits, read through the same walk the restoring role's opening
takes. An item held only by a label that yields (§ 5) comes after every other free one. ⛔ A claimed
item is never taken: its claim is read as step 4 of the start reads it, held meaning taken and not
landed, and a claim that could not be read drops the item as unread, never as free.

⛔ **An item the start took is its own pick, and a refusal on it falls through.** A refused take, a
readiness stop or a claim taken in the same moment moves to the next free item of the current
milestone with no question, the reply naming each one passed over with why. With none left the
start ends, as the table says. An item named on the invocation stays named, and a refusal on it
stops and asks.

#### The plan, and what the start does over each step

The plan's **current step** is the first step that names an item with work left, or an unreleased
value of the ordering record's grouping, each matched as a whole word. ⛔ **A step whose named items
are all done is finished and passed over**, where it names no grouping value. Done is the item
standing at the terminal role (§ 4.2), read through the port and never by a status word. A step with
any item not done, or not read, is not finished. ⛔ **A step naming one grouping value and no item
is finished once § 3's `read_grouping_released` reads that value released**; a value read not
released, or unread, leaves it current. ⛔ **A plan whose every step naming work is finished is
spent**, by the rule and through the one function
[§ 24](27-s24-session-restore--the-readings-a-pass-is.md#the-plan-a-person-stated-for-the-next-session)
states, a step naming no work after the last finished one keeping it current. A tree whose branch
has no plan reads the main checkout's, as § 24 states.

| The current step names | What the start does |
|---|---|
| An item that is free | Takes it, whatever milestone it is planned into, and falls through to the current milestone |
| A milestone, and nothing landed where its work lands since the plan was stated | Works that milestone, or ends over it as the first table says |
| A milestone, and a change landed there since, or either time went unread | Works the current milestone, saying the plan is older than the latest change. § 24 defines both times |
| Anything else: no item and no milestone, a milestone that is not open, several with no item, only items that cannot be taken | Works the current milestone, naming the step it did not act on and why |

⛔ **No row asks.** A step naming an item or a milestone later than the current one, whose claim
[§ 10](13-s10-branch-model.md#an-earlier-version-with-no-branch-and-the-start-it-stops) would stop
over an earlier version with no branch, is read as the last row.

⛔ **The start never writes the plan.** Its report shows the plan with its date and the command that
retires it, and retiring it is the person's word, given when they choose.
