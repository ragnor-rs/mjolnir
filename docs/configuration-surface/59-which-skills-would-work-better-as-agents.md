## Which skills would work better as agents, measured

Ruling [100](../divergences-and-rulings/10-4-the-rulings-part-7.md#100-where-each-skill-runs-in-the-session-or-as-an-agent)
rests on these figures. None of them moves a skill.

### What each skill spent

`session_figures.py read` over this repository, from 2026-12-18T00:00Z to 2026-12-25T00:00Z: 128
sessions, 12,453 requests, 237 subagent transcripts, none unread. Tokens are window tokens in
millions, in the session and in the agents the skill started. *Added* is the median a run grew the
window by. It leaves out each run the window was compacted in, whose growth cannot be read: 16 of
`review`, 8 of `file-work-item`, 4 of `save`, 3 of `finish` and 2 of `implement`. Those are long
runs, so the medians read low. Questions are a lower bound.

| skill | runs | session | agents | added | questions a run |
|---|---|---|---|---|---|
| `review` | 70 | 1,038 | 80 | 79,716 | 0.81 |
| `implement` | 74 | 641 | 341 | 71,265 | 0.34 |
| `finish` | 82 | 436 | 16 | 29,236 | 0.29 |
| `save` | 72 | 271 | 8 | 17,778 | 0.15 |
| `file-work-item` | 33 | 185 | 39 | 40,387 | 1.03 |
| `start` | 97 | 140 | 1 | 32,731 | 0.28 |
| `load` | 10 | 10 | 0 | 36,347 | 0.30 |
| `close-out` | 1 | 2 | 0 | 32,826 | 1.00 |

The other ten skills had no run. On 2026-12-25 up to 17:00Z, 17 sessions added one run of
`cut-release` and none of the other nine or of `close-out`.

### How the trials ran

- A skill was tried where it had 10 runs over 5 sessions, added a median of 7,000 tokens or more,
  asked at most one question a run, and gave a result that can be handed back or read from a
  record. `implement` and `review` were tried in any case. That left out `start`, whose result is
  the session holding the claim, `finish`, which writes to the host, `save`, which writes what
  only the session knows, and `file-work-item`, which asks more than one question a run.
- Each issue ran in a repository of one commit, the one its work began from, with no network and
  no tracker, on that commit's own plugin. Both arms of `implement`, and both of `review`, were
  forked from one session, and the parent's spend was subtracted. `review` started from the tree
  the in-session `implement` arm left. The arms of `load` were sessions of their own, so their
  costs include the opening of the session.
- Nobody could answer a question. An arm that would have put one took its own recommended option.
- Every arm and every judge ran `claude-opus-5-6` at medium effort, on Claude Code 2.1.355, on
  2026-12-25. The cost is the harness's own total over the session and its agents.
- A critic read each end state under a random name, and only a defect its probe reproduced counts.
  *Red* is a mirrored check red at the end and green at the start.
- The rule, fixed before the first run: a skill moves only where the pooled cost is lower as
  agents, it is lower on two issues in three, and neither count is higher; or where neither count
  is higher, one is lower, and the pooled cost is no higher. A close result added #895 and #888.

### `implement`

| issue | arm | cost | tokens | output | window at the end | defects | red |
|---|---|---|---|---|---|---|---|
| #893 | session | $2.49 | 2.52M | 45.1k | 211,382 | 6 | 0 |
| #893 | agents | $3.26 | 3.85M | 63.0k | 125,414 | 5 | 0 |
| #898 | session | $3.18 | 3.62M | 39.0k | 288,409 | 2 | 0 |
| #898 | agents | $3.58 | 5.48M | 53.9k | 122,222 | 1 | 1 |
| #903 | session | $4.53 | 6.51M | 51.2k | 357,341 | 1 | 0 |
| #903 | agents | $4.05 | 6.48M | 55.1k | 116,732 | 1 | 0 |
| #895 | session | $5.02 | 8.98M | 56.6k | 315,594 | 3 | 1 |
| #895 | agents | $3.77 | 5.13M | 57.5k | 117,518 | 4 | 1 |
| #888 | session | $1.68 | 2.14M | 23.5k | 169,693 | 1 | 0 |
| #888 | agents | $1.57 | 1.63M | 24.9k | 97,248 | 0 | 0 |
| all | session | $16.90 | 23.8M | 215.3k | | 13 | 1 |
| all | agents | $16.23 | 22.6M | 254.5k | | 11 | 2 |

### `review`

| issue | arm | cost | tokens | output | window at the end | defects | red |
|---|---|---|---|---|---|---|---|
| #893 | session | $2.71 | 3.80M | 40.9k | 288,683 | 5 | 0 |
| #893 | agents | $3.43 | 3.98M | 57.4k | 247,916 | 5 | 0 |
| #898 | session | $4.60 | 5.09M | 54.4k | 123,914 | 2 | 0 |
| #898 | agents | $4.42 | 6.87M | 47.4k | 328,633 | 2 | 0 |
| #903 | session | $4.82 | 5.41M | 54.5k | 226,465 | 2 | 0 |
| #903 | agents | $5.23 | 5.29M | 65.5k | 77,635 | 0 | 0 |
| #895 | session | $5.12 | 5.87M | 65.4k | 206,185 | 4 | 1 |
| #895 | agents | $6.58 | 7.49M | 78.2k | 355,800 | 1 | 0 |
| #888 | session | $1.84 | 2.33M | 19.0k | 227,342 | 0 | 0 |
| #888 | agents | $2.78 | 3.24M | 31.5k | 196,454 | 0 | 0 |
| all | session | $19.09 | 22.5M | 234.1k | | 13 | 1 |
| all | agents | $22.44 | 26.9M | 280.0k | | 8 | 0 |

### `load`

Three states of a paused issue, with the tracker's answers recorded once and played back to both
arms. A defect is a wrong or missing fact in the reply. A few lookups of a pull request had no
recorded answer and were refused: one of the agents' arm on #893, one of each arm on #898, and two
of the session's arm on #903. Every reply said the pull request was unread, so none counts as a
defect.

| issue | arm | cost | tokens | output | window at the end | defects |
|---|---|---|---|---|---|---|
| #893 | session | $0.90 | 0.51M | 6.8k | 99,216 | 1 |
| #893 | agents | $0.79 | 0.59M | 9.9k | 31,125 | 4 |
| #898 | session | $0.89 | 0.66M | 9.9k | 86,003 | 1 |
| #898 | agents | $1.14 | 1.00M | 9.0k | 30,835 | 1 |
| #903 | session | $0.81 | 0.68M | 8.0k | 80,601 | 2 |
| #903 | agents | $0.77 | 0.53M | 8.5k | 30,733 | 3 |
| all | session | $2.60 | 1.86M | 24.7k | | 4 |
| all | agents | $2.71 | 2.13M | 27.4k | | 8 |

### What the smaller window is worth to the next skill

The rule costs an arm at its own end, and an agent leaves the session a smaller window. So
`review` was also run in the session from the end of the as-agents `implement` arm. This was added
after the first results and decides nothing. Both skills together, on #893, #898 and #903:

| `implement` ran | cost of both | defects | red |
|---|---|---|---|
| in the session | $22.33 | 9 | 0 |
| as agents | $22.08 | 8 | 1 |

### What these trials do not establish

- **Whether a small difference is chance.** Each arm ran once an issue. Several issues stand in
  for several runs, and nothing gives a spread for one issue.
- **What a question costs an agent.** None was put in a trial, so no figure holds the price of
  returning one, asking it and starting a fresh agent.
- **That one red check is the skill's place and not chance.** `implement` as agents turned two
  checks red and one in the session. With one each it would have met the rule's second half. The
  judge read each red twice. An earlier single reading of the #895 session arm was red on
  `Documents` too, and four repeats on the same tree were green, so the table counts one.
- **What moving `implement` and `review` together costs.** Only one of the two moved in any trial.
- **What the window `load` leaves is worth.** It was not run into a later skill.
- **The effort an agent ran at.** Its transcript names the model, and the effort is the one the
  session was started with.
- **Clean separation between runs.** They shared the sandbox's temporary directory. One agent of
  the #893 `implement` arm started another run's script there, which failed at once and changed
  nothing.
- **An adopting project, another model or another effort.** Every issue was this repository's.
