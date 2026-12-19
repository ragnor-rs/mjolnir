# Finish: a fallback the port took, or an advance asked for, step 9

[`§ 3`](../../../config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)
states each operation's fallback and the port reports which one was taken. The role improvises
nothing here: where the closing reference is unavailable the body carries none and the item moves
separately; where the advance is unavailable the role asks for it; where that is unavailable too,
the move is reported for whoever does make it. Say which fallback was taken, rather than reporting
the item as moved.

An advance this role asks for is asked by role, with `--advance-to`, and where that status states
several writers
([`§ 4.2`](../../../config/schema/07-s4-work-item-facets.md#a-status-several-writers-reach-a-class-of-item-each))
it carries `--path <path>` once per path the item's changes touched. A refusal there is reported
with the writer it names, or with the reason it names none.
