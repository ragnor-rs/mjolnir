## The item pipeline: legs run as agents of their own, entered by the session holding the claim

Where each leg of an item is entered by the leg before it, in the session holding the item, one
window carries every leg and every reader dispatched inside it. Three outside sources shape the
remedy. Anthropic's *Harness design for long-running apps* runs a planner, a generator and an
evaluator as a loop. *Proof-or-Stop* runs plan, execute, review and gate. And agent teams are
experimental while dynamic workflows are a research preview, so a project must be able to keep the
stable path. The rule is [`schema.md §
50`](../../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#50-an-items-legs-run-as-one-pipeline-and-the-session-that-owns-it).

- **Off by default, and acted on at every value**, at [`schema.md § 50 → When it
  runs`](../../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#when-it-runs-and-through-what).
  The key carries no `# unread` mark in § 46's fence, because the starting role reads it. A stated
  `subagents` or `workflow` is obeyed rather than resolved to `none`, and a project stating nothing
  runs the loop with no pipeline.
- **What a hook reads of one call.** `tool_use_id` is on `PreToolUse`, `PostToolUse` and
  `PostToolUseFailure`, and equal across the events of one call. Identical shell calls sent in one
  message run one after another, and subagents each making the same call run it at once, so a capped
  resource admits calls up to its cap and refuses the rest. The session's `Stop` fires while its
  subagents' calls are still running, and one subagent's `SubagentStop` while the others' are. Both
  carry the session's own `session_id`, and `SubagentStop` alone an `agent_id`, equal to the one on
  that subagent's calls. A call a hook refused has its failed answer in the transcript by the
  `PreToolUse` of the same command run again. The transcript a subagent's call names is the
  session's, and it holds no answer to a subagent's call. With each end giving back its own places
  alone, each admitted call holds its place until it finishes. The rules resting on this are at
  [`schema § 7 → A lease on an exclusive
  resource`](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it).
- **What the hooks see from inside a workflow.** `enforce.py guard` refuses a call from inside a
  workflow's agent, before the command runs, as it refuses the session's own. Every payload of such
  an agent's calls carries `agent_type: workflow-subagent` and an `agent_id`, and so do its
  `SubagentStart` and `SubagentStop`. The session's own `Workflow` call carries neither key. So a
  guard that reads the agent tells a leg from the session that owns it, at [`schema.md § 50 → What
  the hooks
  see`](../../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#what-the-hooks-see-from-inside-a-leg).
- **A typed agent inside a workflow.** An agent given `agentType: 'mjolnir:researcher'` carries
  `agent_type: mjolnir:researcher` on every payload. `research.py guard` refuses it a write even
  where its definition carries no instruction against writing. So § 47's guard holds a researcher
  dispatched for a leg as it holds one a role dispatched itself.
- **What a leg holds.** An agent inside a workflow holds `Bash`, `Edit`, `Read`, `Write`, `Skill`,
  `ToolSearch` and the session's connectors, with no `Agent` tool and no question tool, loaded or
  deferred. So a leg cannot dispatch the critic, the test writer or a research worker, and cannot
  ask the person. That is why § 50 has a leg return each one as a dispatch or an ask, and has the
  pipeline dispatch the shipped readers alone, at [`schema.md § 50 → What a leg
  holds`](../../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#what-a-leg-holds-and-what-is-dispatched-for-it).
  It is also why the merge ask is the session's and never a leg's.
- **One item goes from the claim to the merge ask with no person entering a leg.** The session makes
  one `Workflow` call. Separate workflow agents invoke the implementing, finishing and reviewing
  roles, and the review leg's critic comes back as a dispatch: the pipeline runs it as a
  `mjolnir:critic` agent and enters the review leg again with its findings, so the depth recorded is
  `delegated`. On a red gate the review leg records nothing, and the run stops there and reports it
  rather than reaching the merge ask. On a green one the session, after the goal reading, enters the
  finishing role's second pass itself and puts the merge ask. `orchestrate.py records` reads the
  claim, the change at its head and the review's answers.
  - ⚠️ A headless run has no person to answer the merge ask. That the question tool is reached from
    the session owning a pipeline is not established.
- **The goal is the `Stop` hook's own reading**, at
  [`schema.md § 50 → The goal, and the returns`](../../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#the-goal-and-the-returns).
  A second derivation would be a second count. The hook's reading already counts a return in the
  ledger, so the pipeline calls it and maps its answer. The reading's `stop` key tells a spent
  budget from a goal that could not be read, without matching the report's words.
- **The stages are the item's, each carried by a leg that already exists**, at
  [`schema.md § 50 → The stages`](../../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#the-stages-and-the-leg-that-carries-each).
  Research, the contract and the tests are steps of the implementing role, and the critics are the
  reviewing role's, so a stage of their own would be a second statement of each. The absent-leg
  rules are § The loop's, unchanged, so an unmapped role drops its leg here as it does there.
- **The pipeline writes no record of its own**, at
  [`schema.md § 50 → The records a run leaves`](../../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#the-records-a-run-leaves).
  Every record the hooks read has to be present after a run. A record the pipeline wrote would be
  one no hook reads, so what `records` reads is what the legs leave when no pipeline runs. A record
  the host could not answer for is unread, for § 11's reason.
- **One statement of what each leg is told**, at
  [`schema.md § 50 → What the pipeline carrier holds`](../../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#what-the-pipeline-carrier-holds-and-what-it-never-decides).
  The leg prompts are in `orchestrate.py`, printed by `leg` and handed to the workflow as its
  arguments. The script carries the order, the reader list and the bounds, and its suite holds
  that it carries no leg's prompt.
