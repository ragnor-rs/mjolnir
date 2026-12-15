# Start: which repository the item is in, step 3

Read where § 1's collection carries several code roots, or where the code-root facet's carrier
is `none`.

**Which repository the item is in is resolved by one of the checks**, where § 1's collection carries
several roots: `code_root_stated` is the predicate, and what answers it is one command rather than
this role matching a carrier for itself —
[`§ 4.7`](../../../config/schema.md#47-code-root) states the mapping.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --root-for "<what the item carries>"
```

The values handed over are whichever the facet's carrier holds — every label on the item, the
named field's value, or its title — **quoted**, since a title handed over unquoted arrives
word-split and § 4.7 stops on a list where it expects one string. What comes back is the one root,
with the path and the repository every step after this one addresses; an item naming none, an item
naming something no root answers to and an item naming two are each a **failed predicate**, carrying
what the item held — reported with the rest of the list rather than stopping the pass early, and
never resolved to the first root.

⛔ **The root is resolved before the checks that read a ref in the item's own repository** —
`claim_free` and `ref_exists` each do — and § 5 states what a project ordering them the other way
gets: those checks reported unanswered, since there is no repository to ask. Where the project
carries one root this is the root it has, whatever an item carries; where the facet's carrier is
`none` the root arrives on this role's invocation and the reply says so, which is a stated absence
§ 4.7 reports rather than a fault.
