## 15. End-to-end coverage, recorded

```yaml
e2e_register:
  carrier: file | none    # required; absent_reason
  suite: "<the root the case files live under>"        # required_when: e2e_register.carrier = file
  cases: "<the glob a case file matches under it>"     # default: "*"
  register: "<the document the table lives in>"        # required_when: e2e_register.carrier = file
  heading: "<the heading that table sits under>"       # required_when: e2e_register.carrier = file
  exemptions: "<the heading the written-down gaps sit under>"   # required_when: e2e_register.carrier = file
  judged: ["<a tree a change is judged over>"]         # required_when: e2e_register.carrier = file
  covers: "<the header of the column naming the trees a row covers>"   # optional: absent, what a change reaches is unavailable, never empty
  absent_reason: "…"      # required where the carrier is none
```

Two facts, and neither of them is the suite: whether the register still describes the cases that are
on disk, and whether a change that alters behaviour carries a case, a row, or a **written statement
that nothing covers it and why**. ⛔ **The rule the second one is: an
uncovered change is allowed; an uncovered change nobody wrote down is not.**

**The scenarios, the rows and the reasons are the project's content, and nothing here authors any of
them.** What the procedure holds is the **agreement** between two file lists and the document that
claims to describe one of them — a computed comparison. The tier this guards is the end-to-end one,
whose place on the tier axis is
[§ 31](34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all)'s; where that tier's criterion
is the register itself, the comparison below is what holds it, on the condition and for the reason
that section states beside `selection_held_by`. Its own verdict's discipline is
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s.

