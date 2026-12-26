## One entry's two events, and the types the pattern could not carry

`triggers` had two forms — an event and a base, or an event and a branch, one of them or a list —
and one entry of this repository's own is the first whose event types decide anything. The
`Nothing deferred` workflow listens for `pull_request` with
`types: [opened, edited, synchronize, reopened, ready_for_review]`, and neither form could spell
that: the entry read `pull_request -> *`, the same text an entry for a workflow naming no types at
all would carry.

`edited` is the type that matters. That gate reads the pull request body, and a body corrected in
place pushes no commit — so without the type the check stays red until an unrelated push lands. The
residue sat in a comment in the workflow file, which is what
[`schema.md § 2`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#2-code-host) says `checks` exists to prevent:
every consumer reads it and none carries the facts itself.

That workflow needs a second event kind as well — findings arrive when a review is submitted, with
no commit pushed, so it listens for `pull_request_review` too — and `triggers` could state that no
better than a type. Two gaps of one shape in one entry made the key worth extending rather than
annotating.

The rules are at
[`schema.md § 2 → What a trigger states`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#what-a-trigger-states-the-event-the-types-of-it-and-the-ref);
the arguments that settled each question:

| Question | Settled | The argument |
|---|---|---|
| Where types live | **Inside the pattern** — `pull_request(edited) -> *` | A workflow with two events gives each its own list, so a key beside `triggers` is a second list aligned by position. And § 17's `counts_when` is stated in this same form on an entry that has no such sibling, so the alternative gives one mapping two vocabularies |
| What an omitted clause means | **The workflow's event block states no `types:` key** | Read as *the host's default set* it is uncheckable: the defaults differ per event, this surface carries none of them, and the table that would supply them is a second statement of the host's vocabulary. Read as *the file states no filter* the comparison is one the workflow file answers by itself |
| Whether the facet should hold types at all | **Yes, extended** | Neither guard needed one when this was settled: #33's asked whether the host already runs a command, and the finishing role asks whether a run exists for *this commit*, which a run fired by `edited` is. The already-run guard reads one now, where no run exists yet and it asks whether the next push reaches the change ([§ 18](../../plugins/mjolnir/config/schema/21-s18-the-guard-on-a-command-the-host-has.md#18-the-guard-on-a-command-the-host-has-already-run)). What needs one most is the consumer that writes a **verifier** rather than data — the drift check at [`§ 2 → The facet against the host's own definitions`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#the-facet-against-the-hosts-own-definitions), which compares the clause against the workflow's own `types:` key in both directions. A facet that could not express the types would leave it reporting drift on a correct entry, green on one it had proved incomplete, or the dimension undeterminable, and each of the three is worse than the key being richer |

The extension stops at the event vocabulary. The third event that workflow wanted is one no
workflow file may name at all —
[measured there](../single-source-of-truth/08-the-gate-on-the-change-nothing-is-deferred.md#what-this-gate-deliberately-does-not-check). A pattern
naming an event is therefore not a claim that a workflow may listen for it: the facet enumerates no
events, and what refuses such a name is the host as the file loads.

This repository's evidence for the type clause and the second event kind is that one entry. Every
other workflow here states no `types:` key and its entry carries no clause, the reading the
omission rule gives it; the rest is exercised by the reader's planted violations and the example
that illustrates the form.
