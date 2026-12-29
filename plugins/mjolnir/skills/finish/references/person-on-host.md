# Finish: a merge the person makes on the host, steps 8, 10 and 11

This is read on two conditions: the project states `merge.mode: person_on_host`, or the merge ask
was answered that the person merges on the host.
[`§ The loop → A merge a person makes on the host`](../../../config/schema/03-the-loop.md#a-merge-a-person-makes-on-the-host)
states the rule for both. ⛔ No merge call is made on either.

## Before the wait

**Under `merge.mode: person_on_host`**, step 8's six establishments are made exactly as they are
under `ask`. The policy is not run, the merge question is not asked, and nothing is recorded. The
guard refuses every merge here, and its refusal is the setting working. No merge offer is composed:
`human_verification` is put alone in step 7, and nothing waives it here. ⛔ No guard stands at a
merge made on the host, so where the change edits a rules file `rules_files.py check`, as
[`open-the-change.md`](open-the-change.md) runs it, is run again before the change is named as
waiting, and its exit 1 or 2 is a stop.

**Where the ask was answered so**, the establishments are already made, and the answer is recorded
as *later* with the words as given before the wait starts. A rules file is checked again here too.

On both, the message before the wait names the change by its address on the host, read as
[*The ask names the change by its address on the host*](../../../config/schema/03-the-loop.md#the-ask-names-the-change-by-its-address-on-the-host)
states, on the `PR` line, with the person's merge in the brackets of the `Current step` line. Under
`person_on_host` it also quotes the reviewing leg's record and the `Evidence` summary, as an ask
would, and each line `research.py choices --item <the item>` prints, a choice taken by
[the test § The loop states](../../../config/schema/03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked).
⛔ One printed `decide: true` withdraws step 8's sixth establishment here: it is put as a question
of its own, with its options, and its answer kept by `research.py answer-choice`, with the option,
the person's words and who gave it, before the change is named as waiting. An answer that picks
another option sends the work back, and nothing waits.

## The wait

⛔ Run this in the background, with the longest time limit the harness takes, so that its end
re-enters the session:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --port host.runs.kind --invoke await_merge --argument <number>
```

[`§ 29`](../../../config/schema/32-s29-the-hosts-run-operations.md#the-run-operations-and-what-each-absence-does)
states its interval, its bound and its request budget. No loop is written by hand beside it. Where
the port has no such operation, nothing waits: the reply says so, and the change is read when this
role is entered on it again. When it ends, the pass goes on where it stood:

| what it answers | what this role does |
|---|---|
| `ended: merged` | this answer is the host's own record of the merge, so it is the read-back and no other is made. Then the checks standing after `merged`, step 9, and step 10 as below. A merged head that is not the head the change was named at is said in the reply |
| `ended: closed` | nothing is released. The reply says the change was closed unmerged |
| `ended: timed_out` | nothing is released. The reply says the change was still open when the wait ended |
| `ended: throttled`, a failed call, or a wait stopped from outside | nothing is released. The reply says which, and that whether the change merged is not established |

⛔ The wait is not started again by itself after any of them. Where the person says they merged
while it runs, the wait is stopped and the host is read: their word starts the read and never
stands for it.

**Entered again on the change, the same command is run**: a change already merged or closed is
answered by its first read and goes on by the table, and for one still open this entry is what
starts the wait again.

**Where the item's move after the merge is the person's**, as `port.py --after-merge` answers
`person`, *later* is no go for it, and under `person_on_host` nothing was asked. Once the change is
merged this role asks for that move alone, through the question tool, naming the status and the item
by identifier and title. On a yes it writes the answer as a comment on the item through the port,
quoting it with who gave it, and makes the move with that comment's address as `--approval`.
Without one the move is reported unmade.

## Step 10, around the release

**One command comes before the release.** It reads the host's record of the change again, and
exits 4 without acting on a change the host does not report merged:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/prune.py" host-merged stop --change <owner>/<repo>#<number> --skills-root <skills-root>
```

`stop` is [`stop_on_merge`](../../../config/schema/13-s10-branch-model.md#the-resource-a-merged-changes-tree-holds)'s stop,
and says so where that key is off. Its line goes in the reply as it came back. Then the tree is left
and released, and the shared checkout is brought up to the merge, as step 10 states for every
landing.

## Step 11's reply carries

- how the wait ended, in the words of the table above, and the change's address;
- the `host-merged` lines as they came back, where the change merged;
- under `merge.mode: person_on_host`, before the wait ends, the change's address as waiting on the
  person's merge in place of the ask.