So this runs where the suite cannot. Driving a deployed system needs a stack, a credential, indexed
material and money; asking *is this change covered* and *does the register still describe the suite*
needs the file list and the diff. One is a project's own command and may be a `checks_local` entry
under [§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts), read by a `local`
check of [§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check); the
other is mirrored as a host check like any other (§ 2), and the install step writes it as a gate
wherever this facet is carried
([§ What the toolkit installs](62-what-the-toolkit-installs-into-a-project.md#what-the-toolkit-installs-into-a-project-and-what-takes-it-out)).
The two comparisons can run in a workflow that cannot start the suite itself ([the reasons](../../../../docs/configuration-surface/15-the-register-nothing-compared-to-the-suite.md#the-register-nothing-compared-to-the-suite)).

**Both directions of the first comparison are held.** A case with no row is coverage nobody
recorded; a row naming a file that is not there is a record of coverage that is gone. The run prints
its own case list and the register prints a shorter one, and nothing compares the two unless
something does: one group sat unlisted while the register was otherwise accurate.

A row that names no case at all is reported too, the fail-closed direction: a row whose path nothing
can read would otherwise pass as a row about nothing.

So the form of a row is part of the rule: a row names its case in a code span or a link target, by
the path the repository holds or by the path under `suite`. A path written as bare words names
nothing — a reading loose enough to find a path in any cell finds one in every *Yes* a table carries
and reports it as a file that is missing.

**A row names a whole case or one scenario of it.** A name holding `::` is a runner's node id —
`path::name`, or `path::Class::name` — and names the one scenario; any other name is the whole case.
The grain is the row's, because one case file can hold a dozen scenarios, each minutes long and each
spending, and a row naming the file claims all of them: deleting eleven leaves it green. A node-id
row is held both ways, like a file row. A scenario it names that the case does not state reddens,
naming the row. A case that some row lists by scenario and no row lists whole is held per scenario,
so each scenario it states with no row is reported. A case listed whole is held as a whole, whatever
node-id rows sit beside it.

⛔ **The scenarios are read from the case's source, never from the runner's collection.** Collecting
imports the suite, and an end-to-end suite's imports are where the stack, the credential and the
spend live, so a collection would take this comparison off the host where it runs. What is read is
the runner's default collection rule, as pytest states it. A `test`-prefixed function the module
binds is a scenario, including one defined under a module-level `if`, `try` or `with` and one a
`from … import` binds. So is a `test`-prefixed method a `Test`-prefixed class defines or inherits
from a class the module defines, where neither the class nor a base defines `__init__`, with nested
classes joined by `::`. A parametrised id's `[…]` names an instance of a function the source states
once, and is held as that function. ⚠️ A scenario a project's own collection settings add is not
seen. A case whose scenarios are partly out of this file's sight — a base class or a `Test` class
imported from elsewhere — is reported as unreadable, like a case no parser reads, rather than held
against a list that is short. Such a case can be listed whole and nothing else, and the run's report
says how a scenario is read wherever a register carries node-id rows.

**A row can name the trees its scenario covers**, in the column `covers` names, by code span or link
target as a case is named. A covered tree holding no tracked file reddens: it would make every
change read as reaching nothing. With the column stated, `check_e2e_register.py --reaches [--base
<branch>]` prints the scenarios a change reaches. A row is reached by a touched file in a tree it
covers, or by a touch to the case it names. Each scenario is printed as the node id a runner is
handed, repository-relative. For a tier [§
31](34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all) marks `started: asked`, that list
is the subset worth asking to run. ⛔ **A touched file no row reaches is listed as reaching no
scenario, and never read as nothing to run**: it is a file nobody recorded the coverage of. With
`covers` absent, the listing reports what a change reaches as *unavailable* rather than empty. Where
the project reads how much a change can break, both make more scenarios run before the change is
opened, by [§ 31](34-s31-test-tiers--what-each-one-needs-before.md#how-many-scenarios-run-by-how-much-the-change-can-break).

**Which criterion of an item a scenario exercises is not this section's.** A row names a scenario
and the trees it covers, never an item. Tying a criterion to the scenario that exercises it, and
running exactly those scenarios for the change, are
[§ 55](58-s55-an-items-criteria-tied-to-the-tests-that.md#55-an-items-criteria-tied-to-the-tests-that-exercise-them)'s.

**What `cases` matches, and what a case is.** The glob is read against the path **relative to
`suite`**, with the wildcards a shell uses and `*` crossing a directory separator — so the default
reaches every file the suite holds and a narrower one reaches a case nested under it. A case is a
file the repository *tracks*: both file lists are the repository's own, so a case nobody has added
is not covered and is not reported as covered.

**A project carrying one half and not the other is told which half is missing, never failed on
both.** An absent register makes every case rowless and an absent suite makes every row dangling,
which would report the project's whole content as broken and bury the one fact that is: the other
half was never written. Each half is named on its own, and the comparison it would have fed
does not run.

**`judged` is configuration, and the trees it does not name are named in the run's own output.** The
second comparison judges one tree — so a change to a container tree, a deployment tree or a tree
nobody listed passes unremarked, and a reviewer stands in for it there. The limit is closed by
stating it, not by widening the judgement: a check that judged every tree would ask for an
end-to-end case on a change to the thing that builds the image, and the remedy an adopter needs is
to read which trees went unjudged in the output they already have.

**A written exemption passes and is reported.** What is deliberately uncovered is readable in one
place — the heading `exemptions` names, in the register itself — not inferred from an absence, for
the reason [§ The loop](03-the-loop.md#nothing-is-deferred) refuses a known cost in a pull request body. The
escape is required under the carrier: a project configuring a suite and no exemptions heading has a
rule with no compliant answer, and the cheapest compliant answer to such a rule is a case that
asserts nothing.

**`carrier: none` is the stated absence, and it is what a project with no end-to-end suite writes.**
No suite, no register, no judged tree, and no check in `host.checks` that answers about this
project's scenarios. The absence is stated, not left unset: a project that has decided it runs
nothing end to end and a project that has not thought about it read identically otherwise. A reader
reports it as unavailable, so a role that would have asked about coverage says what the project
decided instead.

**The clause about `host.checks` is a rule about what an entry's *command* answers about, and
never about the entry.** The comparison has no subject under the absence, so a run of it reports
none and exits neither green nor red — which a runner has no colour for, so an entry mirroring it is
a red check by construction. A command asserting the carrier *itself* is not that check: run under
`--self-test` it holds the shipped comparison against its own planted violations, so it answers
about the carrier and not the tree it runs in, and it is **permitted** beside the stated absence. A
reader refuses the other pairing, naming the facet and the entry.

The permitted half is only worth anything to a project that *authors* this carrier: an adopter
mirroring `--self-test` registers a run holding somebody else's code — pointless, not refused. What
a reader recognises is an invocation of the carrier shipped beside it, by the path that carrier sits
at; a project's own command making the same judgement is one no reader can decide the subject of, so
a stated absence beside one is that project's own to answer. ⚠️ The recognition is a path, not an
identity: this carrier vendored under another file name is not reached, while a command naming the
path without running it is — the direction a refusal has to err in where the subject is a check that
holds nothing being read as green.
