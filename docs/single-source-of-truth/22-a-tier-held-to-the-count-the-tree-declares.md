## A tier held to the count the tree declares

`plugins/mjolnir/scripts/executed.py --self-test` runs in the `Executed count` check, with no
credential and no network. The rule is
[schema § 16](../../plugins/mjolnir/config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)

It has no subject in this repository: no tier this project states has a dependency § 16 makes a
subject of, and the reader refuses `executed.carrier: command` beside a tier list naming none. A run
here can still drop a block of assertions and exit zero. These suites do, and that there are no
others is not established:

| Suite | When it asserts less |
|---|---|
| `plugins/mjolnir/scripts/destinations/_file_suite.py` | run as the root user |
| `plugins/mjolnir/scripts/_claim_suite.py`, `_claim_suite_release.py` and `_claim_suite_trees.py` | `lsof` is not installed |
| `plugins/mjolnir/scripts/_prune_suite.py` | the user can read a directory whatever its mode |
| `plugins/mjolnir/scripts/_configure_suite.py` | `git init` fails, or `tools/check_no_project_names.py` is not in the tree |
| `plugins/mjolnir/scripts/_port_suite.py` | the configured tracker kind cannot be made to fail |
| `plugins/mjolnir/scripts/verify.py` | this repository's own configuration does not resolve |
| `tools/check_nothing_deferred.py` | git cannot be reached |

This project states `executed.carrier: none`, and pointed at a project in that position the check says
the count is **unavailable** and exits without producing a verdict — a non-zero status, a runner
having only two colours, meaning *do not mirror this command here*; the message names which entry
a stated absence admits and which it does not. Never zero: zero executed is the failure the rule
names. The check runs the carrier's own assertion suite, which
[schema § 16](../../plugins/mjolnir/config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)
permits beside the absence by citing § 15, and whose alternative the configuration reader refuses at
load time; the plants for the spellings it can be written in are carried on this carrier.

What it holds, on a project that carries the facet: the two counts against each other, and every
skip against whether it says what it wanted. Both commands are read from the configuration, so the
script carries no runner, no task name and no report format of any stack. The kind is **computed**:
two numbers and a list of reasons.

It reads the output, never the exit status: whether the cases that executed *passed* is the
runner's verdict, so a report naming failures is read for its counts like any other. A command
whose output cannot be read is a count nobody established, reported as unanswered per
[§ 11](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)'s rule,
since a tier nobody could ask reads exactly like a tier that ran nothing.

It plants both sides, and keeps the two kinds of green plant apart in its own labels. Violations
that must redden — a tier that executed nothing against a non-zero declaration, the same with no
precondition and no skip reason to name, and a skip stating a count and nothing else — and green
plants of two kinds. The **exclusions** each name a guard in the rule: an unset floor, a tree
declaring no case at all, and a reasonless skip of zero cases. Each is verified by substituting what
the guard carves out — the unset floor read as the floor the rule judges, the zero declaration read
as a count, the zero skip read as a skip — because deleting the arm instead raises on an unset floor
rather than reddening. The **narrowness** plants have no guard to switch off — more executed than
declared, and every declared case executed — and assert that the rule has no arm that would catch
them; they are not verified exclusions. Each violation is verified by replacing the branch it names
with a constant and watching it go green.

The half of the run that reports rather than judges is asserted too, since a reporting function
returning nothing passes every plant above. Each state is held against a phrase its report has to
carry: the unset floor, the zero declaration and the degraded-declaration
warning beside it, the two commands disagreeing, the counts that do not add up, and the tree the
verdict belongs to with the commands that produced it — which
[§ 16](../../plugins/mjolnir/config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)
requires of this facet above every other, it being the one whose verdict comes from running a
project's own command.

The fixture's own premises are asserted before any plant runs — that it starts green, that it
states a floor, that its tree declares cases, and that its run skipped something with a reason; a
fixture with no floor would make the rule's own plant pass because nothing is judged.

The suite also runs two real commands, since a configured command is a string run through a shell
in a working directory, which no in-memory plant reaches. It writes a declaration and a report
into a temporary directory, reads them back through a trailing pipeline — the shape the contract in
[schema § 16](../../plugins/mjolnir/config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)
asks a project for — then replaces the report with one that executed nothing and watches the rule
redden through the commands rather than through a subject. A command that printed nothing at all
is asserted there too, refused rather than read as zero executed.

### What this check deliberately does not hold

- **Whether the cases that executed passed.** That is the runner's verdict. This check asks only
  whether anything executed at all, which is the question a green build does not answer.
- **Whether the declaration is correct.** It is a command the project owns, and a tree that declares
  the wrong number is held to nothing here: more executed than declared is reported as the two
  commands disagreeing, and executed-plus-skipped failing to reach the declaration is reported as
  some case neither accounts for. Neither is judged. The rule needs the declaration only to be
  **non-zero**.
- **A declaration that has itself degraded, which turns the rule off.** The two commands are
  equally fragile over the same tree, so a shared failure that makes `declares` print `0` disarms
  the rule — the failure
  [§ 16](../../plugins/mjolnir/config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)
  names being zero executed against a **non-zero** declaration — and the run is green. The check
  cannot tell that from a project with no cases, so it **says so in its own output** wherever
  nothing was declared and nothing executed; closing it would redden every project that genuinely
  has none.
- **How long a configured command may take.** No bound is imposed: `reports` is frequently the
  tier's own run, so any number here would redden a healthy tier, and a bound belongs to a key this
  surface does not state. What is held is the handling — a bound arriving from outside is reported
  as a count nobody established rather than as a zero — and what is given up is that a hung command
  burns the job's own limit with no verdict.
- **Any floor above one.** A higher floor is a coverage threshold, which § 16 is defined against,
  and the reader refuses it with the key named. What that gives up is stated rather than
  discovered: a project wanting coverage enforcement has no key here for it.
- **Whether a stated precondition holds.** `requires:` is named in the verdict and never evaluated —
  evaluating one is [schema §
  17](../../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s.
  So a run can name the dependency the cases wanted and be wrong about whether it was there.
- **Whether the skip reason is a good one.** Any non-blank text after a skip's count is a reason,
  so a skip is never a bare number; whether the reason is honest is a reviewer's. Two leniencies
  sit beside it, both fail-open: a skip of **zero** cases needs no reason, since nothing is folded
  into anything at zero and refusing it reddens a tier in which every declared case executed; and
  a reason repeated across lines is not refused, the counts summing and the reason being named
  once, since a distinctness rule would redden a report rather than a tier.
- **A tier the project does not declare.** `carrier: none` is a stated absence and the check exits
  with no verdict, so a project that has a degrading tier and has not written the facet is held to
  nothing. The reader reports the absence in `unavailable` rather than leaving it silent.
- **Which run the counts came from.** The two commands run when this check runs, so a report command
  that replays an older run's output is read as this run's. Defeating a replayed pass is the
  `invalidate:` of [schema §
  17](../../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#what-a-pass-does-not-prove-and-the-command-that-defeats-a-stale-one)
  — a cached pass is the local half of the same honesty.
- **Whether `host.checks` names this check.** Held, by the `Host checks drift` gate
  [recorded under its own heading](23-the-facet-against-the-workflow-files-it.md#the-facet-against-the-workflow-files-it-describes) rather than by this one
  ([schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#the-facet-against-the-hosts-own-definitions)).
  What stays unheld there is the **command**: the mapping from a run to the command it mirrors is
  configured and never inferred, so this file's `run:` and its entry's `mirrors` are still held
  together by eye.
