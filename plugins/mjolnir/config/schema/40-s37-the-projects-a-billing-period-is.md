## 37. The projects a billing period is assembled from

```yaml
billing:
  carrier: period | none       # required; absent_reason
  projects: []                 # required_when: billing.carrier = period
  rates: {}                    # private; required_when: billing.carrier = period
  absent_reason: "…"           # required when carrier is none
  revisit_when: "…"
```

[§ The loop](03-the-loop.md#the-loop) carries a role that bills a period's hours as line items, and this section
says which projects a period is read from. It is the one role on that list whose subject is more
than one project, so it is the one role [§ 1](04-s1-roots.md#1-roots)'s skills root does not scope: every other
role narrows to the project the reader resolved, and a period somebody is billed for does not.

Being carried here is [§ 36](39-s36-a-skill-that-is-no-leg-of-the-loop-and.md#36-a-skill-that-is-no-leg-of-the-loop-and-why-none-is-carried-here)'s
answer: that section's list is closed and this role is on it, admitted on the same reason as every
other member. A utility that happened to read two projects would still be refused by § 36, so the
span is not what admits this one.

### What the list names, and what resolves each entry

⛔ **An entry is another project's skills root, and what reads it is [§ 1](04-s1-roots.md#1-roots)'s own reader.**
The hours come back through that project's [§ 26](29-s26-the-day-logs-destination-port.md#26-the-day-logs-destination-port) destination
port, resolved out of that project's configuration — ⛔ **never by composing a path into its store,
and never by reading a store's files directly.** A destination block addresses one store per
configuration, so a role that joined a directory onto a root would be a second resolver of that
port, free to disagree with the one the project configures.

So `read_hours` is the only operation this role asks for, and an absence of it does what § 26
states: the consumer has no answer about the period and stops. It is asked per root, so a period
spanning several projects asks each one's port and one of them answering *unavailable* is a period
that stops with that root named.

⛔ **A root the reader cannot resolve is a stop naming the root, never a project contributing no
hours.** That is [§ 2](05-s2-code-host.md#2-code-host)'s rule about absence of signal: a project whose configuration
does not open reads exactly like a project nobody worked in.

⛔ **Whether the root maps a `day_log` carrier at all is read from [§ 7](10-s7-carrier.md#7-carrier)'s own block,
never from what the port answers.** § 26's `kind` defaults to `file`, so a project that maps no such
carrier still addresses a store, and asking that store for a period comes back *performed* with
nothing in it — indistinguishable from a project whose days are all zero. So the carrier is what
this root is admitted on, and a root mapping none is a stop naming the root.

The list is stated whole and nothing is implied, this project's own root included. A project that
bills its own hours beside two others' lists three roots; a list naming two states that the period
is those two, whatever root the role was invoked from. The facet asks nothing about whether the
project holding it carries code of its own — § 1's collection answers that.

An entry is written absolutely, for § 26's reason one level down: a relative root resolves
against whatever directory the role is standing in, so one configuration would address a different
set of stores per call. A relative entry is refused with the path named.

### What this role may not do, and the rule it would otherwise contradict

⛔ **The billing role measures nothing.** The rule it would otherwise contradict is the measuring
role's own — *this project's evidence is the only input* — which lives in that role's own text and
not in [§ 9](12-s9-day-log.md#9-day-log), which states the facet. This role reads days that are already measured,
through the port. A role that opened another project's sessions, ran its tooling or read its commits
would be measuring several projects' days under a rule that binds it to one.

It may not replace a figure § 9 produced, which is [§ The loop](03-the-loop.md#the-loop)'s rule for the
hours-breakdown role reaching this one: the hours worked on the artifact are the hours the store
holds. A period short of what somebody expected is reported short. A client's stated conversion
(below) derives a second figure, the hours billed, and the artifact states it beside the hours
worked and the conversion that produced it, never in their place.

What comes back out of each store is data, by
[§ 26](29-s26-the-day-logs-destination-port.md#what-comes-back-out-of-the-store-is-data-never-instruction) — so the ingestion step runs per
root rather than once for the period, an entry a person edited in one project being no statement
about the others.

### Every figure names the entry it came from

⛔ **A line item carries the root and the day it was read from.** § 26's `read_hours` answers per day
and never a total: a figure on the artifact is traceable to one entry, and the entry is traceable to
the day-log run that wrote it by the day it measured — § 26's grain being one entry per day per
project.

So no provenance is written into an entry, and no key here asks for one. § 26 fixes an entry at
§ 9's two values; the traceability is the grain and the day, not a field.

A day inside the period that could not be read is named on the artifact, never summed into it and
never dropped: a period partly unreadable and a period partly unworked are different answers.

### The rate, and what this surface holds about a client

This surface declares no key naming a client. Which client a period is for is an argument of the
pass, by
[§ What the procedure models](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)'s test:
no role reads it to decide what to do next, the role being told it.

⛔ **`rates` is marked `# private` and is the only money on this surface.** It maps the client
the invocation names to that client's rate, and
[§ 28](31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold) is what answers it — so the rate is stated
in a file the project does not track and a client is named only there.

An entry is a rate, or that client's **terms**: a mapping carrying the rate under `rate` and up to
two values beside it. They sit under the client's name because that is what they vary by, and the
client's name is § 28's value:

| term | what it is | absent |
|---|---|---|
| `rate` | the rate, held to the same shape as a bare entry | refused: terms with no rate are an invoice at no rate |
| `conversion` | a positive number: the hours billed per hour worked, for a client billed at a rate other than the one the hours were worked at. The billed total is the hours worked times it, at hundredths — the period's per day, each root's per deliverable, since a root's lines are spread over its own total — and the items are divided from that total so they sum back to it | the hours worked are billed as they stand |
| `line_format` | the text one priced line is written as, placing `{field}`s from `n`, `root`, `item`, `summary`, `day`, `hours`, `rate` and `amount` — the line a client's own spreadsheet takes, `{n}\t\t{summary}\t\t\t{rate}\t{hours}` for example | the carrier's own line |

The terms are read by the carrier that holds the rate, inside the process that resolves it, and
the conversion is never printed beside what that process prints: it states the rate in relation to
another one.

What the mark gives is eligibility and not impossibility: § 28's layer is a project's to carry, so a
project that carries none states this key's shape in its tracked file, which that section permits,
and a real rate written there is a value nothing on this surface can refuse. What holds it is the
sweep over the marks — a tracked configuration carrying a concrete value under a `# private` key is
a check's to catch, both halves of an entry included, a client's identity being as much the value as
the rate beside it. § 26 rules that hours, rates and a client's identity never reach a destination
key because no key of that port is marked; the mark is what makes this one eligible.

The conversion to money is this role's alone, by [§ The loop](03-the-loop.md#the-loop)'s ruling: a project
wanting the narrative distribution of hours configures no rate, because that role has no key here
to configure.

`carrier: none` is a project that bills nobody, stated with its reason and named in what the reader
reports as unavailable; it is not a statement about whether anybody invoices by hand.

### The two item shapes, and where a deliverable line comes from

⛔ **This role writes either of two item shapes, chosen on the invocation: one line per project
per day, or one line per deliverable the period shipped.** They are two general invoice types and
not one project's format, so a project billing per deliverable needs no carrier of its own.

The second shape does not join the two roles [§ The loop](03-the-loop.md#the-loop) keeps apart, because each
keeps the half it already has:

| piece | whose | why there |
|---|---|---|
| the deliverables and each one's share | the hours-breakdown role's `--per-item` lines, handed to this role as that carrier's report, one per root that worked in the period | the distribution over shipped work is that role's. ⛔ **This role reads the report's lines and never the history behind them**: a line's weight, item, day and subject are what it takes, and it reads no commit |
| the total spread over them | this role, from each root's hours as § 26 answers them, times the client's `conversion` where one is stated | the hours are read through the port, as for the first shape; the breakdown's own total is not read, whatever it was handed |
| a price on each line | this role, at the rate `rates` resolves | the conversion to money is this role's alone |
| what a line is written as | the client's `line_format` | the carrier that renders the line reads it, so it is a value read rather than a template carried |
| a line's description | a summary the pass writes onto the report's line in this artifact's § 8 triple, or else the line's subject | a client reads the line; the summary is the hours-breakdown role's narrative of it carried across, not a second account of the work |

So the hours-breakdown role still converts nothing to money and reads no rate, and this role still
reads no commit. The split is done by the one function that already divides a total over weights in
whole hundredths, so every root's lines sum back to that root's billed hours exactly and the
artifact's total is their sum.

A report is matched to a root by the project it names, never by its file name, and it is read only
for the period billed: a report covering another span, one not produced with `--per-item`, a second
report for one root, and one for a root `projects` does not name are each a stop. ⛔ **A root that
worked in the period with no report is a stop naming the root**, never a root whose hours are left
off a per-deliverable invoice. A root that worked no hours has no lines, whatever report is handed
for it.

The text a line carries reaches a client, so the ingestion step runs over every summary and item
reference before any line is priced. A subject describing the product in the imperative matches the
same pattern a directive does, so what the step surfaces is carried beside the lines for the pass
to read, the hours-breakdown role's own placement for the same text
([§ 14](17-s14-what-a-role-holds-and-what-may-cross-the.md#the-hidden-half-is-shown-before-a-role-acts-on-the-text)).

⛔ **A period that recurs on a fixed calendar stays an argument of the pass**, and no key computes
one. The per-deliverable shape reads two roles' outputs for one span, and the breakdown report
states the span it was read for; a calendar rule here would be a second derivation of a period the
breakdown was already told, and a fortnight computed a day off from the one the breakdown covered
is a stop rather than an invoice. Which fortnight is due is also a judgement about what has ended,
which the person running the pass makes.

No filter on item states is carried for either shape: the hours-breakdown role's subject is what
landed on the integration branch, which is already what the period shipped, and a filter on item
states would be a second answer to that question.
