# Start: a start with nothing named, step 2

One command answers which of the cases
[`§ 12 → A start with nothing named`](../../../config/schema/15-s12-ordering.md#a-start-with-nothing-named-and-the-plan-the-person-stated)
states this is:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/plan_first.py" read --root <skills-root>
```

| Exit | Row of that table | What this step does |
|---|---|---|
| 0 | no plan, a spent one, or a current step naming one grouping value | the bullets below, with its printed line; `take`, where set, is the pick, the step quoted; then `takeable` as the gate stops each; then `question`, put and answered as the exit 3 row says, an answer's `records` run first |
| 3 | a plan recorded | puts the `question` as printed, lines and titles kept (§ 8), through the question tool; the reply, never the question, carries its report and each candidate passed over; an answer's `records` runs first, filled with when and how the person answered, then this step again; the answer's item enters step 3 as its option's `enters` says: `auto-picked` — an item the question offered — reads every later stop as an auto-picked item does, its next candidate the next of the option's `then` and never the question again, and asks for an item by its identifier only once `then` is spent; `named` — an item the person typed in, under its option or as the free-text answer (`typed_enters`) — stops and asks on a refusal; typed words that drop the plan are the answer retiring it, its `records` run with them |
| 4 | the plan unread | asks for an item by its identifier |
| any other exit | none: the carrier failed | a stop, reported as it printed it |

Where no plan is recorded, take the next item the project's ordering makes available.
[`§ 12`](../../../config/schema/15-s12-ordering.md#12-ordering) states where that comes from and
what its output is: a command the project configures, run from the skills root, printing the
takeable items most takeable first, one identifier per line.

- **Read the ordering; never re-derive it** — not from tiers, relations or backlog position. A
  second derivation is a second answer to a question the project has already answered.
- The first candidate in that order whose claim is free (step 4) is the item. A candidate whose
  claim is taken is skipped and **named in the reply**. A free one held for a figure its landed
  change has to move is read by [`held-reading.md`](held-reading.md) first, and passed over where
  too few sessions have run.
- **Where the ordering is absent, say so and ask for an item by number.** § 12 makes that an
  answer rather than a stop, never a silent fallback to whatever the tracker listed first —
  [`§ 2`](../../../config/schema/05-s2-code-host.md#2-code-host)'s rule that absence of signal is
  not an answer. So for a failed command: an ordering that could not be read is reported as unread.
