# The facets this repository states as absent, and what the loop carries here

This repository runs the loop it ships. This document states which facets of its own configuration
are absent and why, and the command that derives what the loop carries here. That set is derived by
the command in the last section, not listed.

## A carrier that exists is not evidence that it ran

A carrier can sit in the tree while item after item is started by hand, and nothing in the tree
would differ. Nothing in the tree records that distinction and no check holds it: whether a role was
invoked or performed by hand is a fact about a session's transcript rather than about the
repository. So neither this document nor the command below speaks for it, and it is stated here per
[`schema.md § 11`](../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish) —
an unstated limit reads later as coverage.

Which roles this project carries is
[`schema.md § 7`](../plugins/mjolnir/config/schema/10-s7-carrier.md#7-carrier)'s facet, and every
tracker operation a role performs goes through the port of
[`schema.md § 3`](../plugins/mjolnir/config/schema/06-s3-tracker-port.md#3-tracker-port).

## The absent facets this repository depends on

- **`day_log.ritual_retired` is stated empty on purpose.** Every command name in this
  repository's own transcripts is either on the shared script's closed bookkeeping list or is
  work — the loop's roles and the adoption check — so nothing bookkeeping is retired here. The
  reader names the emptiness, because the failure it guards is a total that is quietly *high*:
  a project whose history does carry a command it does not have any more, and which says nothing,
  counts every one of those turns as work. The key is
  [`schema.md § 9`](../plugins/mjolnir/config/schema/12-s9-day-log.md#9-day-log)'s.
- **`work_item.type` and `work_item.template` are both absent.** Work here is classified by the part
  of the toolkit it touches, and every issue states its outcome and its acceptance check without a
  template. So the filing role's check of an item's type against the template its body uses has no
  subject here. The facets are
  [`schema.md § 4.4`](../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#44-template)'s and
  its neighbours'.
- **This project's tracker has no `in_flight` status at all**, because plain issues are open or
  closed. So *an absent status role is legitimate* is a property the toolkit's own repository runs
  on, and
  [`schema.md § 4.2`](../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer)
  is where the roles are stated.
- **Every issue here is planned into a GitHub milestone, one per version**, which the issue
  carries natively, and several are open at once with none marked current. So the ordering record
  is that grouping, and the order between the milestones is a stated sequence: GitHub orders
  milestones only by due date, and these carry none. What is takeable next is the milestones in
  that order, then the dependency graph and the tier inside each. A new issue goes into the first
  open milestone of that order, with no question, unless its request names another. It is asked
  about where an open milestone is missing from the order, where every issue of the first one is
  closed, and where the tracker could not be read. A milestone is opened with
  `close_out.py --create --in <value>`, which writes its place in `ordering.record.sequence` first,
  and one that is renamed is renamed there too: while an open one is missing,
  `close_out.py --queue` prints no issue of any milestone. *A project that plans in no grouping* is
  therefore exercised by the suites' fixtures rather than by this repository. The keys are
  [`schema.md § 4.8`](../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)'s
  and
  [`§ 40`](../plugins/mjolnir/config/schema/43-s40-the-record-a-projects-ordering-is-kept.md#the-order-between-groupings-and-what-a-pass-over-them-reports)'s.

### Why a setting here has the value it has

`.claude/mjolnir.yaml` holds settings and no comments. This table keeps the reasons that no other
document states.

| Setting | Reason |
|---|---|
| `work_item.priority` | A tier says that a project outside this one depends on the issue. No role can work that out, so the ordering person writes it and a role reports the tier it would suggest. An issue with no tier is unranked, not low |
| `reversals`, one edge | An issue found undelivered after it landed is reopened. With two statuses, a claim given up and a rejected acceptance move an issue nowhere else |
| `done`, with no `human_verification` | What ships is text and the scripts that hold it, so there is no running application for a person to drive. The host's own runs are the verification |
| `checks_local: []` and `already_run.never_guard: []` | Each is empty because it was looked at: every check has a workflow, and none of them changes anything |
| `commit.staging: explicit`, for each role | Every commit, the bookkeeping one included, reaches a pull request on an issue's branch |
| `branch_model.mechanics: null` | A tree needs no dependency install, asset copy, port or container, and nothing is torn down |
| `branch_model.regenerable` | The two ignored paths a tree gets by being worked in, each written again by the next run that needs it. `.claude/worktrees/` is ignored too and is left out on purpose: nothing writes a tree again, so a tree holding another is kept and reported |
| `branch_model.exclusive_resources`, one entry | One full pass of the checks a push starts runs at a time on the machine, and the others wait in line: a pass takes half the processors and does not count the passes of other sessions. A check run by itself with `--check` takes no place, and neither does a self-test started directly. A pass its own command puts in the background with `&` gives its place back at once, so the harness's background option is used. Another project on the machine joins the line by stating the same `shared_as` |
| The commands and patterns of that entry | The interpreter is written `./python3`, which matches it at any path, because `Names no other project` reads the bare word as a project's own value. The version named beside it is the one `.python-version` states. The spaces the patterns admit in a path stand where a command substitution was |
| `context.artifacts.max_age_minutes: 60` | It applies to work no issue holds: a stop leaving some that no save from the last hour covers is blocked once |
| `environment.inherits` | Two paths every command needs, the temporary directory the day log is written under, and the two the harness gives a role: the plugin's location, and the directory for each user where the reply hook keeps its marker |
| `spend_guard.deny`, `live_guard.session_tools`, `context_guard.unbounded` and `command_position.launchers`, each `[]` | Every command here is a gate over its own tree: none spends money, opens a session on another machine or prints without bound. With those lists empty, a launcher has no command to hide |
| `already_run.operational_when`, left out | Nothing here can answer whether the host is able to run these jobs, so the host's own answer is the only one |
| `context_guard.result_limit_chars`, left out | The long results here are the ones a role is told to read whole, so none is replaced by its head and tail |
| `spend_guard.resume_bar_usd`, left out | A resume pays to write a prompt cache again and nothing else, which is not worth an interruption |
| `release.development.next: given` | The next milestone may be a patch or a minor version, so no rule names it. With none handed in, the step stops and asks |
| `release.announce.images` | Drawings and not recordings: a still image is read at a glance, and a person can look at it whole before it is public |
| `built_check.points: []` | Issues are filed against the code as it stands and taken within the day, so every issue would pay for a reading of a case that is not known to occur here |
| `approach_ask.asked: never` | One person files and orders the work, and each design question is put to them before the first edit. A second stop would ask about a plan that follows their answers |
| `qa_batch.asked: never` | There is no running work for a person to try: what a change does here is shown by its tests and its checks |
| `merge.mode: auto_when_proven` and `contract.scope: item` | What a change does here is read by commands, so a person's yes adds nothing to a proven one. The proof is read for each criterion of the issue, which needs its ledger |
| `try_it.target: none` | Nothing is deployed, so there is no target to start a change on |
| `open_questions.mode: ask` | Requests come from the person running the session, who answers in the same sitting |
| `practices.record`, outside `documents.files` | A script writes that file, and the governed documents are written by hand |

## Which checks a change starts here, and what they cost

A change starts the checks it can break, by `host.selection` in `.claude/mjolnir.yaml` and the list
of files each check states there. `Names no other project` and `Nothing deferred` read the whole
repository or the pull request, and `Check lists` has to see a new file, so these three state no list
and always run. A push to `main` or to a release branch starts every check.

`tools/check_lists.py write` runs each check, works out the files it watches, and writes the lists
into the configuration and the filters into the workflows. With `--check` it runs one of them. An
entry a person added stays. It names each file no check reads, and a person decides whether that
file belongs under `read_by_none` or in a list. The `Check lists` check then holds the lists. The
files `write` cannot see are the ones that make the Python the checks run in, such as
`.python-version`: a person puts them under `watched_by_all`.

| What a change needs | What is done |
|---|---|
| A check starts to read or import a file its list lacks | `python3 tools/check_lists.py write --check "<the check>"` |
| A check that reads the files a change touches, whichever they are | A person puts a pattern for them in its list, because `write` sees one change only |
| A new file that no check reads | It goes under `read_by_none` |
| A new check | Its entry is written without a list, then the same command writes one. In a job several checks share, the condition of its step names it |

Five of the shared jobs select their checks in the last step of their setup. `Checks without
packages` runs all of its checks once one of them is needed, because the selection needs PyYAML and
that job installs nothing.

What the checks cost before a push is read from the records kept in the clone, by the radius of the
change:

```bash
python3 plugins/mjolnir/scripts/local_checks.py figures
```

## What the loop carries here, derived

```bash
python3 plugins/mjolnir/skills/adoption/scripts/adoption.py <this checkout>:github-issues \
  --carriers <a map kept outside this repository> --no-host
```

It reads the loop's size off the surface, then reports which roles the plugin ships, which ones this
project carries locally, and which of those are still unshipped — the target is an argument, so the
command above names this checkout rather than carrying a path, and so is the map saying what each
carrier on that checkout's disk is.

The map is a per-project fact, so running the command needs a file this repository does not hold.
What is held here is the half that needs no target at all — the shipped carriers' own declarations
and the loop's size — and the `Adoption check` run holds it.

No figure it prints is copied into this document. The loop is stated once, in
[`schema.md § The loop`](../plugins/mjolnir/config/schema/03-the-loop.md#the-loop).
