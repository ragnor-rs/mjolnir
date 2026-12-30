## The stage between a deploy and a release

[`schema.md §
41`](../../plugins/mjolnir/config/schema/44-s41-what-a-deployed-item-is-judged-against.md#41-what-a-deployed-item-is-judged-against-and-the-readings-a-person-is-handed)
is the facet for this stage, and [`schema.md § 41 → Its own
role`](../../plugins/mjolnir/config/schema/44-s41-what-a-deployed-item-is-judged-against.md#its-own-role-and-the-two-grounds-that-rule-it-apart-from-the-reviewing-one)
is the ruling that separates it from the reviewing one. Its basis is weaker than its siblings': its
keys rest on reasoning and on no project's own carrier for the stage.

Kept as a runbook outside every tree, the stage is a document nothing loads and no gate reads, free
to disagree with whatever the loop actually does. And a run against a deployed target can have a
tier that has to be **held** rather than run — a form submission there would reach real recipients.
That reading is a **precondition** and not a verdict, which is why the facet makes a skip name
itself rather than fold into a pass.

So each key answers a question the surface's other sections leave open — [`schema.md §
41`](../../plugins/mjolnir/config/schema/44-s41-what-a-deployed-item-is-judged-against.md#41-what-a-deployed-item-is-judged-against-and-the-readings-a-person-is-handed)
states all four, and [`schema.md § 41 → The four
buckets`](../../plugins/mjolnir/config/schema/44-s41-what-a-deployed-item-is-judged-against.md#what-the-criteria-are-read-from-and-the-four-buckets-one-falls-in)
states what each criterion they are read for owes the record:

| the key | what another section states, and what it does not answer |
|---|---|
| `verify.identity` | [`schema.md § 33`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes) states what a target **is** and what reaching it invokes. It states nothing about reading what a target is **serving**, which a judgement is about: the facet keys a command per target and holds the keys to that list |
| `verify.baseline` | [`§ 31`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all) states what a tier needs before it can run. The before-and-after comparison is not a tier by that section's own test — it selects no set of cases — so its two inputs have no place there |
| `verify.breakpoints` | Surface by the test that admits a facet at all: a **shared role** reads it to decide what to hand over. A project-local list would leave the one question a person is asked keyed on a value no role could reach |
| `verify.browser` | No other key says what instrument takes a screenshot on a target or how it gets past the target's gate. A session with no browser tool on a gated target otherwise improvises one, and finds by trial which credentials the gate takes, which hostname is an allowed origin and what a full-page capture leaves out. Each is a fact about the target, so the key states the instrument, the origin and the allowed-origins command once, and names the gate's credential variable rather than valuing it ([`schema.md § 41 → `browser``](../../plugins/mjolnir/config/schema/44-s41-what-a-deployed-item-is-judged-against.md#browser-and-how-a-screenshot-reaches-a-gated-target)) |
| `verify.smoke` | What shows that a deployed target works at all, outside every item's own criteria. It is stated for each target, because a test that is safe on one can write to another. Neither other smoke test answers it: a suite's `smoke_scenarios` ([`§ 31`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#how-many-scenarios-run-by-how-much-the-change-can-break)) run on a change, and the smoke tier of [`§ 56`](../../plugins/mjolnir/config/schema/59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases) runs at the head of a release |
| `verify.rounds` | How often a check and fix of a deploy goes round before it asks ([`§ 63`](../../plugins/mjolnir/config/schema/70-s63-the-check-and-fix-of-a-deploy.md#how-many-rounds-and-the-question-at-the-limit)). `goal.budget` bounds the returns of one item's work before its merge, and a round spends a merge and a deploy, so one number would not fit both |

### The round, and which of its facts are keys

[`§ 63`](../../plugins/mjolnir/config/schema/70-s63-the-check-and-fix-of-a-deploy.md#63-the-check-and-fix-of-a-deploy-repeated-until-no-defect-is-left)'s role states no facet. It reads the targets of
[`§ 33`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes)
and the [two keys](../../plugins/mjolnir/config/schema/44-s41-what-a-deployed-item-is-judged-against.md#smoke-and-rounds-and-what-a-check-of-a-deploy-reads) above, since what a target is and what is judged on it are already stated there.
Which items a target serves is asked of the target's own batch command, under a purpose of its own:
a second command for the same question could disagree with the first. A project whose command knows
no such purpose has the run stop and name it.

### The two wrong readings of a deployed commit, and why neither is a key

Both are refused by the mechanism rather than by a setting —
[`schema.md § 41 → `identity``](../../plugins/mjolnir/config/schema/44-s41-what-a-deployed-item-is-judged-against.md#identity-and-the-two-readings-of-a-deployed-commit-that-are-wrong).
The facet states one command per target and the role has nowhere else to read from:

| the reading | why it is wrong |
|---|---|
| an artefact's digest | a reproducible build yields the same artefact from a different commit, so an identical digest is **no evidence** that a deploy is current |
| the integration branch | it runs ahead of every target routinely, so a reading taken off it accepts code nobody deployed |
| an earlier note | two notes written the same afternoon can disagree, which is why the command is run in the pass rather than read out of a record |

### Why the accepting role has no writer it can ask as

An accepting role asking as the status's own writer is not a way through. [`§
4.2`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer)
closes the set an ask may be made as to the procedure and the deploy, and a configuration can map
the `accepted` status to the person who ordered the work, so:

| the ask | what comes back |
|---|---|
| as the procedure, or the deploy | refused against the configured writer |
| as the configured writer itself | refused **before the configuration is read at all**, as a claim to be somebody |

There is no writer the role could ask as, and the record it produces carries a standing rather than
a status word — [`schema.md § 41 → What the role
records`](../../plugins/mjolnir/config/schema/44-s41-what-a-deployed-item-is-judged-against.md#what-the-role-records-and-what-it-may-not-record).
The suite beside the carrier asserts both arms and the green side with them — a role the procedure
does write is not refused — so the refusals are about this role rather than about every move being
barred.
