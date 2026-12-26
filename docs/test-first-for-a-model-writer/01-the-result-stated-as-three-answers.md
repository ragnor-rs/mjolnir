## The result, stated as three answers

| Question | Answer | Strength |
|---|---|---|
| Does writing the test before the code improve what a **human** writer produces? | No, for the ordering as such. The measured benefits attach to small uniform steps and to test volume, not to the sequence | Strong: a meta-analysis over 27 studies, a family of 12 experiments, and one study built to dissect the ordering specifically |
| Does it improve what a **model** writer produces? | No, for the ordering as such — prompting an agent to write tests earlier in its own trajectory moves nothing. Yes, for generating the test in a context that has not seen the implementation, which is a different manipulation that the ordering usually happens to perform | Moderate: one controlled study isolating the contamination, one 5,000-run observational study with a prompt intervention, both on model writers |
| Would a rule stating *write the test first* buy this toolkit the thing it is usually adopted for? | No. The claimed benefit is a design benefit, and no published work measures a design outcome against test-first ordering for a model writer at all | The gap is the finding; see [What no source answers](06-what-no-source-answers-for-a-model-writer.md#what-no-source-answers-for-a-model-writer) |

What the evidence supports is a different rule from the one proposed: *the test is generated from
the statement of intent and not from the implementation*, which a routine the ordering rule would
have passed violates. It is decidable in principle, and decided by nothing here — [the route
table](05-the-four-routes-to-satisfying-the-ordering.md#the-four-routes-to-satisfying-the-ordering-without-earning-it) states which mechanisms exist — so a rule written on this would be held by a reading rather
than by a check.
