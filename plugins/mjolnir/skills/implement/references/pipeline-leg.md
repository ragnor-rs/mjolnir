# Implement: this role run as a leg of the pipeline, steps 3 to 7

Where this role runs as a leg of [`§
50`](../../../config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#50-an-items-legs-run-as-one-pipeline-and-the-session-that-owns-it)'s
pipeline, the hand-over is returned to the pipeline instead, which enters the finishing role. So is
every reader step 3 or step 6 dispatches and every question this role asks: a leg holds no agent
tool and no question tool. A change to the kept test plan or a scenario that needs the person's go
is one of those questions: the leg returns what `research.py ask-change` printed, by
[`test-change.md`](test-change.md), and records no answer itself.
