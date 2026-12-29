## A tier's needs, established before the suite is launched

A need stated as a word establishes nothing. `needs: [deploy, credential, money]` with no way to
read each leaves the reviewing leg reporting it as unestablished and launching nothing, so an
`end_to_end` tier could never be launched and would be run by hand outside the loop. A precondition
kept as prose in a `checks_local` entry's `requires`, that the target serves the current commit, is
§ 41's `identity` compared with the head, and prose does not connect the two facets. And a preflight
inside the suite itself runs only after the paid run has started. The rule is [`schema.md § 31 → How
a need is
established`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#how-a-need-is-established-before-a-suite-is-launched).

- **`deploy` reuses § 41's `identity`.** § 41 already defines what "the target serves this commit"
  reads from, and the two readings of it that are wrong. A second command for the same fact would
  be a second definition free to disagree, so `establish.deploy` names a target and is held to a
  `verify.identity` entry at load. A launch of the reviewing leg is held to *contains*. A change's own
  scenarios and every suite of a release are held to *equals*, by the sections on
  [the scenarios](62-an-items-end-to-end-scenarios-run-before.md#an-items-end-to-end-scenarios-run-before-its-change-is-opened) and
  [the release](69-the-runs-a-release-takes-at-the-head-it.md#the-runs-a-release-takes-at-the-head-it-releases).
- **Every other need is a preflight's exit status.** A credential, a budget or a project-specific
  precondition is something only the project's own command can read. The surface states that the
  command's exit answers, and keeps the tail of its output for the report. One command named for
  several needs runs once.
- **Refusal, then needs, then the ask.** `refused_on` is read first, so a refused suite runs no
  preflight. The preflights run before § 19's ask, so a person is asked only about a run that would
  measure something, and nothing paid starts on a preflight that failed.
- **A carrier-run command answers to § 19 too.** A preflight runs outside the harness's tool, where
  the spend guard cannot see it, so the carrier asks the guard's own match before running one, and
  a match leaves the need unestablished. A paid smoke run named as a credential check would
  otherwise spend on every reading.
- **A need with no stated way is unestablished**, and a suite that carries one is not launched. The
  key is optional. The one exception is `money`, which the person's go meets for a change's own
  scenarios and for a release's suites.
- **The suite reads no real target.** `needs.py --self-test` builds its repositories and its
  identity commands. A reading against a deployed target, and a real preflight, are live readings,
  and no run of the suite takes one.
