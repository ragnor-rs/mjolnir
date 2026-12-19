# Finish: an argument that is a change's address, step 2

The item number is the host's record of what that change closes, never the address's last path
segment. A change's address can end in a live item number — change 132 closed item 76 — so the
segment finishes an item nobody named, and step 2's stop only catches the arm with a branch to
check. Where keys aren't integers no segment is an item key.

Reading what a change closes is a capability and not a given
([`§ 3`](../../../config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)).
Where it is unavailable this role says so and asks for the item number.
