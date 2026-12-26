## What is an ordered list of named checks rather than procedure

No count is given, for the reason [`schema.md § The
loop`](../../plugins/mjolnir/config/schema/03-the-loop.md#the-loop) gives for the axes: a number in this heading
would have gone wrong when what counts as done was added, while the gate stayed green.

### The readiness gate

What makes an item ready to start is a project's own. One may refuse on an open native blocker or a
wrong state; another on a missing estimate, a missing grouping, or a release branch that does not
exist on the remote; another may read the item's position in a priority queue.

A fixed sequence would be wrong for some of them — hence the ordered predicate list in
[`schema.md § 5`](../../plugins/mjolnir/config/schema/08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list),
each of whose three rules has its own reason: *the list runs whole*, because an item with four
problems should hear about four, not be bounced once per round trip; the two-bar dependency check,
because a code dependency is satisfied on the integration branch and a non-code one only when
finished; and `stop_quietly`, because a check can stop on an item which is correct and merely early,
or whose board automation did not fire — an author with nothing to fix must not be flagged.

### The day log's exclusions

The sets differ in membership, not merely in length. A project can need an exclusion no other
project has, such as a rule about the scope of an engagement — hence the named, extensible list in
[`schema.md § 9`](../../plugins/mjolnir/config/schema/12-s9-day-log.md#9-day-log), whose default set is
a decision rather than the only possible one.

### A green gate is not a definition of done

A project can state that a green gate is not enough, and two such rules differ in who answers them.
**Neither can be configured as the other**, which is what makes the entry a list with an answerer
per check rather than a flag:

| what the rule says | what answers it |
|---|---|
| a manual test on the running application is required before merging; a green gate plus a clean review is not enough | a **person**, and not the procedure |
| an acceptance scenario suite that needs the application running, **and** a checklist carried on the pull request | the **procedure** for the first; a person for the second |

The first rule's reason is structural rather than cultural. An automated suite that runs in one
process against doubles reaches no external service, so the behaviour a user sees is covered by no
automated test and is verified by hand. A role that read that gate as *done* would report a feature
shipped on evidence that never touched the feature.

The procedure may be unable to perform that check itself. Where the credential it would drive the
application with acts *as* the application rather than as a user, the finishing role can hand over a
type-this/expect-that script and then only **record a verdict it did not produce** — which is why
the surface carries who answers a check rather than just which checks there are. Collapsing the two
answerers loses a real check in the other direction: an acceptance suite is a machine reading a
machine, and configured as human-answered it would stop every completion for a hand-over nobody
needed — the gate somebody turns off.

Hence the ordered list and its per-check answerer, in
[`schema.md § 13`](../../plugins/mjolnir/config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check).
And hence the refusal of a check the host already runs
([`§ 17 → A local check the host already runs`](../../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#a-local-check-the-host-already-runs-is-a-misconfiguration)):
every check in the table above is one no workflow mirrors, which is the shape the facet is for. A
check that *is* mirrored needs no entry, because the host has already answered it. Not every project
has a definition of done of this kind. A project whose deliverable is a library has nothing to
drive, so the absent case is `[]` and is first-class rather than degenerate.
