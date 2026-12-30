# Finish: a branch that conflicts with its base, whichever role is running

Read where a check run, a wait or a message of the toolkit names a conflict of this session's branch
with its base. What reads the conflict, what ends by itself and what each agent is owed are
[`§ 2`](../../../config/schema/05-s2-code-host.md#a-branch-in-conflict-with-its-base-and-what-its-session-does)'s.
⛔ The steps are taken in this order, and nobody is asked for a go on them. `<work-root>` is the tree
the message names, and `<base>` the branch.

1. **Stop what judges the old commit.** Stop each agent the message names to be stopped with the
   harness's stop tool, by its id. Where the branch is pushed and the message does not say that the
   cancel was asked for, run from `<work-root>`, with the commit the branch has on the host:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --port host.runs.kind --invoke cancel --argument <the pushed commit>
   ```

   A run under `refused` is named in the reply, and the work goes on. Where the project's host
   makes no runs, the port says so, and there is nothing to cancel.
2. **Wait for each agent that can write**, and start none. When the last one has ended, commit the
   work in `<work-root>`, a half-finished edit of this session's own included, by this role's commit
   rules: nothing is moved aside, stashed or deleted for the merge. An agent whose brief only had it
   read is stopped instead.
3. **Merge the base in**, and resolve each conflict so that both sides' changes hold:

   ```bash
   git -C <work-root> fetch origin <base>
   git -C <work-root> merge origin/<base>
   ```

   One check may be tried on a resolved file with `local_checks.py run --check <check>`, started in
   the background: it is not ended while the merge is in progress. Then commit the merge.
   ⛔ Never a rebase and never a force push.
4. **Take the checks again on the merge commit**, by the step of the role in hand that takes them
   before a push. Where the base moved again and conflicts again, the run ends with the conflict:
   begin at step 1. ⛔ A pass that was ended counts as no failure and uses no fix attempt.
5. **Push**, and wait for the host's runs of the new commit by step 6 of the finishing role. No
   result of an earlier commit is judged.
6. **Dispatch again, on the new commit, each agent that was stopped.** What a stopped one had said
   or half written is no verdict, no review round and no finished document.

⛔ A merge that was offered, approved or admitted before the conflict does not hold for the new
commit: the finishing role's step 8 is taken again from its start. The reply names the conflict,
the files, each agent stopped and dispatched again, and each run the host refused to cancel.
