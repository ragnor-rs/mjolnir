## One entry's two events, and the types the pattern carries

A pattern of `triggers` names an event and a ref, and the types of the event where the workflow
filters on them. One entry of this repository's own has event types that decide something. The
`Nothing deferred` workflow listens for `pull_request` with
`types: [opened, edited, synchronize, reopened, ready_for_review]`, and without a clause for the
types its entry would read `pull_request -> *`, the same text an entry for a workflow naming no
types at all carries.

`edited` is the type that matters. That gate reads the pull request body, and a body corrected in
place pushes no commit — so without the type the check stays red until an unrelated push lands.
Stated only in a comment in the workflow file, the type would be a fact the entry does not carry,
which is what [`schema.md § 2`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#2-code-host)
says `checks` exists to prevent: every consumer reads it and none carries the facts itself.

That workflow needs a second event kind as well. Findings arrive when a review is submitted, with no
commit pushed, so it listens for `pull_request_review` too, and each event states its own types.

The rules are at
[`schema.md § 2 → What a trigger states`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#what-a-trigger-states-the-event-the-types-of-it-and-the-ref);
the argument for each answer:

| Question | Answer | The argument |
|---|---|---|
| Where types live | **Inside the pattern** — `pull_request(edited) -> *` | A workflow with two events gives each its own list, so a key beside `triggers` is a second list aligned by position. And § 17's `counts_when` is stated in this same form on an entry that has no such sibling, so the alternative gives one mapping two vocabularies |
| What an omitted clause means | **The workflow's event block states no `types:` key** | Read as *the host's default set* it is uncheckable: the defaults differ per event, this surface carries none of them, and the table that would supply them is a second statement of the host's vocabulary. Read as *the file states no filter* the comparison is one the workflow file answers by itself |
| Whether the facet should hold types at all | **Yes** | The finishing role needs none: it asks whether a run exists for *this commit*, which a run fired by `edited` is. The already-run guard reads one where no run exists yet and it asks whether the next push reaches the change ([§ 18](../../plugins/mjolnir/config/schema/21-s18-the-guard-on-a-command-the-host-has.md#18-the-guard-on-a-command-the-host-has-already-run)). What needs one most is the consumer that writes a **verifier** rather than data — the drift check at [`§ 2 → The facet against the host's own definitions`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#the-facet-against-the-hosts-own-definitions), which compares the clause against the workflow's own `types:` key in both directions. A facet that could not express the types would leave it reporting drift on a correct entry, green on one it had proved incomplete, or the dimension undeterminable, and each of the three is worse than the key being richer |

The extension stops at the event vocabulary. The event of a review thread being resolved, which that
workflow would need as well, is one no workflow file may name at all —
[stated there](../single-source-of-truth/08-the-gate-on-the-change-nothing-is-deferred.md#what-this-gate-deliberately-does-not-check).
A pattern naming an event is therefore not a claim that a workflow may listen for it: the facet
enumerates no events, and what refuses such a name is the host as the file loads.

That entry is the only one here stating types. Every other workflow of this repository states no
`types:` key and its entry carries no clause, which is the reading the omission rule gives it; the
rest of the grammar is held by the reader's planted violations and the example that illustrates the
form.
