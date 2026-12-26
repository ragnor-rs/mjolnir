## The one role whose subject is several projects

A role that builds a client's invoice for a period takes that period's hours and deliverables and
renders them with every value checked, and it can cover more than one client — so it reads other
projects' outputs. It is the only role here with that shape. Its deliverables half is carried as the
billing role's second item shape, whose lines are the hours breakdown's, by
[`schema.md § 37 → The two item shapes`](../../plugins/mjolnir/config/schema/40-s37-the-projects-a-billing-period-is.md#the-two-item-shapes-and-where-a-deliverable-line-comes-from).

### Why it reads as not belonging, which is the position that had to be overridden

Every other role narrows to one project, and the narrowing is how the surface is organised:

| what a role reads | what scopes it |
|---|---|
| the code root, the tracker, the host | § 1's skills root, resolved in the directory the role was invoked in |
| the evidence a day is measured from | the same root, and the day log states outright that this project's evidence is the **only** input |
| the audience each artifact is written for | § 8's per-artifact triple, stated by that project |

The local answer is strong: an invoice is easily one project's skill that happens to aggregate, and
leaving it there asks no project for a key and keeps a rate and a client's name out of the
repository.

What overrides it is the role list, at
[`schema.md § The loop`](../../plugins/mjolnir/config/schema/03-the-loop.md#the-loop) and read as [`schema.md
§ 36`](../../plugins/mjolnir/config/schema/39-s36-a-skill-that-is-no-leg-of-the-loop-and.md#36-a-skill-that-is-no-leg-of-the-loop-and-why-none-is-carried-here)
reads it. The role was already named apart on it, and the list is what admits a skill; leaving this
one out would reopen both rulings. A utility that read two projects would still be refused; this
role is admitted because the route needs a leg there, not for how many projects it reads.

### What made the extraction possible, measured rather than assumed

The seam is a port — [`schema.md
§ 26`](../../plugins/mjolnir/config/schema/29-s26-the-day-logs-destination-port.md#26-the-day-logs-destination-port), and the operation
list at [`schema.md § 26 → The destination's
operations`](../../plugins/mjolnir/config/schema/29-s26-the-day-logs-destination-port.md#the-destinations-operations-and-what-each-absence-does).
Without it a cross-project consumer would compose a directory per project and read files out of it,
a second resolver of somebody else's configuration:

| what the consumer needs | what answers it | what it would have been without the port |
|---|---|---|
| a period's hours, per project | `read_hours` against that project's own configuration | a directory joined onto a root, and a filename convention between two roles |
| which day each figure came from | the operation's own per-day answer | a sum, with nothing behind any figure |
| that a day could not be read | named in the answer, apart from the hours | indistinguishable from a day nobody worked |

The per-day answer, ruled so that a consumer can tell a short period from a partly read one, is
what the traceability rests on: a line item naming a root and a day names the entry and the run
that wrote it, the grain being one entry per day per project — so no provenance field is added to
an entry.

### The two values that may not enter the toolkit, and the mark that was already there

A rate and a client's identity are held by [`schema.md § 37 → The
rate`](../../plugins/mjolnir/config/schema/40-s37-the-projects-a-billing-period-is.md#the-rate-and-what-this-surface-holds-about-a-client),
resolved through [`schema.md
§ 28`](../../plugins/mjolnir/config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold).
The destination port states that hours, rates and a client's identity reach no key of it; the one
key it marks is the spreadsheet kind's identifier, which names a store and is none of those.

| the value | where it is stated | where the value lives |
|---|---|---|
| which projects a period spans | `billing.projects`, in the tracked file | the same file — a path is not a client |
| the rate per client, and the client's conversion and line format | `billing.rates`, marked `# private` | the untracked file § 28 points at |
| which client a period is for | **nowhere.** No key names one | the invocation |

No role reads the client to decide what to do next, so it is told rather than configured.

### What a marked value costs the role that needs it, measured on this one

The second row above is unreadable by the role it exists for, which is the mark working —
[`schema.md
§ 28`](../../plugins/mjolnir/config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold): the
reader's report replaces such a value with a marker. A run against a project whose `private.keys`
names `billing.rates` printed `rates: "<private: private.source>"`, while `Config.billing` over the
same project resolved the real mapping. A role that reads the key and may not parse the file has no
route to a rate.

So the value is read inside a process, per [`schema.md § 28 → The
pointer`](../../plugins/mjolnir/config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold): a
role that needs one names the key and runs the carrier that resolves it.
[`day_log.py`](../../plugins/mjolnir/scripts/day_log.py) reads `day_log.attribute_to` that way, and
[`billing.py`](../../plugins/mjolnir/scripts/billing.py) reads the rate that way, with outputs whose
difference is its contract:

| what it emits | what it carries | why there |
|---|---|---|
| its own standard output, which the role reads | the period's unpriced half — roots, days, hours, what could not be read | a role's output is a session transcript, which § 28's values may not reach |
| the artifact, at the destination the invocation names | the rate, the money, and the client | the one output a rate is owed to, being what whoever pays reads |
| each root's own answer, where `--answers-dir` names | that root's port answer, one file per root | § 11's ingestion step is run **per root**, and one pass over the concatenation reports one verdict for every store |

The carrier reads another project's store, so it runs the ingestion step and stops on a directive
found in one; a pass running it afterwards would examine a period whose artifact was already
written.

### The row the port cannot answer, found by running the chain

Each root's answer is stated at [`schema.md § 37 → What the list
names`](../../plugins/mjolnir/config/schema/40-s37-the-projects-a-billing-period-is.md#what-the-list-names-and-what-resolves-each-entry).
Each arm below was driven against what its row describes. Only the second is § 26's stated
fallback; the first is § 1's reader refusing and the third is a capability working and its call
failing:

| the root | what asking its store for a period returned |
|---|---|
| no configuration under it | the reader refuses, naming the file it looked for |
| `destination.kind: none` | `performed: false`, carrying § 26's stated fallback — the consumer has no answer and stops |
| an address occupied by something that is not a store | `failed: true`, naming the address — the capability working and the call failing |
| a store nobody has written to yet | **performed**, with nothing in it — which is the answer, and must not stop the period |

The empty store is the green side, and the unreachable one cannot be collapsed into it — [`schema.md
§ 26 → The destination's
operations`](../../plugins/mjolnir/config/schema/29-s26-the-day-logs-destination-port.md#the-destinations-operations-and-what-each-absence-does),
which separates a failed call from an empty answer. Each row is named by its subject, never by its
position, since an ordinal breaks silently when a row is added.

A project mapping no `day_log` carrier still answers: § 26's `kind` defaults to `file`, so it
addresses a store, and asking it comes back performed with nothing in it — indistinguishable from
the store nobody has written to. So the carrier is read from § 7's block before the store is asked.

`rates` is the first `# private` key whose shape is a **mapping** — [`schema.md
§ 28`](../../plugins/mjolnir/config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold),
[`schema.md § The file itself`](../../plugins/mjolnir/config/schema/02-the-file-itself.md#the-file-itself). The setup
role's router reads a bare value, a list and a mapping, both halves of each entry, because a
client's name is as much the value as the rate beside it.
