## The review of what Mjolnir recorded, and what it may not say

`plugins/mjolnir/scripts/retro.py --self-test`, mirrored by the `Records review` run that
[`.claude/mjolnir.yaml`](../../.claude/mjolnir.yaml) states and
[`.github/workflows/records-review.yml`](../../.github/workflows/records-review.yml) defines. The rule
it serves is
[`schema.md § 61`](../../plugins/mjolnir/config/schema/68-s61-the-review-of-what-mjolnir-recorded.md#61-the-review-of-what-mjolnir-recorded).
The suite is `_retro_suite.py`. It plants repositories, logs, transcripts and landings of its own,
sets the clock, and runs whole reviews through the commands. It holds:

- [when one is due](../../plugins/mjolnir/config/schema/68-s61-the-review-of-what-mjolnir-recorded.md#when-a-review-is-due-and-when-it-is-skipped)
  to both numbers, each reason for saying nothing to one status, and two sessions that start
  together to one of them asking;
- [each limit](../../plugins/mjolnir/config/schema/68-s61-the-review-of-what-mjolnir-recorded.md#what-becomes-a-finding)
  to the value just below it and the value at it, with a planted wrong guard, failing script and
  slowed script found, and a guard that was right and a long wait not;
- [the sample](../../plugins/mjolnir/config/schema/68-s61-the-review-of-what-mjolnir-recorded.md#how-a-sample-is-drawn-and-judged)
  to the same cases for the same records and time, and the critic's report to ids, verdicts and
  causes alone, by
  [§ 45](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#a-sample-of-cases-judged-for-the-review);
- [where a finding goes](../../plugins/mjolnir/config/schema/68-s61-the-review-of-what-mjolnir-recorded.md#what-each-cause-leads-to):
  in a project other than Mjolnir's, a finding about Mjolnir names no tracker, makes no request and
  holds no planted name, path, issue, session or script of that project;
- [whether a fix worked](../../plugins/mjolnir/config/schema/68-s61-the-review-of-what-mjolnir-recorded.md#whether-a-fix-worked)
  to a quarter either way, to too few calls, and to a declined finding's return;
- what a review leaves for the next one: a finding left over, an accepted one nobody filed, a guard
  that had no place in the sample, and what a session did after a review closed;
- every record that is damaged, missing or gone to being named, and a marker planted in the logs and
  the transcripts to being in nothing printed.

Each rule is then broken in a copy of the script, and the group that holds it has to redden.

An arm's floor in the `Stop` log and this review's ten cases are two readings.
`stop_log.py read` says how often an arm was right over every hand-back somebody judged, and names a
share only from 20 on. The review asks one question of ten cases drawn by a rule, over one period.

### What this check deliberately does not hold

[The review's own limits](../../plugins/mjolnir/config/schema/68-s61-the-review-of-what-mjolnir-recorded.md#the-reviews-carrier-and-what-it-holds) are the rule's. Beyond them:

- **Whether the start role runs it.** Its step is text a session follows, and no suite here runs a
  session.
- **Whether a finding is worth an issue.** That is the person's answer.
- **A slow worsening.** Each review compares with the last one, so a figure that grows by less than
  a quarter each time is never found.
