# Implement: a session not standing in the item's tree, step 2

**Where the session is not standing in the item's tree** — this role addressed by name on a branch
somebody cut earlier — the tree is read rather than composed:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/claim.py" status --repo-root <code-root> --item <number> \
  --tree-dir <tree-dir>
```

A claim that is free is a stop: an item with no published ref has not been started, and the remedy
is the starting role. A claim another session holds is a stop too, with the refusal reported as it
came back — the report's `holder:` line says which session holds it
([`§ 10 → The session holding a claim`](../../../config/schema/13-s10-branch-model.md#the-session-holding-a-claim)),
and entering that tree is refused by the entry guard whatever the role decides. Where that session
is still running and does not want the item, it gives the claim up itself, with the branch, tree and
change kept: the reply gives the person the command to have it run,
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/holder.py" hand-over --root <code-root> --item <number>`.

- ⛔ **A `took over:` line**, from the entry or from the first store write, is said in the reply:
  the session that held the claim ended or handed it over, as the line says, and this one now holds
  it.
- ⛔ **A holder that recorded no end** (`holder: … may have crashed`) is put to the person through
  the harness's question tool, alone and with the header `Claim: go?`, by
  [`§ The loop`](../../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest),
  with two options: take it over, or leave it. Only on their answer
  to take it over is `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/holder.py" adopt --root <code-root>
  --item <number>` run, and never unasked.

This role proceeds on its own tree, standing in it — by
[`§ 10`](../../../config/schema/13-s10-branch-model.md#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it)'s
rule, a tree addressed by path satisfies every call taking a root and none of the tools that do
not, so an edit made from outside the tree lands wherever the session is standing.
