## 1. Hard contradictions — opposite instructions, each with a reason

Seven questions that have opposite answers, each with a stated reason. None can be resolved by
preferring the longer or the newer form.

| # | Question | The positions |
|---|---|---|
| 1 | Staging a commit | **Never stage everything**; name paths. Reason: parallel sessions, secrets, build output — against — **always stage everything**, never cherry-pick. Reason: with no reviewer and no branch, an unstaged file is simply missing next session. Between them: stage everything *unless* it would sweep unrelated artifacts |
| 2 | Commit message mechanism | A heredoc into a **temporary** path, committed from the file. Reason: a fixed path is a race between two sessions — against — **never a heredoc and never a file**, use repeated message flags. Reason: heredocs persist as literal permission-allowlist entries. A heredoc into a **fixed** path is the third form |
| 3 | Commit message style | Match the recent log's style — against — **do not read history for style cues**; concise wins regardless |
| 4 | Do rework and overhead count toward logged hours? | **No** — excluded from the hours *and* the wording — against — **yes**, with overhead counting toward hours and merely absent from the wording |
| 5 | The half-hour rounding tie | An exact quarter rounds **down** — against — an exact quarter rounds **up** |
| 6 | May the bookkeeping role write to the tracker? | A full sweep including a terminal state — against — **only** the in-flight state — against — **no writes at all**: read, compare, report |
| 7 | A dirty tree at start | **Abort** — against — **report and continue**, because the branch goes in a fresh worktree so nothing here is touched |

Two structural observations shaped the rulings:

- **(1) and (2) interact.** Position A on both is coherent and so is position B on both, but A on
  staging with B on the message mechanism loses the multi-paragraph message entirely.
- **(4) and (5) are the same disagreement twice** — whether the log measures delivery or time
  spent. Deciding that once settles both. (5) matters additionally because a checker that
  *enforces* the grid fails files written under the other answer outright.
- **(6) was never really a contradiction.** It is the status-writer model, correctly configured
  in different ways. It belongs in configuration, and that is where it went.
