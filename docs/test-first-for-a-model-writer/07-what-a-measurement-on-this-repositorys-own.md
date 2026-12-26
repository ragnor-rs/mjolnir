## What a measurement on this repository's own history would have to compare

[The gaps no source answers](06-what-no-source-answers-for-a-model-writer.md#what-no-source-answers-for-a-model-writer)
cannot be closed from the literature, and the comparison is cheap here: the loop already records,
per item, a branch, a diff, a review and a gate. The terms below reach the first two gaps and not
the third: they hold the writing leg constant and vary what the test was conditioned on, while the
reviewing-leg gap is about who reads the test afterwards, so it needs the second comparison named in
its own row.

| Term | What it would have to be |
|---|---|
| Unit of analysis | One work item, which is this repository's unit of both authorship and review |
| Treatment | The test authored before the implementation **from the item's own acceptance statement**, in a context not holding a draft of the implementation — the independence condition rather than the sequence, since the sequence is what the evidence says does not matter |
| Control | The test authored after the implementation in the same session, which is the current behaviour and needs no new arm to be collected |
| Primary outcome | Defects found after the change landed and attributable to it, counted per item — the only outcome here with an existing record, since a reopened item and a follow-up item are both in the tracker |
| Secondary outcome | Whether the test survived its own change unmodified, and whether the interface it was written against changed after it was written — the nearest decidable stand-in for the design claim |
| Confound that has to be held | Item size and item kind. The human literature finds task type dominating quality in a family of 12 experiments, and this backlog's items range from a one-line refusal to a whole port |
| Confound that cannot be held | Model version across the span of the history, and the fact that every item was authored by the same loop under the same instructions, so the comparison is within-writer and not between writers |
| The second comparison, which is what the reviewing-leg gap needs | A pass where the writer that authored the test is also the reader that reviews the diff carrying it, against one where a different reader does. That is the condition this toolkit's route creates and the one no located study measures, and it varies **who reads** rather than what the test was conditioned on — so it is a comparison beside the terms above and not a term among them. The record it would be taken from is the same one: the review recorded against each change, and what it found |
| Floor for an answer | Stated before collecting, not after. With the kind of effect the human meta-analysis reports — a standardized effect around 0.11 whose interval spans zero — a backlog of this size cannot distinguish a small effect from none, which is a reason to prefer the independence manipulation, whose measured effect is large |
