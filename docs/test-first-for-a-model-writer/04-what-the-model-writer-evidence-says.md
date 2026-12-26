## What the model-writer evidence says

### The ordering as such moves nothing

The 5,000-run study isolates it. Prompting agents to start or stop writing test files
works — behaviour changes on 36.8–93.2% of tasks — and the resolution totals do not move: 0 to 13
tasks out of 500, no significant difference, while cost moves a lot for some models. One model in
that set reaches near-top resolution while rarely writing a test file at all. An ordering rule
imposed on an agent's own trajectory is, on this evidence, a change in token spend with no change
in outcome.

### What the test was conditioned on moves a great deal

The contamination study isolates this variable. Tests generated in a fresh
context holding only the task description detect 25% of faults; tests generated after the model's
own faulty implementation detect 14%. The mechanism it reports is error propagation: the fault in
the code is replicated into the test, after which the implementation and its test agree and the
defect is masked rather than revealed.

The observational corpus says the same thing at scale and from the other end: 80.2% of
agent-authored test patches carry a weak oracle or none at all, and the test-generator study
explains why a test written against existing code tends to assert the behaviour the code has rather
than the behaviour the statement of intent asked for.

This is why the ordering looks effective when it is. Writing the test first is one way to
guarantee the test was not conditioned on the implementation — but it is the guarantee, not the
sequence, that carries the effect, and a model writer that already holds its intended
implementation in context satisfies the sequence while losing the guarantee. That case is exactly
[the first gaming route](05-the-four-routes-to-satisfying-the-ordering.md#the-four-routes-to-satisfying-the-ordering-without-earning-it), and it is the ordinary case for a session that has read the code
before writing anything.

### There is a ceiling on producing a believable red, and it is low

The issue-to-test benchmark measures the one act an ordering rule would require: write, from the
statement alone, a test that fails now and passes once the behaviour exists. Zero-shot that
succeeds on 11.4–18.7% of issues; with the benchmark paper's own technique, 23.6%; with rule-based
checking and repair wrapped around the model, 31.4%, and 37.0% for a five-candidate ensemble of
that, whose pass@5 is 44%. Many generated tests do fail on the old code and still do not pass on
the new one, which is a red produced by something other than the behaviour being absent.

The same benchmark's second setting runs against the ordering directly: shown the fix
rather than only the code before it, the strongest model's zero-shot figure rises from 18.7% to
22.1% and its best technique's from 23.6% to 24.3%. A rule that forbids looking at the
implementation before writing the test is, on that measurement, a cost in test quality — about three
points at the weaker setting and under one at the stronger — bought in exchange for independence.

### A supplied test is a different question with a much better answer

Two results that are routinely cited for test-first are actually about an oracle the writer did not
author. Supplying tests alongside the problem statement raises correctness on function-level tasks.
Supplying human-written tests to a repository-scale agent gives 94.3% resolution against 68.0% with
the agent's own tests — a 26.3-point gap between an independent oracle and a self-authored one, in
one system on one benchmark.

That gap is not an argument for an ordering rule. It is an argument about **who wrote the oracle**,
and the same paper narrows it further. On the
subset where the agent's own tests were valid reproduction tests, resolution was 93.3%, within a
point of the supplied-test condition. So the gap is not the agent being worse at resolving its own
tests; it is the agent's tests being invalid, which is the same finding the issue-to-test benchmark
reports from the other end. A rule that produces an invalid test earlier produces nothing.
