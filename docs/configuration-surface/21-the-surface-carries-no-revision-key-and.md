## The surface carries no revision key, and the markers do its job

What the surface states is at
[`schema.md § The file itself`](../../plugins/mjolnir/config/schema/02-the-file-itself.md#the-file-itself):
the key `version` is retired, a configuration still declaring it is refused, and a retirement is
marked `# retired:`. This section carries the reasons.

A revision key would separate a facet a project left out by decision from one that did not exist
when its configuration was written. The markers beside the keys answer that, because every change
that makes an older configuration unreadable is a refusal with the key named:

| What a change to the surface does | How a configuration already written meets it |
|---|---|
| adds a required key, such as § 10's branch model, § 11's `context.artifacts.carrier` or § 12's `ordering.carrier` | refused for the key marked `# required` |
| adds a key that depends on a value the configuration already declares, such as the keys a tracker `kind` requires, or `tree_dir` under `kind: worktree` | refused for the key marked `# required_when`, though its block was complete before |
| adds a required key whose empty value is a *decision*, such as `done` or `environment.inherits` | refused until the project writes the decision, `[]` included |
| adds a required key that has an absent case, such as § 4.5's `work_item.due_date.carrier` | refused until the project states the carrier, with its `absent_reason` where there is none |
| retires a key | refused for still carrying it, by the `# retired:` marker |
| makes a key required by a **rule of the reader**, as § 4.8 does for `work_item.grouping.carrier`, the key whose absence is refused differing between the facet's two forms | refused with that key named. ⚠️ No marker carries this requiredness, which is why § 1's obligation names both routes |

A revision that moved on every required key would also go stale inside one branch, since keys arrive
there by merges from `main`.

Absorbing a new key with a default is not available for every key. `host.landing.method` has no
default by design, since one would pick a merge method for every project that did not notice the
key. `done` and `environment.inherits` are facets whose `[]` the surface states is a decision and
*not* an unset key, so a default there would manufacture the very decision those facets refuse to
infer.

So requiredness is marked beside the key, a legitimately unset key carries no marker, and every
facet with a real absent case carries a `carrier` whose `absent_reason` is the decision written
down. A configuration states its decision or is refused with the key named, answered where the key
is declared.

What having no revision gives up is stated on the surface beside the retirement. The remedy an
adopter faces is the same act in every row above, so what is lost is a diagnostic rather than a
behaviour: a configuration written before a key existed is told *which* keys are missing and never
*that they are new*.

The retirement is held in both directions. The reader refuses a retired key, and its self-test
asserts both that the surface declares no such key and that a configuration still carrying one is
refused. Generated from the reader's own list alone, those assertions would go with an entry: with
the `version` entry removed the suite would stay green on every assertion and the reader would
accept `version: 1`. So the marker the surface declares is read against the reader's own list in
both directions, and a third arm catches a derivation replaced with a constant: it strips the
clauses out of the surface and asserts that the comparison notices.

The marker is a token, not prose. A grammar matching a backticked key followed by *is retired* reads
`host.repo`, a live required key, out of a sentence stating it is retired in no sense. A negation is
invisible to a grammar of that shape, and prose is where negations live, so a machine-read fact
belongs in a clause with the prose beside it saying why.
