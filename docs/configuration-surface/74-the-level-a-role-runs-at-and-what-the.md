## The level a role runs at, and what the harness lets a plugin set

**No role stated the model or the reasoning effort it ran at, so an item's body or a specification
was composed at whatever the session happened to be on** (#622). Claude Code's default effort is
`medium` on each of its current model families, read on 2026-12-22, one level under the `high` the
model maker gives work where verification matters, and nothing downstream can tell what a body was
composed at. The rule is
[`schema.md § 57`](../../plugins/mjolnir/config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#57-the-model-and-the-reasoning-effort-a-role-runs-at).

**What the harness offers, per carrier**, which is what
[`schema.md § 57 → What applies a level`](../../plugins/mjolnir/config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#what-applies-a-level-place-by-place)
rests on. Read on 2026-12-14 from Claude Code's documentation
(`code.claude.com/docs/en`: `skills`, `sub-agents`, `model-config`, `hooks`, `workflows`), and
measured the same day on Claude Code 2.1.326 where the row says so.

| Carrier | Model | Effort | What it cannot do |
|---|---|---|---|
| a skill's own front matter | documented: applied for the turn when the person types the skill's name, and "when Claude runs the skill, the session keeps its model" | documented: applied for the rest of the turn | it is one value for every project that installs the plugin. A skill taken by upload accepts six keys and fails "with a hard error" on any other, these two included |
| an agent definition's front matter | documented: an alias, a full name or `inherit` | documented | one value for every project. The documentation lists three keys a plugin's agent ignores and these two are not among them, and it does not say outright that they are honoured |
| the arguments of a dispatch | documented: an alias only, never a full name, and it takes precedence over the definition | documented, for an agent that is not a fork | a fork keeps the whole conversation and always runs at its parent's level. `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` makes the harness ignore the model, and `CLAUDE_CODE_EFFORT_LEVEL` overrides every effort setting |
| a workflow script's agent call | documented: a model the script names counts as the dispatch's | not documented | the option's name is not documented |
| claude.ai and Cowork | not documented as doing anything | not documented as doing anything | |

- **Nothing sets the level of a role running in the session's own window from a project's
  configuration.** Front matter is the plugin's and not the project's, and its model half is not
  applied where one role enters the next, which is how every leg after the first is entered. So a
  role short of its level composes in a dispatched agent, which can be given a level, and the
  person is never asked to switch the session. The person ruled that on 2026-12-15 (#655), after
  an ask to raise the session put the toolkit's configuration in front of the work. It is at
  [`schema.md § 57 → What a role does`](../../plugins/mjolnir/config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#what-a-role-does-with-its-level).
  The agent loses the conversation the body is composed from, so its brief carries what the
  conversation settled. A fork keeps the conversation and cannot be given a level.
- **A dispatch on a family above the session's asks first** (#662). The drafting pass measured
  below dispatched on the order's head with nothing asked, and the pricing and usage-credits
  readings under *The default* below are why that dispatch can cost more and draw on another
  budget. The person ruled on 2026-12-15 that a dispatch naming a family above the session's needs
  their go, and that an effort raise on the session's own family does not. The question is the
  carrier's, carries no figure and links the pricing page, at
  [`schema.md § 57 → What a role does`](../../plugins/mjolnir/config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#what-a-role-does-with-its-level).
- **Reading the level back.** Measured: the shell a role's command runs in holds `CLAUDE_EFFORT`,
  which read `medium` in a session at the default, and holds no variable for the model. The
  documentation states the variable for hooks; that it follows a change of effort made during a
  session was not measured. Measured: each assistant record of a session's transcript carries
  `message.model` and an `effort` beside the message. That is not a documented format, so the
  carrier reads a transcript carrying neither as unread. The model is otherwise the one the
  harness tells the session it runs on, which the role hands over.
- **The default is `opus` at `high`**, at
  [`schema.md § 57 → The keys`](../../plugins/mjolnir/config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#the-keys-a-level-is-stated-with).
  The person ruled it on 2026-12-15 (#663). It rests on these readings of 2026-12-22, each of a page
  that covers Opus 5.6 and Sonnet 5.6, the models the `opus` and `sonnet` aliases give on the
  Anthropic API:
  - [Choosing a model](https://platform.claude.com/docs/en/about-claude/models/choosing-a-model):
    "Most workloads start with Claude Opus 5.6." Move to the top family only "If your evals at
    `xhigh` or `max` effort still fall short on demanding reasoning or long-horizon agentic work".
    That page gives the top family for "Agent sessions that run for hours, multistep deep research,
    analysis carried through to a finished document, spreadsheet, or deck", and says "Tuning effort
    often works better than switching models."
  - [Effort](https://platform.claude.com/docs/en/build-with-claude/effort): for Opus 5.6 and for
    Sonnet 5.6, "Start with `medium`, the default." For Opus 5.6, "Use a higher level where the gain
    in quality is worth the cost." For each, "Retest your effort level", since a level does not
    produce the same amount of thinking as on the model before it.
  - [Model configuration](https://code.claude.com/docs/en/model-config): `high` is for "Work where
    verification matters or edge cases are likely", and `xhigh` is "Deeper reasoning at higher token
    spend". `max` "is prone to overthinking". "The effort scale is calibrated per model". Depending
    on plan and seat tier, the top family "can bill to usage credits instead of drawing on your
    plan's included limits".
  - [Pricing](https://platform.claude.com/docs/en/about-claude/pricing): per million input and
    output tokens, Fable 5.2 costs $8 and $40, Opus 5.6 $4 and $20, Sonnet 5.6 $2 and $10, and Haiku
    5.5 $0.10 and $0.50 for a prompt of up to 100,000 tokens. Price follows the carrier's family
    order.

  An item body is work where verification matters and edge cases are likely, and is not an agent
  session that runs for hours. Every later leg reads it, so the default judges `high` worth its cost
  over the family's `medium` start. That is a judgement and not a measured gain. `opus` is a family
  alias and names no version: the harness moves it as newer models of the family ship. A dispatch
  from a session already on that family runs on the session's own version instead
  ([Subagents](https://code.claude.com/docs/en/sub-agents), 2026-12-22).
- **Each agent row rests on the same pages, read on 2026-12-22.** #794 set the rows of the critic,
  the researcher, the test writer and the web reader, and #795 the planner's.

  | agent | level | what the pages say |
  |---|---|---|
  | `critic` | `opus`, `medium` | Choosing a model starts "Applications where accuracy outweighs cost considerations" on Opus 5.6, and Effort starts that model at `medium`. A critic is dispatched again for each reading of a change, and [a finding counts only where it was reproduced](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#a-finding-counts-only-where-it-was-reproduced), so a higher level waits on a measured gain. Two readings argue for more: Model configuration's `high`, "Work where verification matters", and Effort's general guide, which gives `high` for "Complex reasoning" |
  | `planner` | `opus`, `high` | Model configuration's `opusplan` alias plans on `opus`, "for complex reasoning and architecture decisions". Effort starts Opus 5.6 at `medium`, with a higher level where the gain is worth the cost; its general guide, which yields to that, gives `high` for "Complex reasoning, difficult coding problems, agentic tasks". Every later leg is built to the plan, so `high` is judged worth its cost, as for the composing roles, and is not a measured gain |
  | `researcher` | `sonnet`, `medium` | Choosing a model gives Sonnet 5.6 for "Speed and capability for well-scoped coding, agent, and enterprise workloads", and a brief is one slice. Effort starts Sonnet 5.6 at `medium`; at `low` it "checks its work less". Its general guide, which yields to that start, argues for less: it gives `low` for "Simpler tasks that need the best speed and lowest costs, such as subagents". What a researcher returns is what the design is built on, so the check is kept |
  | `test-writer` | `opus`, `high` | Model configuration's `high` is for work where "edge cases are likely", which is what a test of one criterion looks for. Choosing a model starts "Tasks requiring nuanced understanding" on Opus 5.6. Effort starts that model at `medium`, and no page names writing a test from a criterion, so `high` is the same judgement as the planner's |
  | `web-reader` | `sonnet`, `medium` | As the researcher. [Prompting Claude Sonnet 5.6](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-sonnet-5-6): it "sometimes makes many search and fetch calls to answer one question", which a lower effort limits, and can "stop searching too early" where an answer is hard to find, which a higher one helps. A deeper round raises the effort one step, by [`§ 47`](../../plugins/mjolnir/config/schema/50-s47-an-items-research-and-the-read-only.md#a-deeper-round-after-every-proposal-is-rejected) |

  Haiku 5.5 is not taken for the two `sonnet` rows, though Choosing a model lists "subagent tasks"
  for it at a far lower price. Model configuration gives `haiku` for "simple tasks", and Effort has
  it run at `high` for "knowledge work, longer agent tasks, and strict instruction following", which
  the web reader's rule on what a query may carry is. On most providers other than the Anthropic API
  the alias still gives Haiku 4.5, which takes no effort level.
- **`strongest` is a family order and not an alias**, at
  [`schema.md § 57 → A model is named by its family`](../../plugins/mjolnir/config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#a-model-is-named-by-its-family-and-what-strongest-reads).
  The harness's `best` alias is no such order: it is documented as using "the same model as `opus`".
  The person ruled on 2026-12-14 for an order of families, strongest first, held in the carrier:
  `fable`, `opus`, `sonnet`, `haiku`. A project may state `strongest`, which reads the order's head.
  A model of a family the order does not hold is unranked and never moved away from, under
  `strongest` and under a family alias such as the default. That is what lets a newer family be used
  with no edit. Making a newer family the head is one edit of that order.
- **A drafting pass dispatched at the top family, measured.** On 2026-12-15, under the earlier
  default of `strongest` at `xhigh`, the filing role ran in a session on Opus at `medium` and
  drafted one item body in an agent dispatched on `fable` at `xhigh`. That agent used about 134k
  tokens, 44 tool calls and 8 minutes. The draft was good. Nothing compared it with an Opus draft.
- **A dispatch's model argument is applied to a plugin's agent.** Measured on 2026-12-14: the
  shipped critic, dispatched with the model alias of another family than the session's and asked
  what its own context names, named a model of that family. The dispatch took an effort argument
  with it, and the agent's context states no effort, so whether that half was applied could not
  be read from inside the agent. The head alias of the order is on the dispatch tool's own list
  of models in that build.
- **Implement's edits coded on Sonnet against Opus, measured** (#796), on 2026-12-21, Claude Code
  2.1.326. Each of #771, #772 and #794 was coded twice in a detached tree at the parent of its
  landing commit, from the implementation plan kept for it in the research store and its body: once
  by `claude -p --model sonnet --effort medium`, once by `--model opus --effort medium`. That build
  is older than the 2.1.354 Model configuration asks for with Opus 5.6 and Sonnet 5.6, so the arms
  ran the models the two aliases gave before those. Each arm ran the 75 commands `host.checks`
  mirrors in its tree. A check red there and green at the base was a CI red, and its output went
  back to the same session. Then one headless reviewer on Opus at `medium`, the same for both arms
  and holding only `Read`, `Grep` and `Glob`, listed findings with a probe each. A finding counted
  only where its probe reproduced it (§ 45), and the counted findings went back to the session. That
  loop ran until a review counted none, at most three passes. Tokens are the coding session's,
  summed from the harness's usage report: total with cache reads, output alone, and the price the
  report computes at API rates.

  | item | model, effort | findings reproduced | CI reds | review passes | tokens total / output | at API rates |
  |---|---|---|---|---|---|---|
  | #771 | sonnet, medium | 2 | 1 | 2, clean | 8.94M / 60k | $2.55 |
  | #771 | opus, medium | 1 | 1 | 2, clean | 12.56M / 93k | $7.19 |
  | #772 | sonnet, medium | 4 | 3 | 3, **never clean** | 23.03M / 186k | $6.91 |
  | #772 | opus, medium | 0 | 1 | 1, clean | 8.62M / 75k | $4.97 |
  | #794 | sonnet, medium | 2 | 1 | 3, clean | 7.21M / 68k | $2.43 |
  | #794 | opus, medium | 2 | 1 | 3, clean | 16.46M / 119k | $8.88 |
  | total | sonnet | 8 | 5 | 8 | 39.18M / 314k | $11.89 |
  | total | opus | 3 | 3 | 6 | 37.65M / 287k | $21.04 |

  Sonnet cost 57% of Opus at API rates. It left 8 reproduced findings against 3, and 5 CI reds
  against 3. One of its three items never reached a clean review. On #772 it spent more tokens
  than Opus did, and the extra went on rework. **No gain for the lower level was measured, so no
  default changes**: implement's edits stay `inherit` where a project states nothing, and a project
  that wants the saving states `part: edits` and takes the rework this table shows. Not
  established: four of the 75 checks need an open pull request and read red at every base, so a
  red in those was invisible; the reviewer was one headless reader rather than the reviewing
  role's dispatched critic; and three items are too few to separate the models on any one count.
- **A change's radius moves the planner, the critic and the number of critics, and is off until a
  project turns it on** (#913), at
  [`schema.md § 57 → A level follows what the change can break`](../../plugins/mjolnir/config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#a-level-follows-what-the-change-can-break).
  - The touched areas and what names a file are read, and the lines changed are not:
    [GitLab's review guidelines](https://docs.gitlab.com/development/code_review/) choose reviewers
    by the areas and the risk of a change.
  - A signal that could not be read takes at least the medium reading, as
    [test impact analysis in Azure Pipelines](https://learn.microsoft.com/en-us/azure/devops/pipelines/test/test-impact-analysis?view=azure-devops)
    runs every test where it cannot reason about a file.
  - The planner alone moves down. It spent 80% of what subagents sent over 2026-12-21 to 2026-12-24
    in this repository, and the critic 12%. A critic lowered on a small change would save little and
    take from the one read the change gets.
  - Dependents are counted by name in the tracked files, so a file reached another way, through a
    registry or a generated import, reads smaller than it is. `guarded` is what covers it.
  - This repository states higher thresholds than the defaults. Read on 2026-12-25 over its last 30
    landed changes, the defaults made 27 of the 30 diffs large, since most changes touch a script
    many other files name, and nearly every change would have been charged a second critic. The
    values it states made 14 large, 15 medium and 1 small. Read over the text of the issues those
    changes closed, which is what sets the planner's effort, 8 were large, 11 medium and 7 small,
    with 4 changes naming no issue that could be read.
  - Whether it costs less with no more rework is not measured yet. The before figures are on the
    item.
- **Not measured:** a dispatch's effort as the agent ran it; several effort levels against each
  other on Opus 5.6 or Sonnet 5.6 for any of the six defaults, which the effort page asks each user
  to test; a body drafted at `opus` and `high` against one drafted on the top family; the question
  before a dispatch on a higher family put in a live session, and an answer handed back across its
  later dispatches; and anything on claude.ai or Cowork. The carrier's suite holds each case against
  planted configurations and transcripts, at
  [`schema.md § 57 → The carrier`](../../plugins/mjolnir/config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#what-the-levels-carrier-holds).
