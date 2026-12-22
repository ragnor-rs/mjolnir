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

## What the stack left once it stopped

⛔ It is removed, or named with why it stays, before the landing is reported. The reply never tells
the person to delete it and never asks whether to
([`§ Nothing is deferred`](../../../config/schema/03-the-loop.md#nothing-is-deferred)).

**Where the project states `resource_left`**, the release does it
([`§ 10`](../../../config/schema/13-s10-branch-model.md#what-a-stopped-stack-leaves)), and the reply
carries each line it reports removed or kept, with its reason. Where the person has said in this
item that something of the stack stays, their words are recorded **before** the release:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/claim.py" keep --repo-root <code-root> --tree <tree> \
  --resource "<the line as resource_left prints it>" --why "<the person's words>"
```

A listing that prints it only once the stack is down answers that it does not print it now, and the
choice is recorded all the same. The line is then written as the listing will print it: one it never
prints has the release remove nothing of this stack's, and the reply names what stayed for that.

**Where it states none and this session stood the stack up**, the release reads nothing of it and
this role clears it:

1. Before the release, list what the stack made, by the name or the label its tool gave this
   tree's stack: its containers, its networks, its volumes and the images built for it.
2. After the release, remove by name what that list holds and this tree's stack alone made. ⛔ Never
   a command that removes whatever is unused on the machine: it reaches other trees and other
   projects.
3. Name in the reply, with its reason, what stays: a thing another tree, the main checkout or
   another project uses, one the person or a document of the project keeps, one whose owner could
   not be told, and one whose removal was refused, with what refused it.
