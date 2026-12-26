## The runs a release takes at the head it releases

**Every run a change was verified by was taken at that change's head, and nothing ran at a
release's.** A release combines several merges, so the code it releases is code no run measured
whole, and #586 reads a record taken at another head as stale (#611). The rule is
[`schema.md § 56`](../../plugins/mjolnir/config/schema/59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases).

- **A release needs the project's full suite, passed at its own commit** (#872), at
  [`schema.md § 56 → What a project states`](../../plugins/mjolnir/config/schema/59-s56-the-runs-a-release-takes-at-the-head-it.md#what-a-project-states).
  The keys were optional before, so a project stating none released on code nothing had tested, and
  a smoke tier could stand for the rest. A project now lists every suite, or says why it has none,
  and a release of one that does neither is refused. The project still loads, so no other role stops
  on it.
- **Ruling 50 is revisited rather than replaced**, at
  [`schema.md § 56 → The runs`](../../plugins/mjolnir/config/schema/59-s56-the-runs-a-release-takes-at-the-head-it.md#the-runs-and-the-launch-they-go-through). The launch stays an
  arm and gains a second caller, the release, through the same reading of needs and the same
  suite commands. A deploy-owned launcher stays declined: the deploying role reads the release's
  record before marking a grouping released and launches nothing at a target.
- **A host workflow is a suite like any other**, read by its newest run at exactly the released
  commit that no pull request started, since a pull request's run is of a merge that commit does not
  hold. Its count is read from its log, and a green run printing none is kept as uncounted.
- **`smoke` and `item_tests` keep one use each**: the smoke tier runs first, so a broken build stops
  before a long or a paid suite, and the named tests say which item a failure belongs to.
- **Paid suites are asked about once, after every other suite passed and once each can start**, so
  nobody is asked to pay for a release that is already refused.
- **A run that did not pass refuses the release before anything is written**, at
  [`schema.md § 56 → What refuses the release`](../../plugins/mjolnir/config/schema/59-s56-the-runs-a-release-takes-at-the-head-it.md#what-refuses-the-release). That includes a run
  that could not run, one that executed nothing, one the person declined, and runs from another
  head. The cutting role's plan holds the gate, and the role reads it again at the commit it tags,
  since a fix can land between the runs and the version.
- **The record is the carrier's, per version**, at
  [`schema.md § 56 → The carrier`](../../plugins/mjolnir/config/schema/59-s56-the-runs-a-release-takes-at-the-head-it.md#what-the-release-runs-carrier-holds). Each run carries its
  head and its executed count, which is what a later reader of a release's evidence reads.
- **Measured** on the carrier's own suite only, against a repository, a host and suites it builds.
  No release has been cut through it yet.
