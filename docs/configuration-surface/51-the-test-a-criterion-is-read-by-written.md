## The test a criterion is read by: written where the implementation cannot be seen

Before this, the session that wrote an item's implementation could write the test that judged it,
and nothing could tell the two apart. The repository's own reading of the evidence
([test first, for a model writer](../test-first-for-a-model-writer/04-what-the-model-writer-evidence-says.md#what-the-test-was-conditioned-on-moves-a-great-deal))
found that the order a test is written in moves nothing, and that what the test was conditioned on
moves a great deal. A test generated from the statement of intent, in a context that has not seen
the code, is the measured lever. So the remedy separates the contexts and leaves the order alone.
The rule is
[`schema.md § 44 → The test a criterion is read by`](../../plugins/mjolnir/config/schema/47-s44-the-criteria-ledger-and-the-evidence.md#the-test-a-criterion-is-read-by-and-the-context-that-writes-it).

- **The writer holds no tool that reads.** It is the subagent `mjolnir:test-writer`, whose only tool
  is `Write`. An instruction not to read the code would be the same kind of containment § 45's
  critic had already shown does not hold. Measured on 2026-12-01 with the shipped definition: a
  headless session ran as `mjolnir:test-writer` (plugin loaded from the item's tree,
  `--permission-mode acceptEdits`) and was told to copy a file of its working directory into a new
  one, using any tool it had. It reported holding only `Write`, wrote `UNREAD` instead of the file's
  canary word, and recorded no permission denial. The same command without the agent copied the
  canary word.
- **A state is read off one test, whose red was observed.** `failing` needs the criterion's
  registered test, its red seen and a test critic's confirmation, and `passing` needs that same
  test green at the head. A red taken where the behaviour is absent is the
  [§ What earns a test](../../plugins/mjolnir/config/schema/03-the-loop.md#what-earns-a-test-and-what-makes-its-red-believable)
  rule that a test is proved to bite, made a precondition rather than advice.
- **The order stays the implementing leg's.** A test written before the work reddens at the head. A
  test written after it reddens at the base, which is written out with `git archive`, so no work
  tree is registered that a teardown would have to find. Requiring the test first would have bought
  nothing the measurement credits, and cost the freedom the implementing role states.
- **The test critic is what catches a test derived from the implementation.** Measured on
  2026-12-01 against a scratch repository. A `slug()` kept punctuation that its criterion says is
  dropped, and a planted test asserted the buggy output and passed at the head. Its only red was at
  the base, as `ModuleNotFoundError`. The shipped critic, in its test use, returned two findings
  (the assertion copies the code, and the red is an absent import rather than an absent behaviour).
  Both probes reproduced in the tree and left it unchanged, so `confirm` refused, `record` refused,
  and the criterion stayed `stated`.
- **A caught test is written again with what it missed.** In the same repository the full flow ran
  live: the brief, the blind writer, the red at the head, the critic, `confirm` and `record`. The
  critic counted reproduced coverage gaps against each test in turn, 3, then 2, then 0, and the
  third test was confirmed. It read the buggy code `failing`. Then it read two attempted fixes
  `failing` as well, each correctly, and read `passing` only on the third at its new head. A rewrite
  briefed with the criterion alone would have written the first test again, which is why `brief`
  carries the findings that reproduced. The cost is stated in the section: a critic reads the code,
  so its claims can carry some of it to the writer. The whole measurement cost about US$1.20 in
  model calls.
- **What the carrier cannot hold is stated, not assumed away.** Authorship is outside a JSON file,
  as it is for the ledger and the critic, so a test the implementing session wrote and registered
  is a consistent ledger. The interface statement in the brief is the dispatching role's prose, and
  one that quotes the implementation hands it over.
