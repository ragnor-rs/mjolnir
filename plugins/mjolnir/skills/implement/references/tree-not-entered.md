# Implement: a session not standing in the item's tree, step 2

**Where the session is not standing in the item's tree** — this role addressed by name on a branch
somebody cut earlier — the tree is read rather than composed:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/claim.py" status --repo-root <code-root> --item <number> \
  --tree-dir <tree-dir>
```

A claim that is free is a stop: an item with no published ref has not been started, and the remedy
is the starting role. A claim another session holds is a stop too, with the refusal reported as it
came back. This role proceeds on its own tree, standing in it — by
[`§ 10`](../../../config/schema/13-s10-branch-model.md#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it)'s
rule, a tree addressed by path satisfies every call taking a root and none of the tools that do
not, so an edit made from outside the tree lands wherever the session is standing.
