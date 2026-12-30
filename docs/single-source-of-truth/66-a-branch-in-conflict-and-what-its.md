## A branch in conflict, and what its session is told

`plugins/mjolnir/scripts/conflict_watch.py` tells a session that a branch it holds conflicts with
its base. What it reads, when, and what each agent is owed are [schema
§ 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#a-branch-in-conflict-with-its-base-and-what-its-session-does)'s.
The reading itself is `_base_conflict.py`'s, which the commands that run checks use too, so a
conflict means the same everywhere. `_conflict_watch_suite.py --self-test` runs as the check
`Conflict watch`, over planted repositories, transcripts and a planted clock.

| The arm | The event | What it does |
|---|---|---|
| `hook` | after every tool call | renews the claims the session holds, whatever follows, and once a minute reads their branches |
| `hook` | the session's end | marks those claims as ended, and reads no branch |
| `idle` | the end of a turn, and a question put to the person | reads every 30 seconds until its limit, has the host's runs cancelled at a conflict, and brings the session back |
| `guard` | the start of an agent | refuses one that can write while the branch is in conflict |

The hold on a merge is an arm of [the shell guard](24-the-enforcement-half-a-guard-that-refuses.md)
instead, since that is where every other refusal of a git call is made. What it and `guard` refuse
is [schema
§ 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-merge-into-an-items-branch-and-an-agent-that-writes-held-while-it-conflicts)'s.

**One process serves the claim's lease and the reading.** Both follow every tool call, and a second
process for the reading would cost each call its start. Inside the minute the reading costs the age
of one file.

**The watch belongs to the turn that ended last.** Each end of a turn starts one, and a newer one
ends the older by the token both keep beside the clone's other records. It ends too where the
session is gone, or no claim is left to read. It is started only where the harness says that the
session is interactive: a headless run waits for its hooks, so a watch would hold it open.

**The acceptance conditions of the whole behaviour have a test each**, in
`plugins/mjolnir/scripts/_conflict_criteria/`, except two that rest on what a session does by
itself: that it merges the base with a commit and never forces a push, and that a critic it waits on
in the foreground is stopped. Each plants a code host, a remote and several sessions, and reads only
what a session sees. `_conflict_criteria_suite.py --self-test` runs them side by side as the check
`Conflict criteria`. One of them takes out one decision of the scripts at a time and holds that a
suite then fails.

**What a self-test cannot show** is that the harness brings an idle session back, delivers the
message after an answered question, and stops an agent. Those, and the first of the two conditions
above, are read in live sessions. The second has no such reading: every role starts its critics in
the background, and what is read is the text of the roles.
