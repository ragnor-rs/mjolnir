# Start: entering the tree over agents still running, step 5

⛔ **The entry is never made silently over an agent this session dispatched and that is still
running with a shell**: from the entry on, every shell call it makes outside the tree is refused.
[`§ 10`](../../../config/schema/13-s10-branch-model.md#what-entering-a-tree-does-to-the-agents-a-session-dispatched)
states the rule and what reads it. Where the entry is refused naming agents, wait for each one's
completion notification and enter then, or stop it and name in the reply what it leaves
unfinished. Neither answer is a stop of this pass, and entering by another route is not a third
one. The same reading, asked of a transcript by hand:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/entering.py" running --transcript <the session's transcript>
```
