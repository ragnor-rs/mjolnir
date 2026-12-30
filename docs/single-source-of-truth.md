# How the single-authority claim is held

[`../plugins/mjolnir/config/schema.md`](../plugins/mjolnir/config/schema.md) declares itself the
single statement of every rule and flow; this document and its sibling explain without being a
second authority. This document states none of the rules of the procedure. It states what the gate
checks, which kind of check each one is, and what it deliberately does not check.

The check is `tools/check_single_source.py`, run by the `Single source of truth` workflow on every
push to the default branch and on a pull request that touches a file it watches, and stated in this
repository's own `host.checks`.

**A check is named for the one claim it holds, and has that name everywhere**: in `host.checks`, in
the release list and on the run's page. Where it is found depends on how long it tests:

- **a check that tests for about 5 seconds or less is a named step of one of four shared
  workflows**: `Checks without packages`, `Work item checks`, `Session and guard checks` and
  `Change and release checks`. A new short check joins the group of its subject, or the first one
  where it needs no package. Its step states a time limit of its own, so a check that hangs is
  stopped and the ones after it still run;
- **a longer check has a workflow of its own**, with a single job of the same name. So have
  `Nothing deferred`, which starts on more events and holds a token scope the others do not need,
  `Strict typing`, which installs other packages, and `Adapter suites`, whose log a test tier's
  count is read from;
- **a check split by subject keeps one workflow**: its parts are named steps of a single job, each
  with a time limit and a result of its own. `Claim checks` and `Enforcement checks` are the two.

