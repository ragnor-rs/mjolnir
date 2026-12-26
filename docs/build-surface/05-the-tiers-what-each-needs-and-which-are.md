## The tiers, what each needs, and which are asked for

[#60](https://github.com/ragnor-rs/mjolnir/issues/60) offers five needs as a vocabulary —
host-runnable, a deploy, a credential, material, money. **A deploy** is a target that has to be
running; **a credential** is an account, a session or a password; **material** is what a case is
asked about, and a case whose subject is absent from it answers indistinguishably from a broken
path; **money** is a paid model or service.

[`schema § 31`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all)
differs from the item as filed on the retired need, on what an
entry is, on where a verdict comes from, and on what is asked for. Each has a heading below; the
rules are stated in the schema.

What a tier can need, and why it is asked for or refused:

| a suite | what it can need | why it may be asked for rather than automatic | why it may be refused outright |
|---|---|---|---|
| unit, or a project's suites over its **own checkers** | nothing | — | — |
| integration against a store | a store the host supplies as a service, or a container daemon so the run can stand its own up | — | — |
| end to end, driven through a browser, an account or a bot | a running site or a deployed stack, a browser on the machine, a credential, and material a case can be asked about — an argument of the run and never configuration, since a stored one rots into a silent skip | the run takes the target under test as a required argument, or no workflow runs it | it writes to a real account or to production |
| an evaluation or a live-model harness | a deployed stack, a model credential, indexed material | it spends money against a finite budget | the target's quota is the one that caps throughput |
| a manual checklist | a person | a person performs it | — |

### The first difference: `host_runnable` was never a property of a tier

The first of the five needs is refused by name ([`§ 31 → Why host_runnable is not one of the
needs`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#why-host_runnable-is-not-one-of-the-needs)).
A store may be one **the host supplies as a service**, or a container daemon may be there so the
**run** can stand its own up. That is one tier whose dependency arrives two ways, so *the host
cannot run this tier* is false for the first and conditional for the second — and a need spelled
`host_runnable` encodes a binary that does not hold.

So the facet carries `dependency` as the need and `stood_up_by` as who supplies it, and refuses the
retired word by name, because it is the spelling an adopter reading #60 would write — the item
offers it in its own list of five.

### The second difference: the four names are a cross-product, not a taxonomy

#60 refuses «a tier taxonomy imposed on adopters», and the four names everyone already uses survive
that refusal only because they are **derivable**: what a suite depends on is one axis and
[`schema § 13`](../../plugins/mjolnir/config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)'s
`answered_by` is the other —
[`§ 31 → The four values are derived`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-four-values-are-derived-so-no-adopter-adopts-a-vocabulary)
states the rule and holds each entry to its own name.

The entry is a *suite* rather than a tier. A project can have two suites of one tier that differ in
both needs and starting; keyed on the tier, it could state only one of them. So the entry is a
suite, its identity is its verdict source, and several entries may share a tier.

The tier word is never the project's
([`§ 31 → The four values are derived`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-four-values-are-derived-so-no-adopter-adopts-a-vocabulary)).
A browser-driven suite that nobody judges may be called «the acceptance scenarios», and it is this
surface's `end_to_end`; taking the project's word for it files two different tiers under the
person-judged name.

### The third difference: where a tier's verdict comes from

#60's own comment leaves one question open and asks for it to be settled inside the item: does a
tier carry a configured *name → (invocation, command root)* entry, or does the toolkit call an
opaque project-supplied entry point and read its exit status?

It is neither: both answers add a second spelling of a command this surface already states once. A
project states its verdict-producing commands in the two places [`schema §
2`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#2-code-host)'s `checks` and [`schema §
17`](../../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s
`checks_local` already model, and needs no third. What the facet does with that is [`§ 31 → Where a
tier's verdict comes
from`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#where-a-tiers-verdict-comes-from-and-the-tier-that-has-none)'s.

The same subsection states the sourceless entry's reading, which keeps the absence rule the item's
comment says must not weaken. One tier has no source by construction, the person-judged one: a
machine verdict read for it is the failure § 13 calls indistinguishable from success, a different
mistake from that section's *check somebody turns off*. A person-judged tier can also be a practice
no file mentions, so its absence from a project's files does not show it is absent.

### The fourth difference: what is asked for, and what is refused outright

A suite is asked for rather than automatic for different reasons: money, an argument the run refuses
to default, no workflow that runs it, or a deliberate omission. So *opt-in* is a property a project
states rather than one derivable from a cost, which is why the facet carries the key instead of
reading a price.

The rail that performs an asking already exists and reads commands, which is
[`schema § 19`](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without)
— so the facet states that a suite is opt-in and leaves the asking there:
[`§ 31 → An opt-in tier is never started without being asked for`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#an-opt-in-tier-is-never-started-without-being-asked-for).
It does not compare the two: a single runner may invoke cheap suites and a paid tier alike,
which is what makes a § 19 entry match arguments as well as a command — so a tier's one command
could not be held against that list without a second implementation of the matching.

A suite is refused outright for unrelated reasons: writing to a real third-party
account, or a quota that caps throughput. The refusal is an act and the
target vocabulary is somebody else's —
[`§ 31 → Which target a tier is refused against`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#which-target-a-tier-is-refused-against)
holds an entry to being a name and nothing more, because what a deploy target *is* on this surface
is #63's and that item disagrees with itself.

The facet also states how a tier is *selected*, which is
[`§ 31 → What a tier states about its own cases`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#what-a-tier-states-about-its-own-cases-and-what-it-costs-to-state-nothing)'s.
Three mechanisms:

- **by marker** — a case declares a marker for what it reaches, and the host selects
  the complement; a case that grows a dependency on the world drops out by declaring a marker, and a
  list of file names would go stale silently in both directions.
- **by a named list** — the run asserts, suite by suite, that each named one produced a report with
  tests and no skips. What that costs is
  [stated in the sibling document](../configuration-surface/16-a-tier-that-executed-nothing-and-the-build.md#a-tier-that-executed-nothing-and-the-build-that-said-so),
  and is not restated here.
- **by what the run found** — the run skips the cases whose dependency is absent and
  **lists them rather than counting them as passed**, or drops the cases that need material when the
  index has not caught up, selected by the marker each carries rather than by name.

So a partial run reports in two forms — skipped-and-listed, and dropped-by-criterion — and
the floor that catches the third case is already surface at
[`schema § 16`](../../plugins/mjolnir/config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran).
A preference, labelled: of the three selection mechanisms, marker and named list are both honest
and the choice between them is a project's, so nothing here recommends one. Of the three, a named
list can go stale without saying so — a suite added and not named drops out — and that is the fact
the same subsection is built on.

**A project with checkers and no product tests is not a project with no tier.** Its instructions may
say it has no automated tests while suites hold each of its own checkers to the violation it must
redden on, and the surface would read those suites as absent if it took the prose's word. What
follows from having no suite that could fail a bad release — a manual release trigger, say — is the
project's to state. A coverage rule is a check over the **diff** rather than over a run: a change in
behaviour with no scenario and no register entry fails it. Where it is a host check, a local runner
that mirrors it matters, because a check the host already runs is refused as a `done:` entry. That is
[`schema § 15`](../../plugins/mjolnir/config/schema/18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded).
