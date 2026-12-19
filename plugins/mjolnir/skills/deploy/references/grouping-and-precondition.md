# Deploy: the grouping and the precondition, step 4a

**And where the entry names a grouping, the publishing set is read here too** — the set
[`§ 33 → Publishing a grouping`](../../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target)
narrows the advance to and holds the precondition over:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" \
  --in-grouping "<the entry's grouping>" --argument "<the grouping's own value>"
```

- ⛔ **The grouping's own value arrives on this role's invocation, and never by a guess** —
  under either value of
  [`§ 4.8`](../../../config/schema/07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)'s `current`,
  because the read that key's other arm describes is performed by nothing
  ([`§ 33`](../../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target)
  states that limit). So an invocation that named a grouping and no value is a **stop asking for the
  value**, with the options where the project's own records name them — and the port refuses it
  against that key, not against an argument list, which is the message to report.
- **A grouping that could not be read is reported unread, never as holding nothing.** § 3's
  fallback for the operation says what happens instead; an unread set and an empty set are the
  same list, so the reply says which it was.
- **What the answer names under `off_board` and `outside` goes in the reply**, by
  [`§ 4.8`](../../../config/schema/07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into).
- **An item in the batch the grouping does not hold is named and not advanced**, and an item the
  grouping holds that the batch never named is named too: the batch stays the only source of
  candidates, and the grouping is what narrows them.

**And the precondition, where the entry states one** — ⛔ **read before step 5's go**:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" \
  --short-of "<the entry's requires_role>" --in-grouping "<the entry's grouping>" \
  --excluding-for "<the entry's name>"
```

- **What the target's `excludes` leaves out comes back under `excluded`, each item with the label
  or type that left it out**, and the bar read none of them — the rule is
  [`§ 33`](../../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target)'s.
  `batch.py run` leaves the same items out of every set it hands, so none of them is advanced
  either; the reply names every one as left out.
- **Where the entry names no grouping the same question is asked over what the batch's
  `precondition` run carried** — `--short-of <role> --argument <each identifier>`, which is § 33's
  other arm. ⚠️ **Never over the `advance` run's**: that run is handed items the bar may already
  have passed, which is the precondition that holds nothing.
- ⛔ **Anything short holds the whole target and nothing is invoked.** The reply names **every** such
  item with the role it stands in, never the first, and the remedy is not this role's: § 4.2
  maps that role to a status somebody else writes, so the stop is reported and the deploy ends.
- **An item the answer could not place is a stop too**, by
  [`§ 11`](../../../config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish).
- **A target stating `requires_role: none` has no precondition and this reads nothing**, which is a
  stated configuration, not a check that passed.

**What step 10's reply reports from this:**

- **the grouping this target was scoped to, and whether it was read** — never its length alone;
  the value it was read at, and where that value came from (the tracker's own mark, or this role's
  invocation);
- **the precondition, where the entry states one** — the role required, and **every item short of
  it with the role it stands in**, plus every item the answer could not place;
- **every item the target's `excludes` left out**, with the label or type that left it out, as
  neither held against the bar nor advanced — or, where the backlog went unread, that nothing it
  would leave out could be found.