A second script, `tools/check_no_project_names.py`, holds that this repository names no other
project, and that nothing carrying procedure carries a value. It runs in its own
`Names no other project` workflow with its own `host.checks` entry, since an entry states one
mirrored command. It is recorded in [its own section](single-source-of-truth/06-the-second-sweep-naming-no-other-project.md#the-second-sweep-naming-no-other-project).

`tools/check_nothing_deferred.py` holds a claim about the change rather than the tree: that
nothing in it was deferred. It has its own `Nothing deferred` workflow and `host.checks` entry,
and is recorded in [its own section](single-source-of-truth/08-the-gate-on-the-change-nothing-is-deferred.md#the-gate-on-the-change-nothing-is-deferred). It is
the one that reaches off the tree, and the one granted a token scope.

`tools/check_prose_width.py` holds the documents to the line width this project's configuration
states. It has its own `Prose width` check and `host.checks` entry, and is recorded in
[its own section](single-source-of-truth/17-prose-line-width-held-on-the-gate-for.md#prose-line-width-held-on-the-gate-for-files-and-nowhere-for-bodies).

`tools/check_no_audit_trail.py` holds that no artifact a change writes carries a record of the pass
that wrote it. It has its own `No audit trail` check and `host.checks` entry, and is recorded in
[its own section](single-source-of-truth/19-an-artifact-states-what-is-true-now-held.md#an-artifact-states-what-is-true-now-held-on-the-lines-a-change-adds).
It reads the lines a change adds, as the gate above does, and every document under `docs/` whole.

`tools/check_typing.py` holds every tracked Python module to strict static typing with no dynamic
typing admitted and no module skipped. It has its own `Strict typing`
workflow and `host.checks` entry, and is recorded in [its own section](single-source-of-truth/64-strict-typing.md#strict-typing).

`tools/check_imports.py` holds the scripts to importing one another in one direction, and a test file
to being imported by no script. It has its own `Imports` workflow and `host.checks` entry, and is
recorded in
[its own section](single-source-of-truth/65-the-scripts-import-one-another-in-one.md#the-scripts-import-one-another-in-one-direction).

`tools/check_lists.py` writes and holds the lists of files each check watches. It has its own
`Check lists` check and `host.checks` entry, and is recorded with
[the checks a push starts](single-source-of-truth/26-the-checks-a-push-starts-run-on-the.md#the-checks-a-push-starts-run-on-the-sessions-machine-first).

`plugins/mjolnir/scripts/enforce.py` refuses an act in the session on the strength of a record
somebody else wrote, and holds a place on what a project says contends. What runs on the gate is
its assertion suite, in an `Enforcement` check with its own `host.checks` entry; it is recorded
in [its own section](single-source-of-truth/24-the-enforcement-half-a-guard-that-refuses.md#the-enforcement-half-a-guard-that-refuses-and-a-place-that-comes-back).

`plugins/mjolnir/scripts/spend.py` reads where a command *is* in a call and holds the ones a
project's own list says cost money, and reports the one price the harness states before a turn
runs. Its assertion suite runs in a `Spend guard` check with its own `host.checks` entry, and is
recorded in
[its own section](single-source-of-truth/29-the-spend-half-a-call-put-to-somebody-and.md#the-spend-half-a-call-put-to-somebody-and-the-one-price-stated-beforehand).

`plugins/mjolnir/scripts/host_checks.py` is the one consumer of `host.checks`; its assertion suite
runs in a `Host checks consumer` check with its own `host.checks` entry. It is recorded in
[its own section](single-source-of-truth/27-the-hosts-own-runs-read-by-one-consumer.md#the-hosts-own-runs-read-by-one-consumer).

`plugins/mjolnir/scripts/install.py` writes the toolkit's own artifacts into an adopting
repository; its assertion suite runs in an `Installer` workflow with its own `host.checks` entry.
It is recorded in [its own section](single-source-of-truth/37-the-install-half-what-the-toolkit-writes.md#the-install-half-what-the-toolkit-writes-into-a-project).

`plugins/mjolnir/scripts/check_reply_defers_nothing.py` holds that a role's reply names no work the
turn does not do, that a session does not stop in an item's tree while the item's goal is open, and
that a turn which took a claim and entered its tree does not end there; what runs on the gate is its
assertion suite, a reply being the one artifact a change does not carry. It is in [its own
section](single-source-of-truth/14-the-reply-defers-nothing-held-in-the.md#the-reply-defers-nothing-held-in-the-session-not-on-the-gate).
No check reads a file's prose for its style, by [its own
section](single-source-of-truth/18-no-check-reads-a-files-prose-for-its.md#no-check-reads-a-files-prose-for-its-style).
No count of these scripts is written down, here or anywhere: a count in prose is a copy, and goes
stale green.

## The parts

- [Why this is a check rather than a convention](single-source-of-truth/01-why-this-is-a-check-rather-than-a.md)
- [The three kinds, and why one of them is absent](single-source-of-truth/02-the-three-kinds-and-why-one-of-them-is.md)
- [What the run reports rather than holds](single-source-of-truth/03-what-the-run-reports-rather-than-holds.md)
  - What the granularity check deliberately does not hold
- [The check must not become one more copy of the principles](single-source-of-truth/04-the-check-must-not-become-one-more-copy-of.md)
- [What it deliberately does not check](single-source-of-truth/05-what-it-deliberately-does-not-check.md)
- [The second sweep: naming no other project](single-source-of-truth/06-the-second-sweep-naming-no-other-project.md)
  - The line: a vocabulary the surface publishes, against one a project invents
  - The exceptions, encoded rather than assumed
- [The second sweep: naming no other project, part 2](single-source-of-truth/07-the-second-sweep-naming-no-other-project.md)
  - What this sweep deliberately does not check
- [The gate on the change: nothing is deferred](single-source-of-truth/08-the-gate-on-the-change-nothing-is-deferred.md)
  - What this gate deliberately does not check
- [Beside the document checks: the tracker port's own contract](single-source-of-truth/09-beside-the-document-checks-the-tracker.md)
  - What it deliberately does not check
- [Beside the contract: each implementation's own suite](single-source-of-truth/10-beside-the-contract-each-implementations.md)
  - What it deliberately does not check
  - The one kind of plant that cannot be in-suite
- [Beside them: the claim on a work item](single-source-of-truth/11-beside-them-the-claim-on-a-work-item.md)
  - What this check deliberately does not hold
- [Beside the claim: the sweep that removes a tree whose branch has landed](single-source-of-truth/12-beside-the-claim-the-sweep-that-removes-a.md)
  - What this check deliberately does not hold
- [The rules loaded rather than checked](single-source-of-truth/13-the-rules-loaded-rather-than-checked.md)
  - The lines said again before a reply
  - What it deliberately does not do
- [The reply defers nothing: held in the session, not on the gate](single-source-of-truth/14-the-reply-defers-nothing-held-in-the.md)
  - Which field of an answer reaches the writer
  - The forms a reply closes on over work it could do
  - The two forms about what a stack left
  - What each arm handed back, and whether it was right
  - What it deliberately does not hold
- [The reply defers nothing: held in the session, not on the gate, part 2](single-source-of-truth/15-the-reply-defers-nothing-held-in-the.md)
  - The goal arm: read from the ledger, never from the reply
  - The entry arm: read from the turn's tool calls, never from the reply
- [The artifacts, against the scripts that write them](single-source-of-truth/16-the-artifacts-against-the-scripts-that.md)
  - What this check deliberately does not hold
- [Prose line width: held on the gate for files, and nowhere for bodies](single-source-of-truth/17-prose-line-width-held-on-the-gate-for.md)
  - What this check deliberately does not hold
- [No check reads a file's prose for its style](single-source-of-truth/18-no-check-reads-a-files-prose-for-its.md)
- [An artifact states what is true now: held on the lines a change adds](single-source-of-truth/19-an-artifact-states-what-is-true-now-held.md)
  - What this check deliberately does not hold
- [The boundary: three arms, two of them held in the session](single-source-of-truth/20-the-boundary-three-arms-two-of-them-held.md)
  - What this check deliberately does not hold
- [The end-to-end register against the suite, and the change against both](single-source-of-truth/21-the-end-to-end-register-against-the-suite.md)
  - What this check deliberately does not hold
- [A tier held to the count the tree declares](single-source-of-truth/22-a-tier-held-to-the-count-the-tree-declares.md)
  - What this check deliberately does not hold
- [The facet against the workflow files it describes](single-source-of-truth/23-the-facet-against-the-workflow-files-it.md)
  - What this check deliberately does not hold
- [The enforcement half: a guard that refuses, and a place that comes back](single-source-of-truth/24-the-enforcement-half-a-guard-that-refuses.md)
- [The enforcement half: a guard that refuses, and a place that comes back, part 2](single-source-of-truth/25-the-enforcement-half-a-guard-that-refuses.md)
  - What this check deliberately does not hold
- [The checks a push starts, run on the session's machine first](single-source-of-truth/26-the-checks-a-push-starts-run-on-the.md)
  - What these checks deliberately do not hold
- [The host's own runs, read by one consumer](single-source-of-truth/27-the-hosts-own-runs-read-by-one-consumer.md)
- [Beside that consumer: the host's run operations behind a port](single-source-of-truth/28-beside-that-consumer-the-hosts-run.md)
- [The spend half: a call put to somebody, and the one price stated beforehand](single-source-of-truth/29-the-spend-half-a-call-put-to-somebody-and.md)
  - What this check deliberately does not hold
- [The live half: a session put to somebody, and the names that clear one](single-source-of-truth/30-the-live-half-a-session-put-to-somebody.md)
  - What this check deliberately does not hold
- [The tests a session runs on its own machine, and the one reading three carriers share](single-source-of-truth/31-the-tests-a-session-runs-on-its-own.md)
  - What this check deliberately does not hold
- [The end-to-end scenarios a change runs before it is opened, and the readers of their record](single-source-of-truth/32-the-end-to-end-scenarios-a-change-runs.md)
  - What this check deliberately does not hold
- [The full test suite a release rests on, and what its carrier cannot promise](single-source-of-truth/33-the-full-test-suite-a-release-rests-on-and.md)
  - What this check deliberately does not hold
- [What a change's tests showed, and the four readers of one answer](single-source-of-truth/34-what-a-changes-tests-showed-and-the-four.md)
  - What this check deliberately does not hold
- [The documents that describe a product, read against the change that alters it](single-source-of-truth/35-the-documents-that-describe-a-product-read.md)
  - What this check deliberately does not hold
- [The context half: a call bounded where it is made, and what comes back](single-source-of-truth/36-the-context-half-a-call-bounded-where-it.md)
  - What this check deliberately does not hold
- [The install half: what the toolkit writes into a project](single-source-of-truth/37-the-install-half-what-the-toolkit-writes.md)
  - What this check deliberately does not hold
- [The asking half: the question set against the surface it is derived from](single-source-of-truth/38-the-asking-half-the-question-set-against.md)
  - What this check deliberately does not hold
- [The body gate: the sections a change has to answer](single-source-of-truth/39-the-body-gate-the-sections-a-change-has-to.md)
- [The rail under the authorship rule, and the three halves it does not reach](single-source-of-truth/40-the-rail-under-the-authorship-rule-and-the.md)
- [What a pull request title opens with, derived once](single-source-of-truth/41-what-a-pull-request-title-opens-with.md)
  - What this check deliberately does not hold
- [The files a version is written in, and what a release carrier cannot promise](single-source-of-truth/42-the-files-a-version-is-written-in-and-what.md)
- [A release announced to a visitor, and what the person is asked about first](single-source-of-truth/43-a-release-announced-to-a-visitor-and-what.md)
  - What this check deliberately does not hold
- [The live data step performed in order, and the output it reads no verdict from](single-source-of-truth/44-the-live-data-step-performed-in-order.md)
- [A deploy's tree, read without a write](single-source-of-truth/45-a-deploys-tree-read-without-a-write.md)
- [Several deploy targets, one advance](single-source-of-truth/46-several-deploy-targets-one-advance.md)
- [A released write, against the change that would rewrite it](single-source-of-truth/47-a-released-write-against-the-change-that.md)
- [The bookkeeping role's derivations, and the round trip that is the resumability arm](single-source-of-truth/48-the-bookkeeping-roles-derivations-and-the.md)
  - The memory store, the write decision, and the two arms on the index
  - What this check deliberately does not hold
- [The compaction snapshot, and the arm that never blocks](single-source-of-truth/49-the-compaction-snapshot-and-the-arm-that.md)
- [What a session starts with, and the switch nothing takes unasked](single-source-of-truth/50-what-a-session-starts-with-and-the-switch.md)
- [The restoring role's readings, and the negative no sibling suite asserts](single-source-of-truth/51-the-restoring-roles-readings-and-the.md)
  - What this check deliberately does not hold
- [A check that carries the mode is asserted to redden on a violation](single-source-of-truth/52-a-check-that-carries-the-mode-is-asserted.md)
- [The documents against the graph, the forbidden list and their own blocks](single-source-of-truth/53-the-documents-against-the-graph-the.md)
  - What this check deliberately does not hold
- [The rules files a session is handed whole, and the split of one over its ceiling](single-source-of-truth/54-the-rules-files-a-session-is-handed-whole.md)
  - What this check deliberately does not hold
- [The specification corpus, read at a ref rather than out of the tree](single-source-of-truth/55-the-specification-corpus-read-at-a-ref.md)
  - What this check deliberately does not hold
- [The filing role's two readings, and the reply held to carry both](single-source-of-truth/56-the-filing-roles-two-readings-and-the.md)
  - What it deliberately does not hold
- [What a blocked item needs, and what its blocker is shown to cover](single-source-of-truth/57-what-a-blocked-item-needs-and-what-its.md)
  - What it deliberately does not hold
- [What a deploy's batch command is handed, and what its answer is matched against](single-source-of-truth/58-what-a-deploys-batch-command-is-handed-and.md)
  - What it deliberately does not hold
- [What a deployed item is judged against, and the verdict the carrier is barred from](single-source-of-truth/59-what-a-deployed-item-is-judged-against-and.md)
  - What this check deliberately does not hold
- [What a run did, read from its log](single-source-of-truth/60-what-a-run-did-read-from-its-log.md)
  - What this check deliberately does not hold
- [The review of what Mjolnir recorded, and what it may not say](single-source-of-truth/61-the-review-of-what-mjolnir-recorded-and.md)
  - What this check deliberately does not hold
- [What another project showed, kept off every public text](single-source-of-truth/62-what-another-project-showed-kept-off-every.md)
  - What tells of another project in the files
  - The texts already published
  - What these checks deliberately do not hold
- [What a project's sessions spent, read as numbers](single-source-of-truth/63-what-a-projects-sessions-spent-read-as.md)
  - What this check deliberately does not hold
- [Strict typing](single-source-of-truth/64-strict-typing.md)
  - What this check deliberately does not hold
- [The scripts import one another in one direction](single-source-of-truth/65-the-scripts-import-one-another-in-one.md)
  - What this check deliberately does not hold
- [A branch in conflict, and what its session is told](single-source-of-truth/66-a-branch-in-conflict-and-what-its.md)
- [A deploy checked and fixed until no defect is left](single-source-of-truth/67-a-deploy-checked-and-fixed-until-no-defect-is-left.md)
  - What this check deliberately does not hold
