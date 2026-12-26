## The revision key never moved, and the markers took its job

What the surface now states is at
[`schema.md § The file itself`](../../plugins/mjolnir/config/schema/02-the-file-itself.md#the-file-itself): the key is
retired, a configuration still declaring it is refused, and a retirement is marked `# retired:`.
This section carries the measurement behind it.

`version` was in every configuration from the first commit that carried one (`6410f34`); the
surface named it only at `9451882`, where the single-source gate found a key every adopter writes
that the surface did not declare. Nothing read it, and it never moved through a run of changes that
each made an older configuration unreadable:

| Change | What it did to a configuration already written | `version` |
|---|---|---|
| `f40785e` — § 10, the branch model | added three required keys | stayed `1` |
| `1b11c52` (#83) — `roots.skills` retired | **refuses** any configuration still carrying the key | stayed `1` |
| `31e50d4` (#92) — § 11, the session's context | added a required `context.artifacts.carrier` | stayed `1` |
| `7f962c9` (#125) — § 12, the ordering, and `branch_model.tree_dir` | added a required `ordering.carrier`, and a `tree_dir` required under `kind: worktree` — so a configuration that already cut trees is **refused** | stayed `1` |
| `1a3789a` (#132) — § 2, how a pull request lands | added `host.landing.method` and `host.landing.delete_branch`, required with no marked default | stayed `1` |
| `8461104` (#133) — § 13, what counts as done | added a required `done` with no default, `[]` legitimate — a *decision* the refusal cannot tell from the absence | stayed `1` |
| `dbf4ef1` (#142) — § 14, what the shell inherits | added a required `environment.inherits`, `[]` again a decision rather than an omission | stayed `1` |
| `b9e8fd7` (#147) — § 4.5, the date the gating role owns | added a required `work_item.due_date.carrier`, absent-capable, so a configuration written before it is refused with the key named and states its decision through `absent_reason` | stayed `1` |
| `9bfa447` (#145) — § 3, the keys a tracker kind requires | added `# required_when`, so a tracker block that was complete before it is **refused** for keys that depend on a `kind` the configuration already declared | stayed `1` |
| § 4.8, the grouping above a work item | required `work_item.grouping.carrier` by a **rule of the reader** rather than by a marker, the key whose absence is refused differing between the facet's two forms — so every configuration written before it is **refused**, this repository's included until it stated the absent case. ⚠️ The first row whose requiredness no marker carries, which is why § 1's obligation names both routes | no key to move: the revision was already retired (ruling 12) |

A revision that moved on every required key would have been stale twice over inside the branch
that introduced the rule, since rows arrived there by merges from `main`.

Classified against the ruling, every row reads the same way: the key would not have moved. Each is a
configuration refused with the key named, which the marker beside that key already does.
`host.landing.method`, `done` and `environment.inherits` are why absorbing a new key with a default
was not available: the first has no default by design, since one would pick a merge method for every
project that did not notice the key, and the other two are facets whose `[]` the surface states is a
decision and *not* an unset key — so a default there would manufacture the very decision those
facets refuse to infer.

What settled it is `e62a1d9` (#137), which moved requiredness onto the surface and deleted the
reader's own list of it. Requiredness is marked beside the key, a legitimately unset key
carries no marker, and every facet with a real absent case carries a `carrier` whose
`absent_reason` is the decision written down. A configuration states its decision or is refused
with the key named — which is what the revision was introduced to separate, answered where the key
is declared.

What the retirement gives up is stated on the surface beside it, and the measurement behind that is
this table: on every row the remedy an adopter faces is the same act, so what is lost is a
diagnostic during a phase of rapid surface change rather than a behaviour. A configuration written
months earlier is told *which* keys are missing and never *that they are new*.

The retirement is held in both directions. The reader refuses a retired key, and its self-test
asserts both that the surface declares no such key and that a configuration still carrying one is
refused. Generated from the reader's own list alone, those assertions went with an entry: with the
`version` entry removed the suite stayed green on every assertion and the reader accepted
`version: 1` again — the defect the retired `REQUIRED` table demonstrated. The marker the surface
declares is read against the reader's own list in both directions, and a third arm catches a
derivation replaced with a constant, which left both green until a plant stripped the clauses out
of the surface and asserted the comparison notices.

The marker is a token, not prose. A grammar matching a backticked key followed by *is retired* read
`host.repo`, a live required key, out of a sentence stating it is retired in no sense. A negation
is invisible to a grammar of that shape, and prose is where negations live, so a machine-read fact
belongs in a clause with the prose beside it saying why.
