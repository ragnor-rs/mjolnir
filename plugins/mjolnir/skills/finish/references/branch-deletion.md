# Finish: the branch deletion under `procedure`, step 8

Under `procedure` the deletion is step 10's and is never asked for as part of the merge. A merge
call asked to delete the branch from inside the claimed tree lands the merge and then dies on its
own local half, which wants the base branch checked out and finds it held by another tree: it
prints `fatal: '<base>' is already used by worktree at <path>` with no mention of the merge and
leaves the ref standing. Under `work_in_shared_checkout: never` the base being checked out elsewhere
is the ordinary state, every session being in a tree of its own. So the merge call names the method
and the subject and nothing about the branch.
