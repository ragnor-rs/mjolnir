# Deploy: the conditions the tree is held to, step 3

**And held to what the entry's `tree` states**, which is
[`§ 33 → What the tree must be`](../../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#what-the-tree-must-be-for-the-deploy-and-for-the-advance)
and is read by its own carrier:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_tree.py" --target "<the entry's name>" \
  --at-commit "<the commit this invocation names>"
```

`--at-commit` is passed only where the invocation names a commit, and is never filled in
with the tree's own. Exit 1 is a **stop before the go**, every condition not met named with what
the tree held; exit 4 lets the deploy run and holds every advance, which step 5 shows and step 8
reads again; exit 3 is a target stating no condition, reported as that and never as conditions
met; exit 2 is a configuration that could not answer, and a stop before the go naming it.
⛔ **Nothing is fetched or pulled to meet a condition** — that is the project's own command,
run before the deploy is asked for.

**Step 10's reply reports every tree condition**: whether it was met, what the tree held and what
it stopped.
