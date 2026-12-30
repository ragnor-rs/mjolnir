## A deploy checked and fixed until no defect is left

`plugins/mjolnir/scripts/_deploy_check_suite.py --self-test`, mirrored by the `Deploy check
carrier` run that [`.claude/mjolnir.yaml`](../../.claude/mjolnir.yaml) states and
[`.github/workflows/change-and-release-checks.yml`](../../.github/workflows/change-and-release-checks.yml)
defines. The rule it serves is [`schema.md §
63`](../../plugins/mjolnir/config/schema/70-s63-the-check-and-fix-of-a-deploy.md#63-the-check-and-fix-of-a-deploy-repeated-until-no-defect-is-left).
It runs whole rounds through the commands of
[`deploy_check.py`](../../plugins/mjolnir/scripts/deploy_check.py), over a repository it makes, a
target that is a file holding a commit, shell commands as smoke tests, a batch command of its own
and a tracker in memory. It holds:

- [the start](../../plugins/mjolnir/config/schema/70-s63-the-check-and-fix-of-a-deploy.md#how-a-run-starts-and-what-stops-it-before-a-round)
  to one named target, and each missing setting to its own name;
- [the smoke test of a deployed
  target](../../plugins/mjolnir/config/schema/70-s63-the-check-and-fix-of-a-deploy.md#the-smoke-test-on-a-deployed-target)
  to three results, with each way of not running told apart from a pass, and to the command of its
  own target. The two other smoke tests, of [`§
  31`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#how-many-scenarios-run-by-how-much-the-change-can-break)
  and [`§
  56`](../../plugins/mjolnir/config/schema/59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases),
  are held by the suites of those sections;
- [a round](../../plugins/mjolnir/config/schema/70-s63-the-check-and-fix-of-a-deploy.md#one-round-and-which-items-it-reads)
  and [how it ends](../../plugins/mjolnir/config/schema/70-s63-the-check-and-fix-of-a-deploy.md#how-a-round-ends)
  to every item it was handed and to one commit, with a planted fix that breaks another item, a
  defect that needs two fixes, a target that moves during the round, one that goes back to an old
  commit and one that is down, and a report the person makes between two rounds;
- [the umbrella item](../../plugins/mjolnir/config/schema/70-s63-the-check-and-fix-of-a-deploy.md#the-one-umbrella-item)
  to one for each run, created through the tracker port, and a failed item to staying unaccepted
  until it passes on the commit served then;
- [the new
  deploy](../../plugins/mjolnir/config/schema/70-s63-the-check-and-fix-of-a-deploy.md#the-fix-the-new-deploy-and-the-go)
  to the ancestor test of git, and a run stopped at the go to naming each fix that is not on the
  target;
- [the count](../../plugins/mjolnir/config/schema/70-s63-the-check-and-fix-of-a-deploy.md#how-many-rounds-and-the-question-at-the-limit)
  to the comments on the umbrella item, read by another session and with no local record;
- the texts to each other: each section and role that says what holds inside a run says what holds
  outside one, each list of roles names the skill, no skill, agent or workflow enters it, and its
  own files name no way to merge. Each is broken in a copy, and the copy is refused.

Beside those cases it runs each file of `_deploy_check_criteria/`. Each one holds one acceptance
criterion of the skill, and was written from the criterion and a statement of how the commands are
called, by a writer that saw no code.

### What this check deliberately does not hold

[The carrier's own limits](../../plugins/mjolnir/config/schema/70-s63-the-check-and-fix-of-a-deploy.md#the-carrier-and-what-it-does-not-hold) are the rule's. Beyond them:

- **Whether a session follows the skill.** Its steps are text, and no suite here runs a session.
- **Whether a reading or the cause of a failure is right.** Both are handed to the carrier.
- **A real target, tracker or code host.** Everything outside the carrier is planted.
- **Whether a smoke test changes nothing on its target.** That is the project's to hold.
- **Whether the harness keeps the skill from being entered unasked.** The suite reads that the file
  says so.
