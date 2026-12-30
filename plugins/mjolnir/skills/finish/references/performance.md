# Finish: a `performance` check, step 7

What each reading does to the merge is
[`§ 60`](../../../config/schema/67-s60-the-performance-a-project-holds-a-change-to.md#how-a-target-is-measured-and-what-each-reading-does-to-the-merge)'s.
Measured last before the merge ask, at the pushed head, standing in the item's tree with nothing
uncommitted in it: a run whose configuration is another checkout's is refused. ⛔ A push after it
asks for all of this again.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/performance.py" decide --root <work-root> \
  --base <the ref the change merges into>
```

- **Exit 3** ⇒ neither side states a target, and the reply says nothing of it.
- **Exit 2** ⇒ the reading could not be taken. The check is unanswered, with the reason as printed.
- **Exit 0** ⇒ measure, in the background by
  [`§ 2 → A check run and a wait for one are started in the background`](../../../config/schema/05-s2-code-host.md#a-check-run-and-a-wait-for-one-are-started-in-the-background). Each run is awaited to its end, never left behind:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/performance.py" measure --root <work-root> \
  --base <the ref the change merges into>
```

| what `measure` prints | what this role does |
|---|---|
| `asked_first` | puts each cost to the person, one question per run. On a yes, runs the `--spends` command the line names, and nothing else with it. On a no, runs its `--refused` command, which measures nothing and leaves the target unread. A refused run at the base records nothing |
| `waiting_on_the_host` | waits the run out through the runs port in the background, then measures again. Where `settle` names the workflow under `not_reached`, `--target "<its name>"` records that no run is coming, and the target is unread |
| `left_running` | names it in the reply: a copy the project's own command did not stop |
| `details` | reads them to find the fault. They stay in the session, since a command's output may carry a private value |
| a target that is missed | fixes what the change made slower, and measures again after the push. ⛔ A limit is moved only on the person's word, and the ask then names it |
| a target that is unread | fixes what stopped the reading. `--target "<its name>"` measures it again at the same head, and both runs are shown |

⛔ A miss is never answered by measuring again in the hope of another figure: it stands at its head.

Then the comment is posted on the change exactly as printed, its first line included, since the
merge guard reads that line:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/performance.py" comment --root <work-root> \
  --base <the ref the change merges into> > <a file outside the tree>
gh pr comment <the change> --repo <the repository> --body-file <that file>
```

⛔ Where the list carries no `performance` check and `decide` still prints a line under `loosened`,
the change took the check or its targets away. The comment is posted and the merge ask names each
line.

The check passes where `read`, with the same arguments, exits 0. Exit 1 is a stop at this check: no
merge is offered, and the reply names each target that holds, its figure and its limit.
