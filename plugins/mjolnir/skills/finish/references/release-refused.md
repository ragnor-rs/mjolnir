# Finish: a release that refuses, fails or has no exit, step 10

`--tree-dir` is `branch_model.tree_dir` as the configuration states it, and it is not optional
here because the tree is named. It is what the carrier's work-tree reading is keyed on
([`§ 10`](../../../config/schema.md#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it)):
withheld, the reading falls back to *not nested below the checkout*, which answers *no tree here*
for every project whose trees sit under the managed root — and the guard that refuses to break a
claim neither landed nor held here then refuses the ordinary release of this session's own claim,
naming the override reserved for somebody else's work. `--tree` does not cover it: that says which
tree to remove, and the guard asks a different question.

One command gives the claim up, and this role does not assemble it out of git calls. The command is
re-runnable, because a half-released claim is what a failed release leaves. A relative `<tree>` is
the code root's, wherever this session is standing, and a named tree that is not there while the
branch is checked out elsewhere fails the command rather than reading as released — both by
[`§ 10`](../../../config/schema.md#pruning-a-tree-whose-branch-has-landed).

A tree git refuses to remove fails the command, which names the tree, git's reason and what became
of the ref — the reply carries all three, by
[`§ 10`](../../../config/schema.md#pruning-a-tree-whose-branch-has-landed).

A removal asked for from inside the tree is refused by the carrier, naming the tree; the refusal is
cleared by leaving rather than by forcing.

Where no exit is available — a session pinned to its tree before this role ran — the hand-off is
the answer. Then say what is left to remove and where, rather than reporting a release that did not
happen, and say why it was left.
