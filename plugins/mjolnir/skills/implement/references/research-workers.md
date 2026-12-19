# Implement: the research handed to workers, design stage step 2

**`research.py decide` exits 0** ⇒ the research is handed over, in this order:

1. Hold the definitions with `research.py agent`. A refused definition is not dispatched, and the
   research runs in this window, as the skill's `research.py decide` exits 3 arm states, with the
   refusal named in the reply.
2. Write one brief per worker `decide` listed, in the form `research.py form` prints, carrying the
   `scripts` and `skills_root` paths `decide` printed and `<work-root>` as the `tree` every worker
   works from
   ([§ 10](../../../config/schema/13-s10-branch-model.md#what-entering-a-tree-does-to-the-agents-a-session-dispatched)).
   The `practices` brief carries only the questions the practices step held and the findings
   format, and names no item. Keep the plan **before any dispatch**:
   `research.py write --item <the item> --kind plan --file <the plan> --root <work-root>`.
3. Dispatch each worker with its brief: a `web` or `practices` brief to `mjolnir:web-reader`, every
   other one to `mjolnir:researcher`. The spec reader runs the specification command the skill
   states under *The item, and the condition the work is driven to*, and decides nothing. Each
   dispatch carries the levels the skill states under *Resolve, and say what was resolved*.
4. Each worker's findings come back as the `kept:` path the hand-back hook wrote, one file per
   worker. Put each kept file through the ingestion step, then assemble the research from them,
   naming every worker's findings and what each could not establish, and keep it with
   `--kind research`, which refuses a worker with no kept file or one changed since. A
   refusal that the tree moved means something wrote while the workers ran. Read the tree's status,
   report what was written, put it back, and run the research again.
