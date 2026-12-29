## The enforcement half: a guard that refuses, and a place that comes back, part 2

### What this check deliberately does not hold

- **Whether a place a guard took was actually given back.** Nothing in a workflow observes a
  session, and a machine whose session died mid-call has a lease no event will ever reach. The
  `ttl` bounds that to a window.
- **Whether an `approved` for `human_verification` was a check somebody made.** The merge offer
  records what the person picked, off the harness's record of it, and the guard passes `waived` only
  against that pick. A session can still write `approved` through the plain recorder, which refuses
  it only where the last question on the change was the offer and the pick was another, by
  [schema § 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-done-check-a-person-answers-holds-the-merge-before-the-ask-does),
  and where a lost connection cut a question off that is still unanswered, by
  [schema § 11](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-session-at-work-is-kept-awake-and-resumed-after-a-lost-connection).
- **A question that can end the work, put without its mark.** The suite reddens on shipped text that
  joins such a question to one depending on it, and the question hook refuses a call that puts a
  marked one beside another
  ([schema § The loop](../../plugins/mjolnir/config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest)).
  A role that leaves the mark off is caught by neither.
- **Whether the answer in a record is true.** The guard reads that the merge ask was put and
  answered, and who the record says answered it. *Later* is an answer, *unanswered* is an answer,
  and a pass that writes one without having asked has satisfied this check.
  [Schema § 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads)
  holds whether the question was put, because whether a person weighed what they were shown is not
  a property a machine can establish. One record is held further: an approval given in advance is
  read again in the merging session's own transcript, so words nobody typed there allow nothing.
  `_merge_ahead_suite.py` holds that, and it runs inside `_enforce_suite.py --self-test`.
- **Whether the words of an approval in advance were understood.** They are read by English
  wordings. One the reader does not know is no approval and the merge is asked, and
  `_merge_ahead_suite.py` holds a table of each reading. A wording that means something else than it
  says is not caught.
- **Whether the answerer is somebody other than the session.** This procedure's roles authenticate
  as the same credential a person reviews with, so a record the session wrote and a record a person
  wrote are indistinguishable on the host. The key the guard reads is the merge ask, which the
  merging pass itself writes, so the pass that produces the record is the pass the guard then
  holds — as the absent-reviewing-role rule already does in every project mapping no reviewing
  leg. What the record buys is that the question was put at all; the `answered by` column is held
  by the authorship rule.
- **A merge performed by anything but a shell command.** The guard reads a `Bash` command. A merge
  through the host's web interface, through another client, or by an automation rule on the host
  itself reaches no event here — the boundary hook's reach, and the reason the record is written on
  the change: it is still there for whoever reads the history of one that was merged another way.
- **A `claimed_by` that matches the wrong calls, or none.** One pattern is searched for in the text
  of a call, so it takes a place for a call that prints it; a list is read at command positions, and
  a command written after a separator inside a comment still reads as one. The reader refuses a
  pattern that does not compile — a pattern matching nothing is a resource that reads as guarded and
  holds nothing — but a pattern that compiles and matches the wrong commands is a project's own
  statement about its own commands, and nothing here can tell a narrow one from a mistaken one.
- **Work a command puts in the background itself**, with `&` or `nohup`. The call ends as soon as the
  shell returns, so its place is given back while the work runs. Only the harness's own background
  option keeps the place until the process ends.
- **What a probe's count means.** The procedure runs the command and reads one number, or one
  holder per line under `probe_prints: holders`. A probe counting the wrong thing, twice, or stale
  answers this check as a correct one does. The boundary at
  [schema § What the procedure models](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)
  is that the procedure knows nothing of what the probe is probing.
- **Whether a room answer is right, or its grace long enough.** A command printing `room` wrongly is
  believed, and a `room_grace` shorter than the resource takes to come up admits a second holder on
  room the first is still about to use. Both are the project's measurements of its own machine.
- **Which of several identical commands a call was, where the harness gives it no identifier.** Each
  still holds a place of its own, and an ending gives back the oldest of them, so the count is right
  and the place named beside a holder may be its twin's.
- **Which process belongs to which of several identical background launches.** Each lease takes a
  process no other has. Where more match than there are launches, or a foreground run of the same
  command is beside them, none is guessed at and the place counts to its `ttl`, reported.
- **A call refused before it ran whose answer the transcript does not show.** Its place counts until
  the turn ends, or the subagent that made it does, and a backgrounded one to its `ttl`, so the same
  command tried again before then may be refused over it. Every call of a subagent is one: the
  transcript a hook is handed is the session's own, and holds no answer to it.
- **A machine-wide resource nobody stated as one.** The store is keyed by the repository, so two
  clones of one project, or two projects, each admit their own full number until every one of them
  states the same `shared_as`. A name one of them spells differently counts apart in silence:
  nothing here knows the two were meant to meet.
- **What a shared count cannot see.** Two users of one machine count apart, and a holder with no
  lease is unseen where no stated probe reaches the machine.
- **A shared count between live sessions of two adopting projects.** The suite plants two real
  repositories, separate processes with different `TMPDIR` and `HOME`, and every exit event, and
  nothing here has run it between two projects at work.
