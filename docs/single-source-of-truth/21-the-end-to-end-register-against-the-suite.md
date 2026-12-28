## The end-to-end register against the suite, and the change against both

`plugins/mjolnir/scripts/check_e2e_register.py --self-test` runs in the `End-to-end register`
workflow, with no credential and no network. The rule is
[schema § 15](../../plugins/mjolnir/config/schema/18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded).

It has no subject in this repository: this project states `e2e_register.carrier: none`, nothing
here is deployed, and there is no suite for a register to describe. Pointed at a project in that
position it says it has no subject and exits with neither green nor red — a check that holds
nothing may not report green. The workflow runs the carrier's own assertion suite.

The entry in `host.checks` mirrors the carrier's own `--self-test`; which entry a stated absence
admits is
[schema § 15](../../plugins/mjolnir/config/schema/18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded)'s, and the
configuration reader refuses the other pairing, naming the facet and the entry.

What it holds, on a project that carries the facet: the register against the case list **both
ways**, and the change against both. Every value is read from the configuration — the suite root,
the glob a case matches, the register and the heading its table sits under, the heading the
written-down gaps sit under, the trees a change is judged over, and the column naming the trees a
row covers where one is stated — so the script carries no path and no name of any project. The kind
is **computed**: two file lists, the register at each end of the change, and the diff. It never runs
a case and never asks whether one passes ([schema §
15](../../plugins/mjolnir/config/schema/18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded)).

It plants both sides. Violations that must redden — a case no row
names, a row naming a case that is gone, a row naming no case at all, an absent register, an
absent heading, a suite holding no case, a judged change recording none of the three, a scenario a
node-id row names removed from its case, a scenario left unlisted in a case listed by scenario, a
node-id row in a case no parser reads, a covered tree holding no tracked file, and a covered-trees
column the table does not carry — and one exemption plant per hole in the scope, each of which must
stay green: a judged change that writes down why it is uncovered, one that records a row rather
than adding a case, a change outside every judged tree, a row naming its case relative to the suite
root, a row naming it as a link target, a table under a later heading of the same document, file
rows and node-id rows mixed with every scenario listed (plain, parametrised, in a class, as a
link), a case listed whole beside node-id rows of it, and a covered-trees column whose every tree
is there. Each exemption is verified by
**switching its own arm off** and watching that plant redden, and each violation by replacing the
comparison with a constant and watching it go green.

The fixture's own premises are asserted before any plant runs — that it starts green, that its
change touches a judged tree, and that its register names every case it has. A plant measured
against a baseline that is already red proves nothing. The fixture's register is file rows only, and
the suite asserts it reads no case's source, reports no scenario line and reaches nothing — the
register written before node-id rows existed behaves as it did.

The reach listing is asserted in both directions: a touched file in a covered tree reaches the rows
covering it, a touched case reaches the row naming it, a node-id row reaches as the node id a runner
is handed, and a touched file no row covers — or one only a row naming no case covers — is listed as
reaching no scenario rather than dropped. Scenario discovery is asserted on a source holding a
helper, a setup method and a class with `__init__`, none of which is a scenario; on methods
inherited from a class the module defines, and an `__init__` inherited the same way; on definitions
under a module-level `if` and `try` and an imported test; on a base class and a `Test` class
imported from elsewhere, each of which makes the case unreadable; and on a text no parser reads. A
case whose node-id rows all name scenarios that are gone is asserted to be held per scenario, never
reported as unnamed, and a register carrying node-id rows is asserted to report how a scenario is
read.

The glob, the two file lists, the base and the diff are exercised against a repository the suite
creates in a temporary directory, since an in-memory subject never calls the matching — in both
directions, including a base that is the change's own head, which is refused rather than read as
nothing to hold
([schema § 15](../../plugins/mjolnir/config/schema/18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded)).
A rendered copy is run there isolated, with no base stated and with one: it finds the default, reads
a base the claim recorded before it, compares with the stated one, and fails once its derivation is
taken out.

### What this check deliberately does not hold

- **Whether a case passes, or whether the suite runs at all.** That is the expensive half, which
  needs a deployment, a credential, indexed material and money, and which no workflow here
  mirrors. This half asks only whether the record and the change agree with the file list.
- **Whether a row *describes* its case truthfully.** A row may name the right file and say the
  wrong thing about it — the *fidelity* limit, and the reason the comparison is of paths rather
  than of prose.
- **A tree the configuration does not judge.** A change to a container tree, a deployment tree or
  a tree nobody listed carries no obligation here. The run names what it left unjudged in its own
  output; a reviewer stands in for the judgement there.
- **A reworded row.** A new row is a row whose text is not among the base's rows, so editing a row
  satisfies the change arm as adding one does: the strict reading would refuse a change that did
  write something down, and this arm is an escape rather than a gate.
- **A path written bare in a row.** A row names its case in a code span or a link target. A path
  written as plain words is read as naming nothing, which reddens with that message rather than
  passing — the narrowness is what keeps every *Yes* in a cell from being read as a missing file.
- **An untracked case file.** Both file lists come from git, so a case is a case once it is
  indexed. A file sitting in the suite root and never added is not covered and not reported as
  covered. The register beside them is read from the **working tree**, which is the one
  asymmetry in what this check reads: a local run on a dirty tree answers about a register edit
  the host has not seen. [§ 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is)'s
  first precondition is what covers that, and the run in the workflow has nothing uncommitted by
  construction.
- **Whether the written reason is a good one.** Any non-blank line under the exemptions heading is
  an entry. What this buys is that the gap is written where the next reader meets it; whether it
  should have been accepted is the reviewer's, and the run prints every entry so that it can be.
- **Whether `host.checks` names this workflow.** Held, by the `Host checks drift` gate
  [recorded under its own heading](23-the-facet-against-the-workflow-files-it.md#the-facet-against-the-workflow-files-it-describes) rather than by this one
  ([schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#the-facet-against-the-hosts-own-definitions)).
  What stays unheld there is the **command**: the mapping from a run to the command it mirrors is
  configured and never inferred, so this file's `run:` and its entry's `mirrors` are still held
  together by eye.
- **Whether an entry in `host.checks` may be registered at all under the stated absence.** Held by
  the configuration reader rather than by this check — at load time and for every role rather than
  once on a push, planted in both directions in its own suite, with the rule and the residue it
  leaves open both
  [schema § 15](../../plugins/mjolnir/config/schema/18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded)'s. The
  recognition is the carrier's own directory and file name, read off
  the reader's own location, so a project's script that merely shares the name is not reached and a
  command naming the path without running it is; the asserting flag is read off the call that names
  the carrier rather than off the command string, in any spelling the carrier's own parser accepts.
  Each spelling that hid one or the other — quotation marks round the path, shell punctuation
  against it, a chain supplying the flag from another command, the module form, the name cased
  differently — is planted, in the direction it was measured failing. So is the map of carrier
  names against files that are there: a rename with the map left behind would otherwise match
  nothing and report green.
