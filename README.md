# mjolnir

### Run your whole development process from one place — without a copy of it in any repository.

[![Single source of truth](https://github.com/ragnor-rs/mjolnir/actions/workflows/single-source-of-truth.yml/badge.svg)](https://github.com/ragnor-rs/mjolnir/actions/workflows/single-source-of-truth.yml) [![Nothing deferred](https://github.com/ragnor-rs/mjolnir/actions/workflows/nothing-deferred.yml/badge.svg)](https://github.com/ragnor-rs/mjolnir/actions/workflows/nothing-deferred.yml)
[![Change and release checks](https://github.com/ragnor-rs/mjolnir/actions/workflows/change-and-release-checks.yml/badge.svg)](https://github.com/ragnor-rs/mjolnir/actions/workflows/change-and-release-checks.yml) [![Checks without packages](https://github.com/ragnor-rs/mjolnir/actions/workflows/checks-without-packages.yml/badge.svg)](https://github.com/ragnor-rs/mjolnir/actions/workflows/checks-without-packages.yml)

Copied into several projects, a development process drifts: a fix made in one never reaches the
others. mjolnir keeps the process in one Claude Code plugin and reads what differs per project from
one file. Adopting it costs that file plus [retiring the process notes a project already keeps](plugins/mjolnir/config/schema/66-what-a-project-already-holds-that-states.md#what-a-project-already-holds-that-states-the-loop-and-what-adopting-it-does-to-that);
a project not yet moved over keeps working on its own copy meanwhile.

## Install

```
/plugin marketplace add ragnor-rs/mjolnir
/plugin install mjolnir@mjolnir
```

Then run `/mjolnir:setup`: it reads your remote and tracker, asks what it cannot read, and writes
`.claude/mjolnir.yaml`. **Requirements:** Claude Code, Python 3.14 as `python3`, and PyYAML, best
installed from a wheel, which includes its C parser: without that parser
[a few spellings are refused](plugins/mjolnir/config/schema/02-the-file-itself.md#the-file-itself),
and the guards that read a refused file hold only merges. An install takes the default branch;
tagged versions are in [`CHANGELOG.md`](CHANGELOG.md). The optional
`mjolnir-orchestration@mjolnir` plugin runs an item's steps as one pipeline ([§ 50](plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#where-the-workflow-ships-and-what-runs-it)).

<!-- mjolnir:whats-new 0.2.1 -->

## What's new in 0.2.1

Changes now reach GitHub proven, and that asks more of a project:

- **Tests are planned before the code.** Each item gets a test plan before its first edit, and a
  line of it is removed or weakened only on your go.
- **A pull request opens only on passed results.** The unit tests a change affects and the item's
  end-to-end scenarios run first, and the project's documents are read against the change. A suite
  has to print `executed <n>`, and one that cannot run on the machine holds the pull request back.
- **Checks run before the push.** The session runs what the push would start on GitHub, and a
  failure holds the push.
- **A release needs the full test suite.** A project that cuts releases lists its suites under
  `test_tiers.at_release`, or says why it has none. Without that, its next release is refused.
- **Each run leaves a record.** `run_log.py show --item N` prints what one item went through.

[What an upgrade needs](CHANGELOG.md#what-an-upgrade-needs) lists every setting.

![The adoption check over a demo project, ending in the verdict that it is ready](docs/releases/0.2.1/adoption.svg)

![The timeline of one made-up issue: each skill, script and hook call with its time and result](docs/releases/0.2.1/timeline.svg)

<!-- /mjolnir:whats-new -->

## A first session

```
/mjolnir:setup
/mjolnir:file-work-item "Export fails on empty reports"
/mjolnir:start
```

From `start` on the session implements the item, opens the pull request, reviews it and gets the
checks green, then asks you to merge. Type `i approve merge. don't ask me` once, and that session
merges each of its changes when every check is green, without asking again.

It asks you about behaviour, public text, spending and releases. A design choice that is
[easy to undo](plugins/mjolnir/config/schema/03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked)
it takes itself and lists in the pull request, where you can overturn it. Deploying, checking a
deploy and releasing are commands you run when you choose.
Commands are namespaced, with no alias ([§ 7](plugins/mjolnir/config/schema/10-s7-carrier.md#invocation)).

## How the loop runs

```mermaid
flowchart LR
  you((you)) -.-> file[file-work-item] & gate[gate-work-item] & start
  start --> implement --> finish
  finish <--> review
  finish -->|return, bounded| implement
  finish -. you approve the merge .-> landed((landed))
  you -.-> deploy & accept & check[check-and-fix-deploy] & cut[cut-release] & close[close-out]
  check --> accept & file & start & deploy
```

Solid arrows are hand-offs the session makes without being asked; dashed arrows are your acts. The
rule behind each arrow: [§ The loop](plugins/mjolnir/config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask).

## How it fits together

```mermaid
flowchart LR
  cfg[".claude/mjolnir.yaml<br/>one per project"] --> plugin
  subgraph plugin [mjolnir plugin, one shared copy]
    skills & hooks --> scripts
    skills --> schema[schema.md]
  end
  scripts --> tp[tracker port] --> tracker[(your tracker)]
  scripts --> dp[day-log port] --> log[(your timesheet)]
  scripts --> rp[runs port] --> ci[(your host's checks)]
```

Projects share the skills and differ only in their file; outside systems sit behind ports.

## How it differs

| | |
|---|---|
| It adopts your process | No spec format, phase gate or agent persona to learn ([§ The loop](plugins/mjolnir/config/schema/03-the-loop.md#the-loop)) |
| Your tracker stays yours | Read through a port, with a fallback for each missing feature ([§ 3](plugins/mjolnir/config/schema/06-s3-tracker-port.md#3-tracker-port)) |
| Your timesheet stays yours | A second port; hours never reach the repository ([§ 26](plugins/mjolnir/config/schema/29-s26-the-day-logs-destination-port.md#26-the-day-logs-destination-port)) |
| Private values stay out of git | Named keys resolve from a file you do not track ([§ 28](plugins/mjolnir/config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)) |
| Nothing vendored | No templates in your repository; generated files are marked and removable ([install rules](plugins/mjolnir/config/schema/62-what-the-toolkit-installs-into-a-project.md#what-the-toolkit-installs-into-a-project-and-what-takes-it-out)) |
| Your checks decide done | An ordered list of your commands, each with who answers it ([§ 13](plugins/mjolnir/config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)) |
| Your repository's shape | Several roots and per-root commands are configuration ([§ 1](plugins/mjolnir/config/schema/04-s1-roots.md#a-command-root-is-not-a-code-root)) |

## Skills

| Group | Command | What it does |
|---|---|---|
| Adopt | [`/mjolnir:setup`](plugins/mjolnir/skills/setup/) | Proposes your configuration file and asks only what it cannot read |
| Adopt | [`/mjolnir:adoption`](plugins/mjolnir/skills/adoption/) | Says whether a project can switch to this loop today, and what blocks it |
| Loop | [`/mjolnir:file-work-item`](plugins/mjolnir/skills/file-work-item/) | Turns a request into items after a duplicate search |
| Loop | [`/mjolnir:gate-work-item`](plugins/mjolnir/skills/gate-work-item/) | Runs your readiness checks before an item is committed to |
| Loop | [`/mjolnir:start`](plugins/mjolnir/skills/start/) | Picks the next item, claims it and cuts its branch |
| Loop | [`/mjolnir:implement`](plugins/mjolnir/skills/implement/) | Works the item until its acceptance check is met, and corrects the project's documents the change makes wrong |
| Loop | [`/mjolnir:finish`](plugins/mjolnir/skills/finish/) | Commits, opens the pull request and merges after asking you, or on an approval you gave in advance |
| Loop | [`/mjolnir:review`](plugins/mjolnir/skills/review/) | Reviews the open change, reads the project's documents against it again, fixes findings and gets checks green |
| Loop | [`/mjolnir:deploy`](plugins/mjolnir/skills/deploy/) | Ships landed work to one or more of your targets and moves its items |
| Loop | [`/mjolnir:accept`](plugins/mjolnir/skills/accept/) | Checks a deployed item against its criteria; the verdict is yours |
| Loop | [`/mjolnir:check-and-fix-deploy`](plugins/mjolnir/skills/check-and-fix-deploy/) | After a deploy, checks everything the target serves, fixes all defects in one item, deploys again and repeats until none is left; you approve each live deploy and accept the items |
| Loop | [`/mjolnir:cut-release`](plugins/mjolnir/skills/cut-release/) | Bumps the version and writes the changelog, all in one edit |
| Loop | [`/mjolnir:close-out`](plugins/mjolnir/skills/close-out/) | Brings backlog, dependencies and ordering back in line after landings |
| Session | [`/mjolnir:load`](plugins/mjolnir/skills/load/) | Tells you where the work stands when you come back to it |
| Session | [`/mjolnir:save`](plugins/mjolnir/skills/save/) | Updates the tracker and memory, commits, and leaves a resume point |
| Reporting | [`/mjolnir:day-report`](plugins/mjolnir/skills/day-report/) | Writes a day's time-log entry from git, the host, chat and calendar |
| Reporting | [`/mjolnir:session-summary`](plugins/mjolnir/skills/session-summary/) | Describes one session in plain language for a non-technical reader |
| Reporting | [`/mjolnir:hours-breakdown`](plugins/mjolnir/skills/hours-breakdown/) | Spreads a given total of hours over what a period shipped |
| Reporting | [`/mjolnir:billing-report`](plugins/mjolnir/skills/billing-report/) | Turns a period's hours into invoice lines |

## Repository layout

```
plugins/mjolnir/{skills,config,scripts,hooks}/   commands, schema.md, readers and ports, guards
plugins/mjolnir-orchestration/                   the optional pipeline workflows
docs/  the checks and the reasons behind rules   tools/  this repository's own gates
```

What each script and gate covers, and what it leaves alone, is in
[`docs/single-source-of-truth.md`](docs/single-source-of-truth.md). Design notes: [configuration](docs/configuration-surface.md),
[builds](docs/build-surface.md), [rulings](docs/divergences-and-rulings.md), [test-first](docs/test-first-for-a-model-writer.md), [absent facets](docs/building-itself.md).
What each role writes, and who reads it: [artifacts](docs/artifacts.md).

## Guarantees

Every rule is stated once, in [`schema.md`](plugins/mjolnir/config/schema.md); each line links it.

- **No other project is named here** — [the sweep](docs/single-source-of-truth/06-the-second-sweep-naming-no-other-project.md#the-second-sweep-naming-no-other-project). Exceptions: placeholders in `config/examples/`,
  this repository's own slug in the install command, `.claude/mjolnir.yaml` and the documents, and cited
  public artifacts ([the window's reasons](docs/configuration-surface/18-the-window-is-a-resource-the-loop-spends.md#the-window-is-a-resource-the-loop-spends)). No skill or hook carries a value.
- **Two sessions never take the same item** — [the claim](plugins/mjolnir/config/schema/13-s10-branch-model.md#the-claim-on-a-work-item).
- **Nothing is deferred** — [the rule](plugins/mjolnir/config/schema/03-the-loop.md#nothing-is-deferred), [the gate](docs/single-source-of-truth/08-the-gate-on-the-change-nothing-is-deferred.md#the-gate-on-the-change-nothing-is-deferred).
- **Files keep a fixed prose width** — [the rule](plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#prose-line-width).
- **A file says what is true now, not how it got there** — [the rule](plugins/mjolnir/config/schema/03-the-loop.md#an-artifact-states-what-is-true-now),
  and `docs/` holds no history at all — [the check](docs/single-source-of-truth/19-an-artifact-states-what-is-true-now-held.md#an-artifact-states-what-is-true-now-held-on-the-lines-a-change-adds).
- **A code comment is added only where somebody asked for it or a tool reads it** — [the rule](plugins/mjolnir/config/schema/03-the-loop.md#a-comment-in-code-is-written-where-somebody-asked-for-it-or-a-tool-reads-it).
- **A change corrects the documents it makes wrong** — [the rule](plugins/mjolnir/config/schema/69-s62-the-documents-that-describe-what-a-project-does.md#62-the-documents-that-describe-what-a-project-does-kept-true-by-the-change-that-alters-them).
- **You are the only commit author** — [the rule](plugins/mjolnir/config/schema/09-s6-commit-behaviour.md#authorship-is-procedure-not-configuration).
- **No merge without a recorded approval** — [the guard](plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads).
- **A paid command asks first** — [the spend rule](plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without).
- **A live machine is never reached unasked** — [the live rule](plugins/mjolnir/config/schema/24-s21-a-command-that-could-open-a-session-on-a.md#21-a-command-that-could-open-a-session-on-a-live-machine).
- **Large output is bounded before it fills the context** — [the context rule](plugins/mjolnir/config/schema/25-s22-what-enters-the-window-bounded-where-the.md#22-what-enters-the-window-bounded-where-the-call-is-made).
- **Memory is written where the next session reads it** — [the memory rule](plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#25-the-memory-store-and-the-tree-a-save-may-refresh-it-from).

## Working on the toolkit itself

A plugin installed from GitHub is a clone, so edits to this tree reach no session. Register the tree
as the marketplace instead, at user scope:

```
claude plugin marketplace add /path/to/this/repo --scope user
claude plugin install mjolnir@mjolnir --scope user
claude plugin install mjolnir-orchestration@mjolnir --scope user   # optional
```

What those commands write, and which copy a session uses, is in
[`docs/working-on-the-toolkit.md`](docs/working-on-the-toolkit.md). Every change here goes through
the loop above, on [`.claude/mjolnir.yaml`](.claude/mjolnir.yaml). Two self-tests,
of the configuration reader and of the project-names check, fail where PyYAML has no C parser.

## Help and contributing

Questions and defects go to [the issue tracker](https://github.com/ragnor-rs/mjolnir/issues).
From a session in your own project, ask it to file a Mjolnir bug: you read the whole issue first,
and nothing is sent without your yes ([§ 14](plugins/mjolnir/config/schema/17-s14-what-a-role-holds-and-what-may-cross-the.md#no-figure-and-no-description-of-another-project-leaves-its-machine)).

### Who this page is written for

Whoever is deciding whether to adopt the toolkit; each claim links where it is stated or held. The
reply register [§ 8](plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role) fixes does not reach this page, whose
reader is chosen; its prose is held by whoever writes it.

## License

MIT. See [LICENSE](LICENSE).
