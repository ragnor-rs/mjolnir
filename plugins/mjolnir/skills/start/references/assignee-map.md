# Start: the identity a role-to-person map answers with, step 4

⛔ **Where the project carries a role-to-person map, the identity written is the one that map
answers with**, looked up by the carrier rather than left to whoever is running. The role is the
one the gate's `assignee_matches_role` names, or `--assign-role` where the gate names none.
[`§ 27`](../../../config/schema/30-s27-the-role-to-person-map.md#27-the-role-to-person-map) states
why: the gate compares the person on an item against that same map, so an assignee written as
*whoever took it* is one the gate is configured to reject. Where the lookup stops — no map carried,
no role named, a pointer that did not resolve, a map naming no such role — the write falls back to
the identity the tracker authenticates as.
