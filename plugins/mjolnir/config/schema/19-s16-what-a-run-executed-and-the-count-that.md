## 16. What a run executed, and the count that is the only evidence it ran

```yaml
executed:
  carrier: command | none                   # required; absent_reason
  declares: "<prints how many cases the tree holds>"   # required_when: executed.carrier = command
  reports: "<prints what a run executed and skipped>"  # required_when: executed.carrier = command
  min: 1   # the one floor this facet judges; unset leaves every count reported and nothing judged
  requires: ["<a precondition the cases need and the run does not check>"]
  absent_reason: "…"                        # required where the carrier is none
  revisit_when: "…"                         # where a trigger for the absence exists
```

**Where a floor is stated, a run reporting zero executed cases against a non-zero declaration is
not a pass.** That is arithmetic the run already has, not a judgement about coverage: how many cases
executed, how many skipped and what each skip wanted, against how many the tree declares. `min` is
what asks for the verdict.

**What makes a tier the subject of this facet is one property: its dependency is *stood up for the
run*** — a store the subject talks to over its real protocol, created for the run rather than mocked
and rather than found already running. It does not matter who stands it up, the run itself or the
host beside the run: a facet read either way would exclude the consumers that do it the other. The
tier axis, its values and its vocabulary are
[§ 31](34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all)'s, for the reason
[§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check) gives: two
vocabularies for one tier must not happen on this surface. What this section adds to that axis is a
third value — **a tier that *ran* and proved nothing**, which is neither *not run* nor *passed*.

**Why the degradation is quiet here:** a dependency created for the run is a thing whose absence the
runner **handles**, so the cases skip and the command exits zero. A target that is merely deployed
refuses the connection, and a run against one fails loudly. ⚠️ So «the host cannot run this tier» is
the wrong diagnosis: many hosts can, and a host that cannot is a project this facet still answers —
what it reports either way is whether anything executed
([the reasons](../../../../docs/configuration-surface/16-a-tier-that-executed-nothing-and-the-build.md#a-tier-that-executed-nothing-and-the-build-that-said-so)).

**What each command prints, the one contract a project writes to.** The procedure judges numbers and
never output, so nothing of any runner or report format enters the toolkit — a consumer whose runner
prints something else states a command that ends in whatever turns it into this:

```
executed <n>
skipped <n> <what those cases wanted>
```

- `declares` prints **one non-negative integer and nothing else**; a looser reading would find a
  number in any output and judge against whichever one it found first.
- `reports` prints the `executed` line **exactly once**, and a `skipped` line per reason, each
  carrying a count **and what those cases wanted**. A `skipped` line stating a count and no reason
  is refused: a skip count with nothing saying what it was is a skip folded into a pass. A count of
  zero is not a skip and is not refused for saying nothing about itself — the shape a generated
  report emits unconditionally. Repeated reasons are not refused either: the counts sum and the
  reason is named once, because a distinctness rule would redden a report rather than a tier.
- **A line this grammar cannot read is refused rather than skipped**, the fail-closed direction: a
  line nobody can parse may be the count.

**`min` is the one floor this facet judges, and `1` is the only value it states.** A higher floor
is a coverage threshold, which this rule is not: zero against a non-zero declaration is the failure,
and every other number is reported, not judged. A project wanting a floor above one is asking for a
different rule, which this surface does not state and a reader refuses. The refusal holds beside a
stated absence too: a `min`, a command or a precondition written under `carrier:
none` is refused with the key named, since a value beside the absence is a rule nothing performs.

`min` left unset is a weaker configuration and a real one: the counts are read and reported, no
verdict is produced from them, and a tier that executed nothing therefore **passes** — reported,
named in the run's own output, and judged by nothing. A project that has been bitten states the
floor.

**`requires:` is the preconditions the cases need and the run does not check itself**, and it is
what the report names when the floor is missed: a verdict that says only *zero* leaves whoever reads
it to guess what was wanted. Where nothing names the dependency — no `requires:`, and a report
carrying no `skipped` line — the run says the dependency is **unnamed**, not that there was none.

The form is stated here once. [§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)
states a local check's command, what a pass establishes, and the `invalidate:` command that defeats
a cached pass; its `requires:` is this list, and it **cites** this section. Evaluating a
precondition is that section's, not this facet's: this one names the list.

**Reading a count is not the same act as judging it, and a count that could not be read is
reported as unanswered.** Neither command's output is read as a zero when it cannot be read at all —
[§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)'s rule: a tier nobody could ask reads exactly
like a tier that ran nothing, which reads as the failure this facet exists to catch.

The rule reads the same for a host run and a local one: what differs is which run has a dependency
to stand up, not what its count has to show. One run that executed nothing is no failure: the
affected-tests command that says the change affects no test, which
[§ 31](34-s31-test-tiers--what-each-one-needs-before.md#the-tests-a-session-runs-on-its-own-machine)
states and records in those words.

**The run states which tree it read the counts in, and with which commands.** This facet's verdict
comes from running a *project's* own command, as
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s does, so [§
10](13-s10-branch-model.md#which-tree-a-verdict-belongs-to)'s rule binds here: a command reaching a service bound to
another tree answers about code this branch does not contain, in the direction that passes, and a
count with no tree beside it gives a reader no way to tell.

**`carrier: none` is the stated absence, and a tier that declares no count behaves exactly as it
does today.** A reader reports it as unavailable and a run says the count was *unavailable*, never
that nothing was skipped — absence of signal is not an answer ([§ 2](05-s2-code-host.md#2-code-host)), and `skipped:
0` is the one thing a project with no declaration must not be told.

And no check in `host.checks` whose command answers about this project's counts, by
[§ 15](18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded)'s rule read with this facet's carrier in place of that
one's.

**What reads this facet.** The verdict is produced by the carrier shipped with this surface, run as
a host check like any other (§ 2). The roles that launch a tier are the finishing one, for an item's
[end-to-end scenarios](34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened),
the reviewing one
([§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)) and a release at its head
([§ 56](59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases)), and none is this facet's to
state: what is configuration here is the declaration, the report and the floor, and what is
procedure is the arithmetic over them.
