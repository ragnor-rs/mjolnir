# Start: the pipeline an item's legs run as, step 7

- **It exits 0** ⇒ this session owns the pipeline, from the work itself to the merge ask. Under
  `workflow`, start one workflow with what
  `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/orchestrate.py" script --item <the item> --root <the tree>`
  prints — the workflow by its `name` and its `args`, passed as they came back. The workflow ships
  in the second plugin that output names, and a start refused because that plugin is not there,
  or because workflows are turned off, is a stop reported as it came back, never a fallback to
  `subagents` taken here
  ([§ 50](../../../config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#where-the-workflow-ships-and-what-runs-it)). Under `subagents`, dispatch
  each leg `orchestrate.py plan` lists as running, in its order, with what
  `orchestrate.py leg --stage <the leg> --item <the item> --root <the tree>` prints, and read the
  goal with `orchestrate.py goal --root <the tree>` after every pass. Either way, dispatch each
  reader a leg asks for and enter the leg again with what came back. Put a question a leg returns
  through the harness's question tool, first writing whole any text the leg returned as owed before
  it, and one that can end the work first and alone,
  its header ending in "go?", by
  [§ The loop](../../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest),
  and treat a stop it returns as a stop.
- ⛔ Each comment in code the person asked for goes to the legs, which cannot see this session:
  `--comment-asked "<their words>"`, once per ask, on `script` and on every `leg`.
- **The level each leg runs at** is
  [`§ 57`](../../../config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#what-a-role-does-with-its-level)'s. Under `subagents`, each
  leg's dispatch carries the arguments
  `levels.py dispatch --role <the leg's role> --model "<this session's model>"` prints, its exit 5
  asked first as § 57 states, and each `unapplied` and `report` line goes in the reply. Under
  `workflow` no leg carries a level, and the reply
  says so where `levels.py for --role <the leg's role>` reads other than `inherit`.
- ⛔ **Where `plan` or `script` carries a `spend` line, several attempts run**, by
  [`§ 50 → Several attempts`](../../../config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#several-attempts-and-what-grades-them). The
  line goes in the reply the turn ends on, by
  [`§ 8`](../../../config/schema/11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role).
  Under `subagents`, the first pass is the `tests`
  leg, then `orchestrate.py cut --item <the item> --root <the tree>`, then one
  `leg --stage attempt --attempt <n>` per attempt dispatched side by side, then
  `orchestrate.py settle` with the same arguments, whatever the attempts returned. The winner's
  return is the one the pass goes on with. ⛔ An attempt is dispatched with no isolation of the
  harness's own: the tree it works in is the one its `leg` prompt names, which the cut made. A
  settling that refuses keeps the trees, and `orchestrate.py discard` removes them.
- ⛔ The merge ask is this session's: where the run ends at it, enter the finishing role's second
  pass here. Read
  `orchestrate.py records --item <the item> --change <owner/repo#number> --root <the tree>` into
  that pass, so the ask discloses every record due and names any that is absent.
