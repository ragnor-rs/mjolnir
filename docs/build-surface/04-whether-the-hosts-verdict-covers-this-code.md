## Whether the host's verdict covers this code

A probe answers this before a local check runs. It can refuse the command through a hook, or answer
through a script a role reads, or do both — the script answering the question and the hook acting on
the answer. What such a probe has to tell apart is six conditions:

| the condition | why it is needed |
|---|---|
| an empty check list is **no answer** rather than a pass | it is usually a conflict; and a pending run exits non-zero from the host's own client, so reading that status throws the answer away in the state the question was asked for. It is [`schema § 2`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#2-code-host)'s *absence of signal is not an answer* |
| the run must be for **this commit** | a run for another commit says nothing about this one |
| nothing the change touches is **uncommitted** | the host has never seen those edits |
| the run **executed steps** | a run that started no step proves nothing |
| the mapping is on the **workflow name** and never the job name | two workflows can call their job the same thing — which is § 2's rule |
| a **path-filtered** workflow is read as one | "the pull request has some live check" says nothing about the command in hand |

So the facet is a union to state once, and the four-valued answer [`schema §
2`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is)
carries is one of its inputs, beside the commit, the uncommitted edits and the executed steps.

What to do on uncertainty is not settled by the conditions: run the checks anyway, stand aside with
the reason named, or fail open, because a needless local build costs minutes and blocking the only
available check risks shipping unchecked code. So the facet carries the conditions and
the project carries what to do when one cannot be established.

One further condition is not about the commit at all. Code checks may run only on a pull request
whose base is a release branch — so for an ordinary change into the main line the host runs next to
nothing, and the local verdict is the only verdict there is. The condition is the **base branch**,
which is a property of the change rather than of the command, and [`schema § 2 → What a trigger
states`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#what-a-trigger-states-the-event-the-types-of-it-and-the-ref)
carries the event, the types of it and the ref already; what reads it is [`schema § 17 → Whether the
host's verdict covers this
change`](../../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#whether-the-hosts-verdict-covers-this-change),
whose `counts_when` is stated in that same form.

One guard acts on the answer, reading the union above.
[`schema § 18`](../../plugins/mjolnir/config/schema/21-s18-the-guard-on-a-command-the-host-has.md#18-the-guard-on-a-command-the-host-has-already-run)
states that act, and it takes four conditions as its own: a run exists for this commit, it
mirrors *this command* by the workflow's name, it saw this code, and it is
operational. It does not take the conclusion, which
[`schema § 2`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is)
carries as its fourth precondition. Read through the client's exit status, the conclusion makes the
guard a no-op while the host runs and a blocker once it has finished, that client exiting non-zero
while runs are pending *and* when one has failed. A run that failed has spent the time and answered;
what releases the call afterwards is the edit that follows, which leaves the tree carrying something
the host has not seen.

The four answers are: the run covers this change, it does not, the pull request is conflicted, and
it cannot be determined. *The pull request is conflicted* produces zero runs and reads exactly like
*no run exists* while having the opposite remedy. The facet keeps the two apart rather than folding
the conflict into the absence.

**Who answers the operational question is a choice, and the facet carries both answers.** A project
may own a probe its own tooling already runs, and then there is one implementation of *can the host
run these jobs* and the hook is not a second one; or the guard reads the host. The split is between
one condition and three: whether a run exists, mirrors this
command and saw this code are per-commit facts a project-level
probe cannot answer, so those stay with the guard and only the operational one is delegated, which
is what `operational_when` states.

**What populates the exemption list is one rule.** Only a command producing a verdict and changing
nothing may be refused, and three kinds fail that test: the fixing variants of a project's own
checks, one command that is a fix in one package and a pure check in another, and paid suites the
host never runs at all. The second of those is why the list is configuration rather than a heuristic
— telling the two apart needs a path heuristic more fragile than the duplicate run it would prevent,
which is [`schema § 18 → What may be
guarded`](../../plugins/mjolnir/config/schema/21-s18-the-guard-on-a-command-the-host-has.md#what-may-be-guarded-and-the-two-ways-a-refusal-stands-down)'s
own argument. The same subsection states a named override with the user saying why: a fail-open
guard whose evidence is wrong once is a guard somebody deletes, and a deleted guard holds nothing
afterwards.
