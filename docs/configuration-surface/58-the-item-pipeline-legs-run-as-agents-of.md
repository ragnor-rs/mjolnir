## The item pipeline: legs run as agents of their own, entered by the session holding the claim

Before this, each leg of an item was entered by the leg before it, in the session holding the item,
so one window carried every leg and every reader dispatched inside it. Three outside sources shaped
the remedy. Anthropic's *Harness design for long-running apps* runs a planner, a generator and an
evaluator as a loop. *Proof-or-Stop* runs plan, execute, review and gate. And agent teams are
experimental while dynamic workflows are a research preview, so a project must be able to keep the
stable path. The rule is
[`schema.md § 50`](../../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#50-an-items-legs-run-as-one-pipeline-and-the-session-that-owns-it).

- **Off by default, and acted on at every value**, at
  [`schema.md § 50 → When it runs`](../../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#when-it-runs-and-through-what).
  The key was declared in § 46's fence with an `# unread` mark. It loses the mark in the change that
  teaches the starting role to read it, so a stated `subagents` or `workflow` is obeyed rather than
  resolved to `none`, and a project stating nothing runs the loop exactly as before.
- **Measured on 2026-12-25 with version 2.1.355, what a hook reads of one call.** Headless sessions
  (`claude -p --plugin-dir <a copy of the plugin>`) ran in a scratch repository with one resource
  capped at two and one capped at one, beside a hook that recorded every payload. `tool_use_id` was
  on `PreToolUse`, `PostToolUse` and `PostToolUseFailure`, and equal across the events of one call.
  Identical shell calls sent in one message ran one after another; three subagents each making the
  same call ran it at once, two were admitted and the third refused. The session's `Stop` fired
  while the subagents' calls were still running, and one subagent's `SubagentStop` while the others'
  were. Both carried the session's own `session_id`, and `SubagentStop` alone an `agent_id`, equal
  to the one on that subagent's calls. A call a hook refused had its failed answer in the transcript
  by the `PreToolUse` of the same command run again. The transcript a subagent's call names is the
  session's, and it held no answer to a subagent's call. With each end giving back its own places
  alone, the two admitted calls each held theirs until it finished. The rules resting on this are at
  [`schema § 7 → A lease on an exclusive resource`](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it).
- **Measured on 2026-12-01, what the hooks see from inside a workflow.** A headless session
  (`claude -p --plugin-dir <tree>/plugins/mjolnir --settings <a recorder> --allowedTools Bash
  Workflow`) started one workflow with one agent, beside a hook that recorded every payload. The
  agent ran `git log --oneline -1`, and then `gh pr merge 999999 --admin --repo` naming a repository
  that does not exist. `enforce.py guard` refused the second call from inside the agent, before `gh`
  ran, with its administrator-override refusal. Every payload of the agent's calls carried
  `agent_type: workflow-subagent` and an `agent_id`, and so did its `SubagentStart` and
  `SubagentStop`. The session's own `Workflow` call carried neither key. So a guard that reads the
  agent tells a leg from the session that owns it, at
  [`schema.md § 50 → What the hooks see`](../../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#what-the-hooks-see-from-inside-a-leg).
- **Measured the same day, a typed agent inside a workflow.** The same probe with
  `agentType: 'mjolnir:researcher'` recorded `agent_type: mjolnir:researcher` on every payload. The
  shipped worker declined the write it was asked for, on its definition's instruction, so the hook
  was not reached. A probe copy of the plugin, whose `researcher` definition had the same name and
  tools and no instruction against writing, ran the read and was refused the write by
  `research.py guard` ("`touch` is neither git nor one of this plugin's own scripts"). The file was
  not created. So § 47's guard holds a researcher dispatched for a leg as it holds one a role
  dispatched itself.
- **Measured the same day, what a leg holds.** An agent inside a workflow listed its own tools:
  `Bash`, `Edit`, `Read`, `Write`, `Skill`, `ToolSearch` and the session's connectors, with no
  `Agent` tool and no question tool, loaded or deferred. So a leg cannot dispatch the critic, the
  test writer or a research worker, and cannot ask the person. That is why § 50 has a leg return
  each one as a dispatch or an ask, and has the pipeline dispatch the shipped readers alone, at
  [`schema.md § 50 → What a leg holds`](../../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#what-a-leg-holds-and-what-is-dispatched-for-it).
  It is also why the merge ask is the session's and never a leg's.
- **Measured on 2026-12-01 and 2026-12-02, one item carried from the claim to the merge ask.** A
  private scratch repository, built for this from the shipped examples and stating
  `orchestration.item: workflow`, held one feature issue with three acceptance bullets and a CI
  run. A headless session was started in it with `/mjolnir:start 1` alone, loading the plugin from
  the item's tree, with the payload recorder beside it. It made one `Workflow` call. Inside it,
  separate workflow agents invoked `mjolnir:implement`, `mjolnir:finish` and `mjolnir:review`, and
  the review leg's critic came back as a dispatch: the pipeline ran it as a `mjolnir:critic` agent
  and entered the review leg again with its findings, so the depth recorded was `delegated`.
  - **The first run stopped at a red gate, as it should.** The probe's own CI workflow stated
    `permissions: {}`, which leaves a private repository's checkout unable to fetch. The gate leg
    read the red, the review leg recorded nothing on a red head, and the run stopped there and
    reported it rather than reaching the merge ask.
  - **The second run, after that setting was fixed on the probe's base and the issue reset,
    reached the merge ask.** After the goal reading, the session entered the finishing role's
    second pass itself and put the merge ask. No person entered a leg. `orchestrate.py records`
    then read the claim, the change at its head and both review answers present, with the ledger,
    the bundle and the research not due, and exited zero.
  - ⚠️ The run was headless, so no person was there to answer the merge ask, and the ask was put
    as the reply's last line rather than through the question tool. That the question tool is
    reached from the session owning a pipeline is the one part not measured.
- **The goal is the `Stop` hook's own reading**, at
  [`schema.md § 50 → The goal, and the returns`](../../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#the-goal-and-the-returns).
  A second derivation would be a second count. The hook's reading already counts a return in the
  ledger, so the pipeline calls it and maps its answer. The reading gained one key, `stop`, so a
  spent budget is told from a goal that could not be read without matching the report's words.
- **The stages are the item's, each carried by a leg that already exists**, at
  [`schema.md § 50 → The stages`](../../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#the-stages-and-the-leg-that-carries-each).
  The item names research, contract, tests, implementation, the gate, the critics and the goal.
  Research, the contract and the tests are already steps of the implementing role, and the critics
  are the reviewing role's, so a stage of their own would be a second statement of each. The
  absent-leg rules are § The loop's, unchanged, so an unmapped role drops its leg here as it does
  there.
- **The pipeline writes no record of its own**, at
  [`schema.md § 50 → The records a run leaves`](../../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#the-records-a-run-leaves).
  The item asks that every record the hooks read be present after a run. A record the pipeline
  wrote would be one no hook reads, so what `records` reads is what the legs leave when no
  pipeline runs. A record the host could not answer for is unread, for § 11's reason.
- **One statement of what each leg is told**, at
  [`schema.md § 50 → What the pipeline carrier holds`](../../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#what-the-pipeline-carrier-holds-and-what-it-never-decides).
  The leg prompts are in `orchestrate.py`, printed by `leg` and handed to the workflow as its
  arguments. The script carries the order, the reader list and the bounds, and its suite holds
  that it carries no leg's prompt.
