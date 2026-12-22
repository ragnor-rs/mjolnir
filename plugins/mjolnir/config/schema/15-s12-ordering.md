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
answer. The same answer covers a command that failed: an ordering that could not be read is reported
as unread, per [§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish).

**Why a command and not an operation on the port.** § 3's operations are a closed set of things
every tracker is asked for, and this is a fact about a tracker on one project and about a document
on another — the ordering measured here lives outside every tracker and every tree.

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

⛔ **A start with nothing named reads the recorded plan before it reads the ordering**, through the
same reading the restoring role uses. A tree whose branch has no plan reads the main checkout's, as
§ 24 states. It is procedure with no key. ⛔ Before any of it, named item or none, a session that
already holds an unfinished item is declined, by
[§ 10](13-s10-branch-model.md#an-item-in-flight-in-the-session-and-the-start-it-stops). Four cases
follow, and every one is settled before the readiness gate, so a start that stops at any of them
leaves no ref, no assignee and no tree:

| Case | What the start does |
|---|---|
| An item is named on the invocation | Takes that item. Naming it already chose it, so the plan is not read against it |
| No plan is recorded, a retired one counting as none, or the plan is spent | Proceeds on the ordering exactly as above, and its reply says in one line that no plan is recorded, or names the spent plan with its date and branch and each item with its status |
| The plan could not be read | Reports it unread and asks for an item by its identifier. ⛔ It is never read as *no plan*: the start cannot tell whether the ordering's choice agrees with a plan it could not read. A skills root git places no repository at is this case, since whether a plan is recorded there could not be asked |
| A plan is recorded | Reads the ordering after it and drops every candidate whose claim is not free, naming each with the ref that holds it. Where the plan's current step names a grouping value, takes the first free candidate in that value without a question, asking first whether the plan stands where a change landed since it, and with none asks inside that value. Otherwise shows the plan, when the person stated it, and the free candidates, then puts one question before any claim. An ordering that could not be read is named, and the question offers no candidate of it |

⛔ **A claimed candidate is never offered or taken.** Its claim is read as step 4 of the start
reads it, held meaning taken and not landed. A claim that could not be read drops the candidate as
unread, never as free. Measured on 2026-12-15 (#713): it offered an item claimed an hour earlier.

The plan's **current step** is the first step that names an item the ordering offers, claimed or
not, or a value of the ordering record's grouping (§ 40): its `sequence` under `order: stated`, the
tracker's open values otherwise, each matched as a whole word. ⛔ **A step whose named items are all
done is finished and passed over**, where it names no grouping value. Done is the item standing at
the terminal role (§ 4.2), read through the port and never by a status word, so a project whose last
status is named otherwise reads the same. A step with any item not done, or not read, is not
finished. ⛔ **A step naming one grouping value and no item is finished once § 3's
`read_grouping_released` reads that value released**, whatever the record's order; a value read not
released, or unread, leaves it current. The question names a finished step done: its items with
their statuses, or its value with the reading. A step naming items and a value keeps the item
reading. ⛔ **A plan whose every step naming work is finished is spent**, and a spent plan is
read as no plan by the rule and through the one function [§ 24](27-s24-session-restore--the-readings-a-pass-is.md#the-plan-a-person-stated-for-the-next-session)
states, a step naming no work after the last finished one keeping it current. ⛔ **A current step
naming one grouping value and no item has already answered which work where the plan was stated
after the latest landing where that value's work lands**, as § 24 defines it, so the start asks
nothing. Where a change landed since, or either time is unread, it first asks whether the plan
still stands, offering that item, retiring the plan, or an item the person names (#770: a plan 57
landings old chose the work). It takes
the first free candidate the tracker places short of terminal in that value and the readiness list
below admits, quotes the step in its reply, and tries the next such candidate where the gate stops
one. An item a `carrier_routes` entry matches (§ 7), on a label or on the type read off the item, is
not the loop's work, and neither is one the list stops: each is named and never taken this way. An
item kept for the person's own hands is routed to the person (§ 7 → An item routed to the person)
or held by a label the list stops on. A step naming two values has not chosen between them. ⛔ With
no such candidate left, the question is put **confined to that value**: it names each open item of
the value with what keeps it from being taken (its claim's ref, its route, the stop the list
reads), and its only answers are an item the person names, other work the plan names, and retiring
the plan. No item of another value is offered, so a later value in § 40's `sequence`, the next
milestone, is reached only by the person's word: naming its work, or retiring the plan, after which
the start reads the ordering and may be led to a later value. This was measured on 2026-12-18
(#763): the question offered the next milestone's first item while the plan's step was still the
current one.

⛔ **Otherwise whether the ordering's first candidate serves the plan is the person's call, and the
start does not make it.** The plan is the person's words, and deciding that a step such as *finish
the upkeep* is or is not served by a given item is a judgement about those words. So the question
offers these answers: take the item a step of the plan names, take the ordering's first candidate,
take an item the person names, do other work the plan names, in which case nothing is claimed, or
retire the plan. Where the plan's item is the ordering's first candidate the first two are one
answer. ⛔ **The question carries at most four options**, the most the harness's question tool takes
beside its own free-text answer. Where all five answers apply, *Take an item the person names* is
the one left to the free-text answer, and the question says that an item is taken by typing its
identifier there. Retiring is always a listed option.
⛔ **The ordering's first candidate is the first one the readiness list admits**, read through the
same walk the restoring role's opening takes, not the ordering's raw first line. Each candidate
passed over on the way is named with what stopped it. The plan's item is read against the same
list: one the list would stop is offered, not recommended, with what stops it. A candidate whose
standing could not be read, or where no list could be read at all, is offered saying it was not
gated and why, and a plan item recommended that way reads as unchecked.
⛔ Every candidate the question offers, every item it names and every step of the plan it shows
names its work by number and title, or says the title is unread, by § 8: the person chooses from
this question.

⛔ **Retiring the plan claims nothing and is the person's word.** The start runs the command the
answer carries, which retires the plan where it was recorded
([§ 24](27-s24-session-restore--the-readings-a-pass-is.md#the-plan-a-person-stated-for-the-next-session)),
and reads the plan again, so it goes on as if that plan were not recorded. A plan naming neither an
item nor a grouping value is finished by no reading, so where the grouping's values were read the
question says in one line that the plan stays until the person retires or replaces it. Where they
went unread the line is not shown: a step may name one.

The plan's item is the first identifier a step names that the ordering offers, and it is the
recommended answer. A step's text can name what is no takeable item: a change, an item blocked or
closed, a token that only looks like a key. The ordering is what lists the takeable items, so an
identifier it does not offer is named in the report and never recommended. Where the ordering could
not be read there is nothing to check against: the first identifier named is recommended and said to
be unchecked. ⛔ **A done item is never offered to claim, whatever the ordering's state.** A stop
the gate reads can be lifted or overridden by a person; a done item has no work left to claim. The
plan's item is the first one named that is not done, and where every item the plan names is done,
the question offers no claim for the plan and says which step is done, naming each item and its
status. This was measured on 2026-12-16 (#745): with the ordering unread, the question's first
answer offered an item already in `Done`.

⛔ **An item the question offered and the person accepted is the start's own pick, and a refusal on
it falls through.** Accepting an offered answer names no item: the person took the start's choice,
so a refused take has nothing for them to settle. Such an item enters the gate and the claim
auto-picked, and every later stop reads it as one off the ordering: a refused take, a readiness stop
or a taken claim moves to the next candidate with no question, the reply naming each one skipped
with why, and a finding that its work is already built stops it as it stops any auto-picked item
(§ 42). The next candidate is the ordering's next free one, inside the plan's value where its step
names one, and never the plan question again. With no ordering read, it is the next open item of the
current grouping value — the one the plan's step names, else the first not read released, read in
the ordering record's grouping, the project's only one, or the one grouping whose tracker marks a
value current — that no route takes and whose claim is free, the person's own items first as a
claim would read them (§ 27), read through the port. The start asks for an item by its identifier
only once none of them is claimable. An item the person types in, under *Take an item the person
names* or as the question's free-text answer, stays named, and a refusal on it stops and asks. This
was measured on 2026-12-18 (#771): the person accepted the plan's next item, a sibling session
claimed it in the same second, and the start asked whether to retry, then asked for an item by
number because the project keeps no ordering.
