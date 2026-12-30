# Finish: a run reading `settle` could not give, step 6

A capability that is absent reports the fallback the port states — the listing through
`runs_for_ref`, the reached set through `covers` and each run through `conclusion`, in the
background where it waits — and a capability that is present and did not answer is a *failed*
outcome; neither is *no run*, and a role says which of the three it had.

The host's own conclusion word never reaches this role, by
[`§ 29`](../../../config/schema/32-s29-the-hosts-run-operations.md#the-run-operations-and-what-each-absence-does):
one word arrives on several of the five readings. A reading the operation withheld is a precondition
reported unanswered — a step count the host does not state is precondition 3, and a run it has not
concluded is precondition 4.

Three of the five readings are *no answer* and none is a red — a job cancelled in the queue having
started nothing, a run cancelled after it had started, and a run a newer one retired. This role
merges on none of those, nor on a withheld reading: the queue is waited for, a cancelled run is read
on the branch's newest commit, the retired run is read on the successor the answer names, and a
precondition nothing could answer is reported as the step it was.

A run whose job several checks share carries `checks` in `conclusion`'s answer. Each check is then
read and named by its own name, a failed one as a red and one that did not run with its reason, by
[`§ 29`](../../../config/schema/32-s29-the-hosts-run-operations.md#the-run-operations-and-what-each-absence-does).
Never the run's name alone.

A check under `left_out` was kept off this change by its own paths, by
[`§ 2`](../../../config/schema/05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them).
It is named as not run with its reason, waits for nothing and is no red.
