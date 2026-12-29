## The full test suite a release rests on, and what its carrier cannot promise

`plugins/mjolnir/scripts/_release_runs_suite.py --self-test` runs as the `Release runs carrier`
workflow and holds `release_runs.py` to
[schema § 56](../../plugins/mjolnir/config/schema/59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases)'s
rule. The keys are `Config.release_suites`, held by `_config_suite.py --self-test`. Each suite is
taken by `release_suites.py` through `scenarios.py`'s launch and its reading of a host run. The cut
reads the result through one gate, whose cases `_release_suite.py --self-test` runs too. The question over
a paid suite is `spend.py`'s, and the resources a run claims are `_exclusive.py`'s.

Checks that share one job are listed one by one, and the job's run and its log are read once for
all of them. The suite plants a green run with one check skipped and reads that check as not run
and the other as passed. It also plants a log line that names no step: no count is then read, and a
check whose own step printed `executed 0` is still refused.

### What this check deliberately does not hold

- **That the list names every suite the project has.** A suite § 31 states is refused where it is
  left out. One that only `host.checks` or `checks_local` states is not, since nothing tells a suite
  from a gate there; setup names what it left out. This repository's own list is held, by
  `tools/check_single_source.py`: it is every check a push starts, and a check no push starts is
  named beside it, in a comment of the form `# left out: "<check>": <reason>`. That is the one
  comment the file may hold, and only inside the list. A reason is held to being there and not to
  being true.
- **That a project stating no tests has none.** The reason is the person's, and a release repeats
  it.
- **That the changelog and the reply carry the sentence as printed.** The cutting role writes both.
- **That the role reads the record again before it tags.** `read --at` answers for that commit; the
  call is the role's.
- **That a live host behaves as the planted one does.** Its answers have the runs port's form.
