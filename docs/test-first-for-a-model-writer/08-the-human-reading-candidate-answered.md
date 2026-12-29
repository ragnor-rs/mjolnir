## The human-reading candidate, answered

The candidate is that *tests likely need human review for real boost*. It is the best-supported
intervention in this reading, and its per-item cost is unmeasured — the scale figures that look like
a cost were produced by a simulated user rather than by people.

| | |
|---|---|
| Which leg it would be asked at | The implementing leg, before the implementation is believed — which is after the branch is cut and before the finishing role is entered, per [§ *What carries the item forward*](../../plugins/mjolnir/config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask). It is a stop that asks, not a check a session answers about its own work: the one arm that does not have the author and the assertion in the same place |
| What it costs per item | **Unmeasured on people.** The per-query figure the literature offers — an average of 1.69 validation queries to reach a consistent test, for 90.40% of cases — comes from a simulated user standing in for a person, because a human in the loop does not scale to a benchmark. The study with real people gives the outcome rather than the cost. The nearest real cost figure is one role over: in the industrial deployment engineers accepted 73% of what the filters passed them, so roughly one rejection per three acceptances — and that is reviewing tests written **after** the code, a different act from the one this candidate proposes |
| Whether the reading supports it | Yes, from two directions of unequal strength. On people: 84% correctness against 40% for the control assistant, p = 0.001, in a 15-programmer study. At scale, under the simulated user rather than real ones: pass@1 from 48.39% to 70.49% on a single query. Independently of both, supplying human-written tests to a repository-scale agent is worth 26.3 points of resolution over self-generated ones, and that paper's subset analysis attributes the gap to the validity of the test rather than to who resolved it |
| What it does not fix | Reading the test before the implementation is believed reaches the first two routes of [the route table](05-the-four-routes-to-satisfying-the-ordering.md#the-four-routes-to-satisfying-the-ordering-without-earning-it): a weak assertion is visible in the assertion, and a test aimed at an implementation the writer already intends is visible against the item's own statement of what it wants. It reaches neither of the other two. A red whose cause is a stub rather than an absent behaviour has to be **run** both ways to be caught and cannot be read; and a test rewritten once it reddens is a later change, caught only where the person reads every change to it. The 7-in-800 figure is what exhaustive human reading of every run found, which is both what that arm catches and what it costs |

The missing cost figure matters more than the effect figure. A stop that asks per item is a stop on
every item, and where a project's role-to-person facet in the configuration carries no map, the
person such a stop asks is the one person the loop exists to keep out of the per-item path.
