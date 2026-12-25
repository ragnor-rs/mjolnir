# Implement: the planned scenarios, written before any other edit

The rule, and what it rests on, is [§ 47 → The test
plan](../../../config/schema/50-s47-an-items-research-and-the-read-only.md#the-test-plan-and-the-scenarios-written-before-the-first-edit)'s.
It applies where `research.py read` reports the scenarios `unrecorded`, or `stale`: the branch was
cut again or rewritten since they were recorded. A plan naming no scenario reads `none`, and there
is nothing to do here.

1. **After step 4's go where there is one, and before any other edit**, write every scenario the
   test plan names, each in the file the plan names, from what the plan says a user does and what
   should happen. The interface it drives is taken from the item and the implementation plan. Its
   row in the project's end-to-end register, where one is carried, and the fixtures and helpers it
   needs are written with it. No other file is touched yet, a practice recorded in the project's
   record included.

   This session writes them, even where step 6's edits go to an agent of their own. Where the item
   keeps a ledger, a scenario that reads a criterion is written by `mjolnir:test-writer` instead, by
   [`ledger.md`](ledger.md).
2. Record them:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" scenarios --item <the item> --root <work-root>
   ```

| what comes back | what this role does |
|---|---|
| exit 0 | the scenarios are recorded, and the work begins |
| a refusal naming files the tree already changes | a fixture or helper of the suite outside its stated root is listed under the test plan's `support`, and the plan is kept again by the planner. Any other file is an edit made too early. Take it out of the tree only where this pass wrote it and can write it again, then record. Where the implementation was already there, on a return for one, the scenarios are written, stay unrecorded, and the reply says they were written after the code |
| a refusal naming a scenario that is not in the tree | write it, then record |
| a refusal naming a scenario that stands and was changed | settle it by [`test-change.md`](test-change.md), then record. It is one recorded before, or one the suite already had: where the item changes what that one expects, the person is asked here, before the first edit |
| exit 2 | the base branch or the tree could not be read. Nothing was recorded: settle what it names and run it again |

⛔ The scenarios are not run here. A red now shows only that the behaviour is absent. The finishing
role runs them once the work is committed, before the change is opened, by
[§ 31](../../../config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened).
⛔ On a return for one that failed, the code is what changes, and never the scenario to fit it.

A scenario edited after it was recorded reads `changed`, and is settled by
[`test-change.md`](test-change.md).
