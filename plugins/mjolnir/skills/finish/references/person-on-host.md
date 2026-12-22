# Finish: `merge.mode: person_on_host`, steps 8, 10 and 11

**Where the project states `merge.mode: person_on_host`, the merge is the person's on the host, and
this step stops here.** [`§ The loop → A merge a person makes on the host`](../../../config/schema/03-the-loop.md#a-merge-a-person-makes-on-the-host)
states the rule. What this role does under it:

- **Before the merge, step 8's six establishments are made exactly as they are under `ask`.** Then
  the reply names the change by its address on the host, read as
  [*The ask names the change by its address on the host*](../../../config/schema/03-the-loop.md#the-ask-names-the-change-by-its-address-on-the-host)
  states, on the `PR` line, with the person's merge in the brackets of the `Current step` line. It
  also quotes the
  reviewing leg's record and the `Evidence` summary, as an ask would. ⛔ No merge call is made, the
  policy is not run, the merge question is not asked, and nothing is recorded. The guard refuses
  every merge here, and its refusal is the setting working. A wait is waited out, so the pass ends
  with the change open. ⛔ No guard stands at a merge made on the host, so where the change edits a
  rules file `rules_files.py check`, as
  [`open-the-change.md`](open-the-change.md) runs it, is run again before the change is named as
  waiting, and its exit 1 or 2 is a stop.
- **Entered again on the change, the change's state is read first**, with step 8's read-back. A
  change still open is reported as still waiting, and one closed unmerged as closed. ⛔ Neither
  releases anything, so steps 9 and 10 do not run. A change the host reports merged takes step 9,
  then step 10 with its two `host-merged` steps. The rest of this step, the policy and the ask
  included, is not this setting's.

Step 10, around the release:

**Under `merge.mode: person_on_host` one command comes before the release and one after it**, by
[`§ The loop → A merge a person makes on the host`](../../../config/schema/03-the-loop.md#a-merge-a-person-makes-on-the-host).
Each reads the host's record of the change again, and exits 4 without acting on a change the host
does not report merged:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/prune.py" host-merged stop --change <owner>/<repo>#<number> --skills-root <skills-root>
# leave the tree, then step 10's release
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/prune.py" host-merged forward --change <owner>/<repo>#<number> --skills-root <skills-root>
```

`stop` is [`stop_on_merge`](../../../config/schema/13-s10-branch-model.md#the-resource-a-merged-changes-tree-holds)'s stop,
and says so where that key is off. `forward` fast-forwards the shared checkout's copy of the base
branch, or says why it left the checkout untouched. Both lines go in the reply as they came back.
Exit 3 means the project states another value, and neither command is run under one.

Step 11's reply carries:

- under `merge.mode: person_on_host`, the change's address as waiting on the person's merge in
  place of the ask, or, on a pass entered again, the state the host reported and the `host-merged`
  lines as they came back;
