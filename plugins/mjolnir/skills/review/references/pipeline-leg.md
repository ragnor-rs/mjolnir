# Review: this role run as a leg of the item pipeline, steps 4, 8b and 12

Where this role runs as a leg of
[`§ 50`](../../../config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#50-an-items-legs-run-as-one-pipeline-and-the-session-that-owns-it)'s
pipeline, it returns the recorded review to the pipeline instead of entering the second finishing
pass, which reads the goal and leaves the second pass to the session holding the claim. Each critic
step 4 or 8b dispatches is returned to the pipeline as a dispatch, and its findings come back to
this role as the delegated pass, so the depth is still `delegated`.
