## 57. The model and the reasoning effort a role runs at

What a role writes is read by every leg after it, and the level it was composed at cannot be read
back off the text. An item's body and a specification carry the acceptance condition the work is
built to, reviewed against and accepted on, so a weak reading there is paid for by every later leg.
This section states the level a role is configured to run at, what applies it where the harness
offers a carrier, and what a role says about the level it ran at.

### The keys a level is stated with

```yaml
levels:
  composing:
    model: opus                                           # default
    effort: inherit | low | medium | high | xhigh | max   # default: high
  stated:                    # absent: every role and agent keeps the default the table below gives
    - role: "<a role's key>"             # or `agent`, never both
      model: "<a model, as below>"
      effort: high
  radius:                    # what a change can break, read before a dispatch (below)
    mode: none | read                  # suggested: read
    absent_reason: "…"                 # in place of mode: why no change's radius is read
    guarded: ["<a glob>"]              # required_when: levels.radius.mode = read
    irreversible: ["<a glob>"]         # required_when: levels.radius.mode = read
    uncounted: ["<a glob>"]            # default: []
    dependents:
      small: 5                         # default
      large: 20                        # default
```

| who | the level where the project states nothing |
|---|---|
| the composing roles: the filing role (`file`), and a specification role where [§ 36](39-s36-a-skill-that-is-no-leg-of-the-loop-and.md#36-a-skill-that-is-no-leg-of-the-loop-and-why-none-is-carried-here) admits one | `levels.composing`, which reads `opus` and `high` unless the project states other values |
| the agent `critic` | `opus` and `medium` |
| the agent `planner` | `opus` and `high` |
| the agent `researcher` | `sonnet` and `medium` |
| the agent `test-writer` | `opus` and `high` |
| the agent `web-reader` | `sonnet` and `medium` |
| every other role | `inherit` for both, the session's own level |

An agent's row is its level wherever the project states nothing for it, read by the carrier and
passed as its dispatch's arguments, so a row below the session's family is the toolkit's stated
lowering and one above it asks the go stated under *What a role does with its level*. The rows
follow the work each agent does, read against what the model maker's guidance gives each family and
effort for. A critic's judgement is what a change is held to, which puts it on `opus`. It is
dispatched again for each reading of a change, so it runs at `medium`, the effort that guidance
starts the family at, and a project that measures a gain worth a higher effort's cost states an
entry. The test writer's tests are what the implementation is judged against, so it is placed like
composing work. The planner composes the implementation plan every later leg is built to and
reviewed against
([§ 47](50-s47-an-items-research-and-the-read-only.md#the-design-stage-and-its-order)), so it is
placed like composing work too; a project whose measurement says otherwise for its executor states
an entry. The researcher and the web reader each answer a question their brief bounds, and report to
a role that writes at its own level. That is the well-scoped agent work the guidance gives `sonnet`,
at the effort it starts that family at, which puts them on `sonnet` at `medium`. The readings behind
each row are in
[the reasons](../../../../docs/configuration-surface/74-the-level-a-role-runs-at-and-what-the.md#the-level-a-role-runs-at-and-what-the-harness-lets-a-plugin-set).
Setup writes the five rows out into the configuration it proposes, each half a value, so a reader of
the file sees each agent's level, a lowering included, and never an absence.

An entry of `stated` names one role by its key or one agent by its name, and states a `model`, an
`effort` or both. A role's key is the one its skill declares under *What this carrier is*, or one
[§ 7](10-s7-carrier.md#7-carrier)'s `carriers` maps, and is not the skill's own name: the filing role's is `file`.
What an entry leaves out stays at the default the table gives that role or agent, an agent's row
included, and the entry takes precedence over the row for the half it states. So a project raises
or lowers anything, and ⛔ **lowering a composing role is a value a reader of the configuration can
see**, in `levels.composing` or in an entry, never an absence.

```yaml
levels:
  stated:
    role:   "<a role's key>"
    agent:  "<an agent the toolkit ships>"
    part:   edits
    model:  "<`strongest`, `inherit`, a model alias, or a model's full name>"
    effort: inherit | low | medium | high | xhigh | max
    fixed:  "<true, on the planner or the critic: no radius moves it>"
```

**An entry may name a part of a role**, with `part`, and states that part's level apart from the
role's. One part exists: `edits` of `implement`, the work the role table under *What a role does
with its level* puts in the agent — the edits in the item's tree and the local runs that drive
them. The part reads the role's level, and the part's entry takes precedence for each half it
states. An entry naming the part never moves the role as a whole, and the role's own entry still
governs everything the session keeps. Where no entry names the part, it is the role's level and
nothing more, so a project stating nothing for it dispatches nothing for it.

⛔ **The reader refuses at load** an entry naming neither a `role` nor an `agent`, or both; an
`agent` the toolkit does not ship, or a `role` that is no role's key; an entry stating neither a
`model` nor an `effort`; an empty `model`; a half of `levels.composing` written with no value; a
`fixed` that is not a boolean, or one stated for anything but the agents a radius moves; a
`part` on an agent, on a role that has no parts, or naming a part the role does not have; and one
role, one agent or one part of a role stated twice.

### A model is named by its family, and what `strongest` reads

⛔ **This surface and its defaults carry no model's full name and no version.** A name pinned here
becomes the second-best model the day a better one ships, with nothing to report it. The default
names a family by its alias, `opus`. The harness gives an alias a model of that family and moves it
as newer ones ship, except that a dispatch from a session already on the family runs on the
session's own version. The carrier reads a model's family as the family word its name contains, and
ranks families through an order, strongest first.

| the session's model, against a family alias such as `opus` | what it reads |
|---|---|
| of that family | held |
| of a family lower in the order | below, and the role composes in an agent dispatched on that family, as stated under the next heading but one |
| of a family higher in the order | above: a role's check holds it, and a dispatch the role makes names no model, since a dispatch never lowers a half. An agent or a leg stated at that alias is dispatched on it: an agent's row is the toolkit's stated lowering, and an entry the project's. So is a part of a role an entry states at that alias, the one lowering a role's own check dispatches |
| of a family the order does not hold | **unranked**: held, never dispatched away from, and a dispatch names no model, which a stated alias lists as not applied. A family newer than the order is used as it is, with no edit to the toolkit |

A project may state `strongest`, which reads the order's head and is otherwise the same table: a
session on the head holds it, one lower is below it, and an unranked one is held. ⚠️ The head is
the highest price class, and what it costs and how it bills are the measurement's, linked below. A
project that wants one
model states its alias or its full name, in its own configuration; a full name is held only by that
name.

The default is `opus` at `high` because an item body is work where verification matters and edge
cases are likely, which is what the model maker's guidance gives `high` for, and is not an agent
session that runs for hours, which is what it gives the top family for. Its guidance starts most
work on Opus and moves to the top family only where Opus at `xhigh` or `max` still falls short. It
starts Opus at `medium` and takes a higher effort where the gain is worth the cost. The default
judges that it is for a text every later leg pays for, and no measurement stands behind that
judgement. The guidance calibrates effort per model, so a level read off one model's guidance says
nothing of another's, a newer model of the same family included. A project that wants more states
it. The sources behind the default are in
[the reasons](../../../../docs/configuration-surface/74-the-level-a-role-runs-at-and-what-the.md#the-level-a-role-runs-at-and-what-the-harness-lets-a-plugin-set).

### A level follows what the change can break

A change's **radius** is how much it can break. Where a project states `levels.radius.mode: read`,
the planner's effort, the diff critic's effort and the number of diff critics follow it, and so do
[the end-to-end scenarios run before the change is
opened](34-s31-test-tiers--what-each-one-needs-before.md#how-many-scenarios-run-by-how-much-the-change-can-break), so a small
change costs less and a change much else rests on is read harder. Which checks run follows it too
where [§ 2's
`selection`](05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them)
is on. `none`, and a project that states
no mode, reads nothing, and every dispatch carries the arguments it carried before the key.

| Radius | What reads it |
|---|---|
| `large` | a touched path matches a glob under `guarded` or `irreversible`, or one touched file has at least `dependents.large` dependents |
| `small` | every signal was read, no path matched, and no touched file has more than `dependents.small` dependents |
| `medium` | everything else. ⛔ A signal that could not be read is named, and the reading is then never `small` |

| Radius | The planner's effort | The diff critic's effort | Diff critics |
|---|---|---|---|
| `small` | one step down | as configured | [`critics`](49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps) |
| `medium` | as configured | as configured | `critics` |
| `large` | one step up | one step up | `critics`, and never fewer than two |

- **No model moves, and no other agent does.** A step is one along the efforts the keys above
  allow. An effort already at that end stays, and one that reads `inherit` has no step to take.
- **An entry stating `fixed: true` keeps its agent as configured** at every radius. On the critic it
  holds the number of critics too.
- The output of the reading says what did not move, and why.
- A model above the session's family is asked about as at any other dispatch, whatever the radius.
- ⛔ **The size of a change is no signal.** One line in a file everything reads can break more than
  a new page can.

**`guarded`** names what a mistake in lets through: a guard, a permission, a merge or a claim. The
merge policy (§ 49) admits no change to a file it names.
**`irreversible`** names what cannot be taken back once it runs: a release, a migration, a write to
live data. Each is a list of globs over whole paths from the repository's top, `**` crossing
directories, and `[]` is a project's statement that it has none.

**A file's dependents are the tracked files that name it**: by its path, by its file name where no
other tracked file carries that name, or, for a language read by name, in an import. A file
under `uncounted` counts neither way: it is no file's dependent, and its own are not read. That is
for the documents that name every file and are named by many, and that nothing runs on.

| A touched file | How its dependents are read |
|---|---|
| Python; JavaScript and TypeScript, with the component files that import like them | by path, by file name and by import |
| a document, a data or configuration file, a shell script, a style sheet, a query, a page | by path and by file name |
| any other kind; one whose file name another tracked file carries too; a package's entry file, `__init__` or `index` | by what names it, and named as unread, since others may reach it another way. The count can still make the reading `large` |
| one the search failed or ran out of time on | unread, and named |

**The radius is read at three points, and the largest reading taken for the item stands**, so an
estimate can only be raised:

| Point | What the touched files are read from | What it decides |
|---|---|---|
| `item`, before the planner is dispatched | the files the item's text names, one it will add included | the planner's effort |
| `plan`, once the implementation plan is kept | the files the plan names | nothing by itself: the planner is not run again |
| `diff`, before the end-to-end scenarios run, before the diff critic is dispatched, and after every push of a fix | the paths the change touches, both of a renamed one | which scenarios run, the diff critic's effort and how many run |

Where `selection` is on, the pass before a push reads the pushed commit as well, and takes the larger
of that and the readings kept for the item.

⛔ **A review ends only at the radius the last push reads.** Where it is larger than the one the
critics ran at, the missing critic, or one at the higher effort, runs before the review ends.

The reading is kept beside the item's research
([§ 47](50-s47-an-items-research-and-the-read-only.md#47-an-items-research-and-the-read-only-workers-it-may-be-handed-to)),
and the reply and the change's body carry its `line` as printed: the radius, the point and the files
it was read from, every reading that was raised, every unread signal, and the level each agent ran
at.

### What applies a level, place by place

| where the role or agent runs | what applies its level | what does not |
|---|---|---|
| a role in the session's own window | **nothing, in the window itself.** The role reads what the session is on and, where it falls short, runs its composing work in an agent it dispatches at the level, as stated under the next heading. ⛔ The session's own level is never asked of the person | a skill's own front matter: it is one value for every project that installs the plugin, its `model` is not applied where one role enters the next, and the surfaces that take a skill by upload refuse a skill carrying either key |
| an agent the toolkit ships, or a role run as a dispatched leg ([§ 50](53-s50-an-items-legs-run-as-one-pipeline-and.md#50-an-items-legs-run-as-one-pipeline-and-the-session-that-owns-it)) | the `model` and `effort` arguments of the dispatch | an agent definition's own front matter, for the first reason above. A dispatch takes a family alias for its model, so a full name is reported as not applied |
| a surface that runs skills with no model or effort setting | nothing, and the level is reported **unread** where it cannot be read | |

⛔ **So the core plugin's skills and agent definitions carry no `model` and no `effort` line**, and
the carrier's suite fails on one. That is also what keeps the core plugin installable wherever it
installs without this section.

### What a role does with its level

**A role in the session's own window, whose level reads other than `inherit` for either half, reads
the session before it composes anything:**

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/levels.py" check --role <the role's key> \
  --model "<the model the harness told this session it runs on>"
```

| Exit | What it read | What the role does |
|---|---|---|
| 0 | the session is at or above the level, or of an unranked family, unless a part's entry states the level it is above, which is exit 3; or it falls short only of a half no dispatch can carry — a model stated by its full name, or a half a setting of the harness overrides — which its `report` names; or the `--answer` handed back chose composing in this session, or leaves no half to dispatch for | composes in the window, and a `report` line naming a shortfall goes in its reply; where an answer chose it, the reply carries `ran_at_session` and says the person chose it |
| 3 | the session falls short of a half a dispatch can carry: a model of a lower family than the family or alias stated, or an effort below the one stated. Or, read with `--part`, the session is above a half the part's entry states, the one lowering under the next paragraph but one. A half that could not be read does not stop it. The dispatch names no family above the session's, or one a go given in this session covers | runs its composing work in an agent dispatched with the arguments under `dispatch`, as the table below divides the role, and keeps the rest in the window |
| 4 | a half of the level could not be read, an effort word the carrier's order does not hold included, and nothing is dispatched | composes in the window, and its reply says which half went unread |
| 5 | the dispatch would name a model family above the session's, and no go given in this session covers it. Nothing is dispatched, and `question` carries the ask | puts `question` through the harness's question tool as printed, then runs `check` again with `--answer` and the `answer` of the option answered, and acts on that exit |
| any other exit | the carrier failed | a stop, reported as it printed it |

⛔ **A dispatch raises and never lowers.** Its arguments are the ones `dispatch` prints for the
role, less any half the session is already above, any half of the session that went unread, and
any half the session already holds. Such a half carries no argument, so the agent inherits the
session's. The `report` says which of the first two it was: a session of an unranked family whose
model nobody read is never dispatched away from. So a session on the stated family short of the
effort alone dispatches carrying the effort alone.

⛔ **The one exception is a part of a role a project states lower than the session**, which
implement's edits alone can be. `check --role implement --part edits` dispatches where the session
is above a half the part's entry states, and the dispatch carries every half that entry states,
so the edits run at the stated level and not at the session's. A model nobody read is still never
named. No other role's check dispatches a lowering: a role or a whole-role entry stated below the
session is held by the session, as above.

⛔ **No role asks the person to change the session's model or effort.** The person's direction on
2026-12-15: a level is raised by launching an agent at it, never by moving the window the person is
working in. A role does not change the session either.

**The one go a level asks for is a dispatch on a model family above the session's.** Such a
dispatch is a higher price class per token, and a dispatch on the order's head can bill to usage
credits instead of the plan's included limits, so it can draw on another budget than the
session's. The person ruled on 2026-12-15 that this dispatch, and no other, needs their go. It is
one of the gos
[§ The loop → A go is asked for in the pass](03-the-loop.md#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out)
names, and not
[§ 19](22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without)'s:
a dispatch is an agent call rather than a shell command, and its level comes from this facet,
which no `deny` entry can name.

- **What asks.** A dispatch whose `model` argument names a family above the session's in the
  carrier's family order, with no go covering it. A session whose model went unread is not read
  as holding the family, so the question is put and says the model went unread.
- **What asks nothing.** A dispatch carrying no `model` argument (`inherit`, which no shipped agent
  reads unless a project states it), one naming the session's family or a lower one, one over a
  session of a family the order does not hold, and one that raises only the effort. An effort
  raise is named in the `report`. A deeper round's dispatch raises the effort one step above the
  last round's with `dispatch --raise-effort`, and that raise names no model
  ([§ 47](50-s47-an-items-research-and-the-read-only.md#a-deeper-round-after-every-proposal-is-rejected)).
- ⛔ **The carrier composes the question**, and the role puts it as printed and writes no wording
  of its own. Its options are: the configured level, naming the family and the effort and that it
  is a higher price class, with the usage-credits line where the family is the order's head; a
  cheaper family still above the session's where the order holds one, or otherwise the session's
  own family at the configured effort, left out where that is the session's own level; and
  composing in this session at its own level, or for an agent or a leg, a dispatch with no level
  argument. ⛔ The question carries no price figure and no
  model's full name: the price class is read from the order, and the figure is the model maker's
  pricing page, which the carrier links.
- ⛔ **Silence or a decline dispatches no higher family.** The role goes on as under the last
  option, whose `answer` the question prints as `on_no_answer`.
- **A go holds for the rest of the session**, for the role or the agent it was given for, at the
  family it named or a lower one. It is the conversation's, as
  [*A go already given covers the act*](03-the-loop.md#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out)
  states, and no store holds it. The role hands the answered option's `answer` to every later
  `check` or `dispatch` for the same role or agent with `--answer`, and the carrier asks nothing
  for a dispatch inside it: the filing role's second stage, each confirmed item's draft, and a
  draft dispatched again after an answer. It is asked again only where a dispatch would name a
  family above the one the go was asked about. A decline is held the same way, so it is not
  asked again. A window compacted past the go asks again, which is the safe direction.

**What runs in the agent and what stays in the window.** An agent can be given a level and can
write text; it cannot put a question to the person, and a write it made outside the tree would be
one the session did not read before it landed. So the split is the same for every role: the agent
reads and drafts, the session asks and writes.

| role, by key | the composing agent, dispatched at the level | the session keeps |
|---|---|---|
| `file` | in two stages with the person's confirmation and the session's searches between them: first the split of the request into units, then, once per confirmed unit, the duplicate judgement on the candidates the searches returned, the relationships, and the title and body, each returned as drafts | asking for the request, every confirmation and every question of the role, the searches and every write to the tracker, and the report |
| `implement` | the design stage's steps 1 to 3 in `mjolnir:planner`, dispatched at the planner's own row on every item ([§ 47](50-s47-an-items-research-and-the-read-only.md#the-design-stage-and-its-order)); and, where the session falls short of the role's level, the work in the item's tree: the edits and the local runs that drive them, with the tree named as the one it works from ([§ 10](13-s10-branch-model.md#what-entering-a-tree-does-to-the-agents-a-session-dispatched)). That work is the `edits` part, dispatched too where the project states it below the session's level | every question, the planner's included, and a fresh planner dispatched with each answer; § 43's go on the approach; the project's practice record; the ledger's and the critics' dispatches; and every write to the tracker or the host |
| `review` | reading the change and its conversation, the findings, and the fixes in the change's tree | every thread answered on the host, every push, every question, and the record of who verified what |
| any other role | the text the role writes — a report, a body, an entry, a changelog — drafted from what the session read | every carrier that writes outside the tree, every commit and push, and every question |

⛔ **The agent is a fresh dispatch and never a fork.** A fork keeps the conversation and always
runs at its parent's level, so it cannot carry one. A fresh agent sees none of the conversation, so
the brief carries what the conversation settled: the request as the person gave it, every reading
the session took that the drafts depend on, the decisions already made, and the rules of the role
the drafts are held to. What comes back is drafts. The session reads them before acting on any of
them and puts each question they raise to the person itself.

**Where the harness does not make the dispatch** — no agent tool in the session, a model alias it
refuses, an effort a setting of its own overrides — the role composes in the window at the
session's level. Nothing further is asked: a go already given stands, and no question asks the
person to change the session. Its reply carries the `ran_at_session` line in place of `ran_at`,
and a line naming what refused the dispatch.

**A role that dispatches an agent the toolkit ships, or a leg, asks for the dispatch's arguments
and passes them as they came back:**

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/levels.py" dispatch --agent <its name> \
  --model "<the model the harness told this session it runs on>"
```

The model is handed over on every call: it is what tells a session on an unranked family from
one on a family the order holds, and a call made without it says in its `report` that the model
went unread. So is `--answer`, wherever a go was given in this session for the same agent or leg.
`dispatch` exits 5 where the dispatch would name a family above the session's with no go covering
it, printing no argument and the `question`, which the role puts and answers exactly as for
`check`'s exit 5.

`--role` in place of `--agent` answers for a leg the session dispatches itself, which is
`orchestration.item: subagents`. ⚠️ A leg a workflow runs carries no level: the option a workflow
script names a model by is not documented, so under `workflow` every leg runs at the level the
workflow inherits, and the session starting it says so in its reply where a leg's role is stated
at another. Where the carrier prints no argument the dispatch carries none, which is the session's
own level. Each line under `unapplied` names a half the dispatch
cannot carry or the harness is set to override, and goes in the role's reply.

⛔ **A role says what it ran at, read from the dispatch or the session and never from the
configuration.** The composing role's reply carries the `ran_at` line `check` printed: the model
and the effort the composing work ran at, each read from the dispatch's arguments where an agent
was dispatched and from the session otherwise, with where each was read from. Where nothing was
dispatched, or the harness refused the dispatch, it carries `ran_at_session` instead. Where that
differs from the level stated, because no dispatch could carry a half or the harness overrode it,
the reply says so. ⛔ A half that could not be read is reported **unread**, never as the configured
one ([§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)).

### What the levels carrier holds

`plugins/mjolnir/scripts/levels.py` is the one carrier:

| Operation | What it does | Exits |
|---|---|---|
| `for` | prints the level one role or agent is configured at, and where each half came from | 0 |
| `check` | reads the session against one role's level, or one part's with `--part`, and prints the dispatch the role composes in where it falls short, or where a part is stated lower, or the question put first | 0, 3, 4 and 5, as the table above |
| `dispatch` | prints the arguments a dispatch of one agent or leg carries, or the question put first. `--radius` moves the effort as the section on the radius states, and moves nothing where the mode is not `read` | 0 and 5 |
| `radius read` | reads the change at one point, keeps the reading and prints the one that stands, with the number of diff critics and the line the reply carries | 0, and 3 where the mode is not `read` |
| `radius show` | prints the reading that stands for the item | 0; 1 where none is kept; 3 where the mode is not `read` |

Every operation exits 2 where the configuration could not be read or the command line was refused,
an `--answer` token no option printed included. The family order, how a session's level is read,
which settings of the harness override a dispatch, the question's wording and the pricing page it
links are the carrier's, stated at the functions that hold them.
