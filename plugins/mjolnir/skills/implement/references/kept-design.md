# Implement: design documents already kept for the item, design stage

**`read` exits 0** ⇒ the plan, the research, the implementation plan and the test plan are kept, and
the tree descends from the commit the plan was kept at — as on a return or a resumed window. The
work starts from them, steps 1 to 3 are not run again, and the tree having moved since, which `read`
names under `moved`, is the work itself. Step 4 is read again and asks only where its `read` does
not let this role write.

**`missing` names nothing but `condition` and `tests`, and the documents are not `stale`** ⇒ the
item was designed before it had a test plan. Keep the condition as step 3 states, dispatch the
planner with a brief asking for the test plan alone, and go on once `read` exits 0. Nothing else is
run again. Where `disagrees` names a criterion, the item's text moved since: keep the condition
again and have the test plan written again the same way.

Where `waiting` names a change, or a criterion under `disagrees` was corrected, the lines that stood
are put to the person by [`test-change.md`](test-change.md) once the plan is kept again, before any
edit that rests on them.

`scenarios` reading `unrecorded` or `stale` is acted on by [`scenarios.md`](scenarios.md), whichever arm above
applied.

A `read` naming the documents `stale` means the branch was cut again under them, and the stage runs
again from step 1.
