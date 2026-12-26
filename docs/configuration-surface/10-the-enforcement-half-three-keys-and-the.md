## The enforcement half: three keys, and the rest procedure

The roles a project's process hooks can play are a capacity lease on a shared resource, a gate on a
merge with no human review, post-merge cleanup, a stale-branch check, deny guards on a live path,
and a recorder for a review answer. Run the boundary's test on each part of the first two, and the
split falls where the thing being described stops generalising.

| the part | does a role or a guard read it to decide what to do next | where it lands |
|---|---|---|
| what the resource is — a build daemon's slots, an app instance, a container stack, a database | no: nothing branches on it | nowhere. It reaches a guard as a name and a number and never as a kind |
| how many may be held | yes | `cap`, which already existed |
| what holds a place | yes | `subject`, which already existed |
| which calls put it at stake | yes: a guard takes a place or does not | `claimed_by`, a key. Two projects' claiming commands have nothing in common but being commands |
| how many are held right now | yes: it is half the comparison | `probe`, a key. **The one question the procedure cannot answer about somebody else's resource** |
| whether there is room for one more | yes: it is the other half of whether a place is granted | `room`, a key. A count of holders cannot answer it, since what is left depends on what else runs |
| how long a new holder is missing from that answer | yes: until then nobody else is admitted on it | `room_grace`, a key, a measurement of how long the resource takes to come up |
| how long a lease counts | yes | `ttl`, a key |
| whether other projects use the same thing | yes: it decides whose leases are counted | `shared_as`, a key. The name is what the projects meet on, and none of them can read it off the resource |
| whose holders a probe counts | yes: a partial count needs other projects' leases added to it | `probe_reaches`, a key. A count of two reads the same from either kind of probe |
| which cap holds where projects sharing one state different ones | no | procedure: the smallest, reported with both values |
| where a shared count lives | no | procedure. A key would let two projects state two places and never meet |
| the comparison itself — a sum, and over distinct keys | no: it is the same arithmetic everywhere | procedure |
| what happens on contention | no | procedure |
| which direction a guard fails in | no | procedure, and the one of these that is not obvious |

[`schema § 10 → Exclusive resources`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#exclusive-resources)
declares all of them, and
[`schema § 7 → A lease on an exclusive resource`](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it)
states what a guard does with them. A capacity rule counts the busy holders plus the leases too
young to have registered one, against a cap — so a facet with `cap` and `subject` and nothing else
describes a lease nobody can take, there being no way to ask how many are held and no way to know
which call is asking.

**Room is one word and never a figure.** A key for what one holder needs would put a unit on the
surface, and with it which resource runs out first. The project's own command makes that comparison
and answers `room` or `no room`; its figures reach a refusal as text nothing here reads.

**Why the fail direction is procedure and not a per-guard setting.** Both directions have a failure
that reads like success, and which of them is wrong is decided by the act rather than by the
project. A guard that refuses every call it could not reason about is a guard somebody turns off,
and then nothing is held at all — the
same argument [`schema § 13`](../../plugins/mjolnir/config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)
makes for not demanding a person everywhere. A guard that allows an act it could not reason about is
only wrong where the act cannot be undone, and there the rule already exists: **silence is not a
yes where the answer would license something irreversible**, which
[`schema § The loop`](../../plugins/mjolnir/config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)
states for an ask nothing answered and
[`schema § 7 → Which direction a guard fails in`](../../plugins/mjolnir/config/schema/10-s7-carrier.md#which-direction-a-guard-fails-in)
applies to a guard. A project that could configure this would be choosing whether its own merges
happen unread.

**What the merge gate can and cannot be keyed on.** Two designs are possible: a pair of hooks — a
recorder for the answer and a guard refusing a merge where no record exists — or a single hook
holding every merge behind an ask that reads no record and that no review can silence. They are not
two halves of one design: the second cannot be satisfied, so it is argued with, and a guard that is
argued with is a guard nobody has to satisfy again. The first is the one extracted, and what it
needs that nothing stated is the record's own form — which is why
[`schema § 7 → What a hook refuses, and the record it reads`](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads)
fixes the keying rather than leaving it to whichever role wrote the answer. The failure there is
specific: where the recorder keys the answer by repository and number, a question that names the
change ambiguously records nothing and leaves the merge blocked however it is answered.
