## 43. The person's go on the approach, before the first edit

```yaml
approach_ask:
  asked: never | before_first_edit # default: never
```

Some projects treat the approach to an item as part of what the person signs off, not only the
merge: the item is a contract the owner validated, and work written against a misreading of it is
work the owner would have refused before it was written. Under the default the implementing leg
writes as soon as the starting role enters it, and § 42's `on_finding: stop` holds only when the
work reads as built, partly built or unestablished. It never holds when the work reads as absent,
which is the usual case. This facet lets a project make the approach the person's act, which is
the test [§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask) puts every ask to.

This is a facet and no further leg of [§ The loop](03-the-loop.md#the-loop), for § 42's reason. No `carriers` key
answers for it and no role enters it. It is a step inside the implementing role, whose own file says
where it falls: last in [§ 47](50-s47-an-items-research-and-the-read-only.md#the-design-stage-and-its-order)'s design stage, after the
implementation plan and the test plan are kept, and before any edit.

⛔ **`never` is the default, and under it nothing is asked.** The loop is then exactly the loop the
rest of this surface states, and no reply mentions an ask.

### The ask, and what it carries

Under `before_first_edit` the implementing leg puts **one question** to the person, once per item
and again only where the plan it puts changes: approve this approach, or decline it. It is a design
question offering one proposal, and its decline is the option rejecting it, worded as one, by
[§ The loop](03-the-loop.md#a-design-question-carries-an-option-rejecting-every-proposal-and-a-closed-question-none);
the record still takes `approved` or `declined` and nothing else. Unlike every other rejection, the
decline starts no further round: its description says it ends the pass, by the record table below,
and carries no off-machine note. The question carries what the person needs to judge it, and
nothing they do not:

| field | what it carries |
|---|---|
| `item` | the item, by identifier |
| `reading` | the item as the role read it: its outcome, in the role's words |
| `condition` and `bullets` | the acceptance condition, bullet by bullet as the item states it, or the item's outcome as one bullet where it states none ([§ 4.4](07-s4-work-item-facets.md#44-template)) |
| `plan` | the implementation plan [§ 47](50-s47-an-items-research-and-the-read-only.md#47-an-items-research-and-the-read-only-workers-it-may-be-handed-to) keeps for the item, step by step: what is written, and where. ⛔ The kept plan whole, line for line and in its order: a plan composed for the ask, or a part of the kept one, is refused |

⛔ **An ask that carries its own answer is refused.** The ask is the question. The answer is the
person's, and it is written separately once they give it.

### The record, and what the leg reads before it writes

The answer is **recorded on the item**, as a comment through [§ 3](06-s3-tracker-port.md#3-tracker-port)'s `comment`,
and read back through `read_comments` before the first edit. It goes on the item because no change
exists yet for a record to live on, and a record kept in a reply is one the next pass cannot read.

| what the item says | what the leg does |
|---|---|
| the latest record is `approved` | writes |
| the latest record is `declined` | ⛔ makes no edit and ends the pass. The claim and the tree stay where they are, and the reply says so |
| no record | ⛔ makes no edit: the ask has not been answered |
| a record edited after it was written, or comments that could not be read | ⛔ makes no edit, and reports the record as **unread**: neither is the answer as it was given |

The latest record governs, so a person who declined and was asked again after the plan changed can
approve the second plan. ⛔ A record is bound to the kept plan it answered, by a digest of its steps:
an approval read against a plan changed since does not let the leg write, and the changed plan is
asked about again, while a return over the same plan asks nothing. A comment that does not open with
the carrier's marker is never read as a
record, whatever it says.

⛔ **A record answered by the route itself is refused, and nothing is written.** The go is the
person's. A run that cannot reach a person — an unattended one, where nobody receives the
question — states the setting as unanswerable and **stops**, rather than approving its own approach.
Which mode a session runs in is not a project's fact
([§ 21](24-s21-a-command-that-could-open-a-session-on-a.md#21-a-command-that-could-open-a-session-on-a-live-machine) states the same about its own
guard), so no key here turns an unattended mode into an answer.

A tracker that cannot write or read a comment cannot keep the record. The leg then stops before its
first edit with the operation named, by the fourth row above, and never proceeds on the ask having
been put.

### What the carrier holds, and what it never decides

`plugins/mjolnir/scripts/approach.py` is the one carrier. `decide` says whether the project asks.
`check --file --item` holds an ask to the shape above and its plan to the one § 47 keeps for the
item. `record` binds the answer to that plan, and `read` reads it against the plan kept now.
`record` writes an answer onto the item and refuses
one the route gave itself. `read` reads the latest record back and exits zero only on an approval.
The carrier never decides the approach and never answers the ask: what the plan is belongs to the
role, and whether it is approved belongs to the person.
