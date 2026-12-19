# Implement: design documents already kept for the item, design stage

**`read` exits 0** ⇒ the plan, the research and the implementation plan are kept, and the tree
descends from the commit the plan was kept at — as on a return or a resumed window. The work starts
from them, steps 1 to 3 are not run again, and the tree having moved since, which `read` names under
`moved`, is the work itself. Step 4 is read again and asks only where its `read` does not let this
role write.

A `read` naming the documents `stale` means the branch was cut again under them, and the stage runs
again from step 1.
