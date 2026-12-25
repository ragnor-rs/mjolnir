# Implement: a test written or changed in this pass, step 4

This role imposes no sequence between a unit test and the code it tests, and reads a sequence as
evidence of nothing — least of all of what a test was derived from. A pass that wrote the test first
reports the sequence nowhere, and a pass that wrote it second owes no account of having done so. A
planned end-to-end scenario is the one exception, by [`scenarios.md`](scenarios.md).

**Two routes that
[`§ What earns a test`](../../../config/schema/03-the-loop.md#what-earns-a-test-and-what-makes-its-red-believable)
names as outside its own reach are this leg's to act on, because nothing mechanical does:**

| what to watch for | what this role does about it |
|---|---|
| a red whose cause is a stub, an absent import or a collection nothing filled, rather than the behaviour the test is about | runs the case both ways — against the behaviour absent and against it present — and, where this project states a floor, reads what the run executed ([`§ 16`](../../../config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)) rather than what it exited with |
| a unit test weakened, re-aimed or deleted in the same pass that reddens it | where it no longer checks what its line of the test plan says, the line changed, and that is [`test-change.md`](test-change.md)'s. Otherwise names it in the reply with what it asserted before the edit, nothing reading it otherwise — in this pass the editor is this role, and in the next one a reviewer with no mechanism behind them |
