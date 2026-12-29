# Building itself with itself

[Work item #27](https://github.com/ragnor-rs/mjolnir/issues/27) asks this repository to run the loop
it ships, and requires every piece that could not be built that way to be named as hand-built. This
is that record.

What the loop carries here today is derived by the command in the last section, not listed here.

## The three pieces that could not use the loop

Each is something every role runs *through*, so no role could run before it existed.

| piece | landed | why nothing could have carried it |
|---|---|---|
| the configuration reader | `d5b001a`, [#75](https://github.com/ragnor-rs/mjolnir/pull/75) | every role resolves its project through this one reader, so until it existed there was no configuration for a role to read |
| the `github-issues` adapter | `4cd0e39`, [#116](https://github.com/ragnor-rs/mjolnir/pull/116) | every tracker operation a role performs goes through the port, and this repository's own tracker had nothing registered behind it |
| the first carrier of the issue loop, its starting half | `e9e8e0f`, [#107](https://github.com/ragnor-rs/mjolnir/pull/107) | the role that starts a work item cannot be started by the role that starts a work item |

The third row names the *issue* loop. The day-log carrier shipped in this repository's first
commit, `6410f34`, so the earliest carrier of any role of the loop was never hand-built in this
sense; it predates the loop it belongs to. It is also the one role whose measuring half is a script
this repository ships rather than procedure alone.

The port those operations go through is
[`schema.md § 3`](../plugins/mjolnir/config/schema/06-s3-tracker-port.md#3-tracker-port); the carrier each role is
addressed by is [`schema.md § 7`](../plugins/mjolnir/config/schema/10-s7-carrier.md#7-carrier).

The order was: the reader, then a long run of surface and gate work by hand, then the starting half
as a project-local prototype, then the finishing and filing roles — and the adapter landed *after*
all three carriers of the issue loop already existed. So the bootstrap is a phase rather than a
sequence of three, and the adapter is hand-built in the sense that mattered: nothing could file,
move or read an item through the port while the implementation behind it was being written.

## A carrier that exists is not evidence that it ran

A carrier can sit in the tree while item after item is started by hand, and nothing in the tree
would differ — the starting half landed with [#107](https://github.com/ragnor-rs/mjolnir/pull/107)
well before any of this.

Nothing in the tree records that distinction and no check holds it: whether a role was invoked or
performed by hand is a fact about a session's transcript rather than about the repository. So this
document speaks for the instances below and for no others, per
[`schema.md § 11`](../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish) —
an unstated limit reads later as coverage.

### The one item the loop ran whole on

[#134](https://github.com/ragnor-rs/mjolnir/issues/134) (*"The loop has never run whole on a single
item, and the record claims it for none"*) went through the shipped carriers and through nothing
else, and it is closed by [#135](https://github.com/ragnor-rs/mjolnir/pull/135) (*"Record the one
item the loop ran whole on, and what it did not touch"*). It was filed for that purpose:
[#27](https://github.com/ragnor-rs/mjolnir/issues/27) asks for one such instance.

**What ran.** Filing wrote the item, its label and its relation; starting ran the readiness gate
whole and took the claim by publishing the ref; finishing took the branch to an open change; the
reviewing role conducted the review and drove the gate; and a second finishing pass merged it. That
finishing is entered twice with the review between its passes, and what the second pass owes beyond
the merge, is [`schema.md § The loop`](../plugins/mjolnir/config/schema/03-the-loop.md#the-loop)'s.

These carriers are not the whole loop. Which roles this project carries is
[`schema.md § 7`](../plugins/mjolnir/config/schema/10-s7-carrier.md#7-carrier)'s facet, and the command in the
last section derives the set from it.

Two capabilities were absent as it ran, and each took the fallback
[`§ 3`](../plugins/mjolnir/config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)
states.

- `search_items` — absent from the plugin the session served rather than from this tracker. The
  implementation landed on #27's branch, which had not merged, and a plugin registered from a
  directory serves that directory's checked-out branch; so the filing role queried the capability,
  found it absent and asked before writing, which is exactly its stated fallback. The duplicate
  check is therefore reported as not performed by the role — the queries that *were* run came from
  the unmerged branch's own implementation and are named as separate evidence rather than as the
  role's check.
- `checklist_read` — absent because plain issues have no check-item object. The filing role
  therefore has no answer about #27's checklist, and the parent relation that governed #134's
  filing was established from #27's acceptance conditions in its body instead.

#27's own start was run through the starting role too, on the same day and before #134 existed: one
role, not the loop.

### The duplicate check, run against the live host

The `search_items` bullet above is why the filing role's duplicate check went **unperformed** as #134
ran. The implementation landed with [#136](https://github.com/ragnor-rs/mjolnir/pull/136), and the
check has since been run against the live host under
[#7](https://github.com/ragnor-rs/mjolnir/issues/7), the item that owns the filing role.

It was run for a real request: whether anything in this backlog
already owns *the reader does not hold `work_item.type.values`, `work_item.template.by_type` and
`work_item.type_branch_prefix` to each other*. The layers are the filing role's; the operation they
go through, in both the shapes this one needed, is
[`schema.md § 3`](../plugins/mjolnir/config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s.

| layer | what was asked | what it reached |
|---|---|---|
| the keyword axes | 11 queries, over the surface, action, object and symptom axes | 75 distinct items |
| the keyword-independent sweep | 4 sweeps with no terms at all, each bounded at 100 and none at its bound | 87 distinct items |
| the two together | — | 21 items the sweep reached that no keyword query did |

The outcome was no duplicate and nothing filed. The governing candidate was
[#99](https://github.com/ragnor-rs/mjolnir/issues/99) (*"A tracker block missing the keys its kind
requires is accepted"*), tiered Medium: the same defect class — a configuration this reader accepts
and should refuse — carried on a different key, so doing it leaves the request with everything still
to do.

**What this instance does not show**
([`schema.md § 11`](../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)).
The sweep is not what caught #99 — an action-axis query reached it as well — so this measures the
sweep *widening* coverage by 21 items, never the sweep being the only layer that could have found
the candidate that mattered. And the layers were driven through the port by hand under this item
rather than by the filing role being invoked.

### The cross-check that needed a configuration this repository does not have

The filing role holds an item's type against the template its body uses, and this repository carries
**neither** facet — both absent by decision, with the reasons the reader reports. So the mismatch
path had no configuration here to run against, and
[#114](https://github.com/ragnor-rs/mjolnir/pull/114) (*"File a work item from one copy, with the
duplicate search the richest copy had"*) recorded it as stated-but-unexercised when the role landed.

A probe skills root is enough to exercise it: this project's own configuration with the two facets
swapped in — a type over two values, and a `file` template with `by_type` and the `sections` map of
[`schema.md § 4.4`](../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#44-template) — resolves with both facets
carried and neither in the reader's `unavailable` list. Nothing in this repository's own
configuration was changed: a facet this project does not carry is still exercisable, and the absent
case stays the one that runs here.

One request body was typed twice, so a stop is attributable to the cross-check and to nothing else:
typed as the feature, whose template declares no reproduction, the body's reproduction section
put it against the defect template and the check **stopped**, naming both; typed as the defect, the
same body agreed with the template its type selects and the check **passed**. In the probe's prefix
map the two types take different prefixes, so the unstopped run would have branched a defect under
the feature's.

**What this instance does not show either**
([`schema.md § 11`](../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)).
The write was never entered on the passing run — the probe's tracker block still addresses this
backlog and a probe does not write to it — so this instance says nothing about filing. And it is the
role's prose performed and reported rather than a test asserting it.

## The absent facets this repository depends on

- **`day_log.ritual_retired` is stated empty on purpose.** Every command name in this
  repository's own transcripts is either on the shared script's closed bookkeeping list or is
  work — the loop's roles, this project's `close-out`, and the adoption check — so nothing
  bookkeeping has been retired here. Measured by reading the `<command-name>` tags out of the
  store. The reader names the emptiness, because the failure it guards is a total that is quietly
  *high*:
  a project whose history does carry a command it no longer has, and which says nothing, counts
  every one of those turns as work. The key is
  [`schema.md § 9`](../plugins/mjolnir/config/schema/12-s9-day-log.md#9-day-log)'s.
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
| `context.artifacts.max_age_minutes: 60` | The person left the figure to the session (2026-12-21, #841) |
| `environment.inherits` | Two paths every command needs, the temporary directory the day log is written under, and the two the harness gives a role: the plugin's location, and the directory for each user where the reply hook keeps its marker |
| `spend_guard.deny`, `live_guard.session_tools`, `context_guard.unbounded` and `command_position.launchers`, each `[]` | Every command here is a gate over its own tree: none spends money, opens a session on another machine or prints without bound. With those lists empty, a launcher has no command to hide |
| `already_run.operational_when`, left out | Nothing here can answer whether the host is able to run these jobs, so the host's own answer is the only one |
| `context_guard.result_limit_chars`, left out | The long results here are the ones a role is told to read whole, so none is replaced by its head and tail |
| `spend_guard.resume_bar_usd`, left out | A resume pays to write a prompt cache again and nothing else, which is not worth an interruption |
| `release.development.next: given` | The next milestone may be a patch or a minor version, so no rule names it. With none handed in, the step stops and asks |
| `release.announce.images` | Drawings and not recordings: a still image is read at a glance, and a person can look at it whole before it is public |
| `built_check.points: []` | Issues are filed against the code as it stands and taken within the day, so every issue would pay for a reading of a case nobody has measured here |
| `approach_ask.asked: never` | One person files, orders and merges, and reads the work at the merge question. A second stop would ask about a plan they wrote |
| `qa_batch.asked: never` | There is no running work for a person to try, and its one author reads every landing at the merge question |
| `try_it.target: none` | Nothing is deployed, so there is no target to start a change on |
| `open_questions.mode: ask` | Requests come from the person running the session, who answers in the same sitting |
| `practices.record`, outside `documents.files` | A script writes that file, and the governed documents are written by hand |

## What the loop carries here, derived

```bash
python3 plugins/mjolnir/skills/adoption/scripts/adoption.py <this checkout>:github-issues \
  --carriers <a map kept outside this repository> --adapter-item github-issues=27 --no-host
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
