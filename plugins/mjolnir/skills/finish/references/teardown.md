# Finish: a teardown, a resource or a stack, step 10

Where the project states a `teardown`, step 10's release runs it and this role does not
([`§ 10`](../../../config/schema/13-s10-branch-model.md#the-teardown-a-removal-runs-first)): one that failed fails the
command with the claim whole, and the reply carries its reason. So does a tree whose resource is
still up, or whose check went unanswered
([`§ 10`](../../../config/schema/13-s10-branch-model.md#the-resource-a-tree-started-and-the-removal-it-holds)): the reply
names the resource or the reason, and the command is run again once that is cleared.

A stack step 7 stood up is stopped by that same teardown, and the resource check keeps the tree
while it is still up. [`§ 53`](../../../config/schema/56-s53-the-running-change-a-persons.md#53-the-running-change-a-persons-verification-is-handed-with)
requires both beside a target, so this role runs no stop of its own.
