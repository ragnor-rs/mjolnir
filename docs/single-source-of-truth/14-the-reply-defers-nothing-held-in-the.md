## The reply defers nothing: held in the session, not on the gate

`plugins/mjolnir/scripts/check_reply_defers_nothing.py`, on a `Stop` hook, holding
[schema § Nothing is deferred](../../plugins/mjolnir/config/schema/03-the-loop.md#nothing-is-deferred) over one
artifact: the reply a role writes in the session.

It has three arms, and none holds a property of prose. The grammar arm holds work the reply names
and the turn does not do. The goal arm holds the item's goal, and is
[its own subsection](15-the-reply-defers-nothing-held-in-the.md#the-goal-arm-read-from-the-ledger-never-from-the-reply). The entry arm holds a
started item to its next leg, and is
[its own subsection](15-the-reply-defers-nothing-held-in-the.md#the-entry-arm-read-from-the-turns-tool-calls-never-from-the-reply). Every
other property of a reply — its opening, its length, its register, its emphasis, how it states
uncertainty — is a rule
[§ 8](../../plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role) states and a
session reads, and no check in this tree reads one.

Every hand-back made on `Stop`, by this check, `save_owed.py` or `window.py`, is recorded through
`plugins/mjolnir/scripts/_hand_back_store.py` and read by `stop_log.py` beside it, whose own suite
runs as the `Stop log` workflow and is stated in `host.checks`. What it keeps and what each arm's
record says are
[their own subsection](#what-each-arm-handed-back-and-whether-it-was-right).

It runs only in a project that states a configuration, by
[schema § 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-hook-in-a-project-that-states-no-configuration),
asked before the reply is read, so a reply in a project that adopted nothing gets no hand-back and
no report, and nothing is recorded about the turn: a project adopting the toolkit mid-session would
otherwise find its one hand-back already spent by a turn that was held to nothing.

It is a hook rather than a gate because the reply is the only artifact the loop produces that no
later check reads: no commit, no body, no thread. Work named there and not done is green
everywhere downstream. A `Stop` payload is the only place a finished reply exists — the harness
hands over `last_assistant_message`, which the grammar arm reads as sent. The transcript the payload
names is read by the entry arm for the turn's tool calls, and by the goal arm for the agents still
running; neither reads the reply out of it.

The hand-back is `decision: block` with the findings as `additionalContext`, which the harness's
documented contract makes the field the writer reads back; the `reason` beside it is shown to the
person. It blocks at most once per turn, keyed on the harness's own `prompt_id` under
`CLAUDE_PLUGIN_DATA`, because a hook that also blocked the answer would hold the session open on a
judgement a forbidding check cannot make. The grammar and entry arms share that one marker: where
both find something on one stop, the one hand-back carries both, and a turn either has handed back
is not handed back by the other. A payload naming no turn cannot be guarded, and that is **reported
rather than treated as a spent hand-back**, naming which half could not be established.

It asks for the work and never for text — the form [§ Nothing is
deferred](../../plugins/mjolnir/config/schema/03-the-loop.md#nothing-is-deferred) states. Asked to
replace a parked span or re-send the reply, the cheapest compliant answer is to delete the sentence
that named the parked work, and **no work item moves**.

The work it asks for goes under the item the session holds, read off where the session stands: a
branch whose leaf opens with an item's number or key, which the host does not record as landed. On
the integration branch or a branch naming no item, the claims the session took answer instead: an
item held in a tree elsewhere keeps the held route, naming the tree. Where the item landed — its
tree is gone, or its commit is one a merged request on the host carries — the hand-back reopens it
and takes it again, by [§ What holds found work to its
item](../../plugins/mjolnir/config/schema/03-the-loop.md#what-holds-found-work-to-its-item). Only a
session that has had no item is asked for a new one filed and started. Its reads share one budget
under the carrier's timeout, and none starts without time left. Three limits stand: a landing the
host could not be read for keeps the held route and says so, while a project with no code host to
ask keeps it silently; a tree that committed past the merged head reads as held; and an item closed
with no pull request reads as held, because no host record joins its branch to the closing.

### Which field of an answer reaches the writer

`systemMessage` never reaches the writer: the harness writes it to the transcript and shows it to
the person, and the next turn does not carry it. So a reported finding is a line to the person and
nothing else. For `additionalContext` the opposite holds: an answer carrying it is followed by a
further reply, so **injecting context costs a reply whether or not the answer blocks**.

A false hand-back can cascade: a reply *about* this check can redden on this check's own vocabulary.

### The forms a reply closes on over work it could do

A reply can work around a fault on every command and then close on a `### Still open` heading over
work it could have done, or on a sentence saying what *would make* a check *work here again*.
Unread, each of those shapes is green, and only the person catches it, after the turn has ended. The
forms that read them, each taken in the turn-final reply — an assistant text with no tool call after
it, which is what a `Stop` payload carries:

| form | reading |
|---|---|
| a `Still open` or `Not done` heading or label, a list item's included, qualifier allowed, not answered by an absence that defers nothing | two honest senses are carved and planted: a save naming an artifact the project keeps no place for, and a stopped start listing the steps it never reached. Some honest reports remain red — a judgement not to write something, a reading that could not be taken. The rest are work, or a person's go, listed instead of done or asked. It is the one form held past this arm's safe direction |
| a piece of work, its noun the subject, *still open* | a parking. The bare noun list is not used: it also reddens states — a fix version, a check run |
| *would make … work/pass/run … again* | a remedy named and not taken |
| *would fix it* | a parking. An option row or item naming a cost is carved, as the asking form, and so is a hypothesis reported as tested (*whether … would fix it*) |
| *you could* with a repository act | work handed over. *You can* is not read: a reply uses it to tell the person how to act |

`Remaining` and `Outstanding` are not read as headings: a report of fixes and a backlog table carry
the first honestly, and nothing supports reading the second.

These forms are read only where they hand work over:

| form | sent back |
|---|---|
| `left out` | only where the writer is its subject, as in `I left out the two arms` |
| `what is left` | as a heading or a label, `What's left:` |
| `left open` | where the writer left it so, `I left the second arm open`, or where it stands open now |
| `follow-up` | where it is promised or stands as work, `I'll fix it in a follow-up` |
| `a later session` | where work is put off to it, `that waits for a later session` |

`no` counts as a denial the way `nothing` and `none` do. § 8's own `Next step` line, which that
section requires, is not read, in bold, as a list item or as a table row as well as bare; `next
step` anywhere else is. `left` is a form the person named, so nothing about it is narrowed without
their answer.

### The two forms about what a stack left

A landing reply can tell the person to delete a stack's volume if they do not want it, or ask
whether to. Two forms are read for it, each in a landing alone: a removal verb beside *if you don't
want it*, and *should I* or *want me to* before a removal verb. Read without a subject, both are
wrong far more often than right — a draft, a line of a document, an unused import — so both are
narrowed to a line naming a volume, an image, a container, a network, a stack, a database, a cache
or a dump. A right match about something else, such as a landed item's own temporary folders, is
given up by it. The suite plants both wordings.

What the two do not hold: a leftover named in none of those words, or in the line before; and
whether what a reply reports removed is gone, which the release reads back and the reply does not.

### What each arm handed back, and whether it was right

A record holds the time, the session, the turn, the transcript's path, the script, each arm that
spoke and its reason as a fixed name. ⛔ No reply is in it: a reason outside the fixed list is
written as `unnamed`. Two scripts answering one stop share one record naming both arms. The log is
kept under `mjolnir/records/stops` in the clone's common git directory, one file a month for six
months, and is never committed. An answer that only tells the person something continues no session,
so it is no hand-back and leaves no record.

What followed is filled at the session's next stop, or read from the transcript later: `tool`,
`text`, `nothing`, `unread` where the transcript is gone, `pending` while the session may still
answer. None of them says a hand-back was right. That is judged by whoever reads the reply: the
session doing the judging, or the person for a form they ruled. An arm is judged from 20 judged
hand-backs and one form of the grammar arm from 10, and is usually wrong where more than half were.
Both floors are this design's own choice, and rest on no published figure.

- `stop_log.py read` prints counts by arm, reason and outcome, then each arm's verdicts.
- `stop_log.py list --unjudged` names the hand-backs waiting to be judged, and their transcripts.
- `stop_log.py judge` writes one verdict.

The save-owed arm asks for no save before the landing ([schema §
11](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-stop-that-leaves-work-no-save-covers)).

What the log does not hold:

- **A record it could not write.** A lock held past its bound, or a store that cannot be written,
  loses the record; the answer is unchanged either way.
- **A stop outside a repository, or in a tree git cannot read.** There is no store to resolve.
- **That two scripts were handed the same reply.** The shared record rests on it, and the suite
  plants it rather than reading it off a live stop.
- **Two stops of one turn over the same words, told apart whatever the order.** A script that speaks
  only on the second, and before the others there, is recorded on the first.
- **A transcript the harness has deleted.** Its outcome is `unread`, and nobody can judge it.

### What it deliberately does not hold

- **Work parked in a form narrowed above.** `The second arm is left out` and `What's left to test`
  inside a sentence pass, and so does a parked noun that `no` denies in the same clause.
- **Every property of prose**, which [§
  8](../../plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role)
  states as a rule nothing mechanical reads — on this artifact or any other. A density over a
  reply's own lines is a form, but it still answers whether the prose is any good, which a machine
  may not judge. A file's prose is held the same way; see [§ No check reads a file's prose for its
  style](18-no-check-reads-a-files-prose-for-its.md#no-check-reads-a-files-prose-for-its-style).
- **A reworded parking.** The forms are a closed list: a parking the list does not carry passes. The
  person reading the reply catches a rewording only after the turn ends, which is the cost this hook
  exists to remove, so each one caught is added to the list.
- **A filing that did not happen, and an artifact deliberately not written.** Adding `unsaved` to
  the list reddens replies using *Deliberately unsaved* in the save role's own ruled sense, and
  adding *no issue was filed* reddens honest reports: *No item was filed: the existing one is
  reopened and edited*, *No work item filed: found and fixed in the same pass*. An artifact not
  written is not work not done, and declining a filing is what the measure-it rule asks for when the
  pass fixed the thing; no grammar here separates either pair. So a parking phrased as *## Left
  deliberately unsaved* is missed by rule, and the green side of both forms is planted.
- **Which role is running** — the reach this check has rather than a gap in it, and the ruling
  behind it is
  [schema § 7 → What a hook can establish about the role it is running under](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-hook-can-establish-about-the-role-it-is-running-under).
  What a `Stop` payload carries is stated there and not repeated here; what it does not carry is a
  role, so this holds every reply in a project that states a configuration rather than a role's.
  The narrowing that ruling leaves available is the unsafe direction for this rule: the per-turn
  question a hook *can* answer would hold the first turn of a role and none after it. Held widely,
  the over-reach costs a reply no role produced being asked not to park work; narrowed, it costs
  every parking after a role's first turn.
- **Whether the work actually got done, from the reply.** The grammar arm's hand-back asks for it
  and the turn continues; the grammar arm reads no tree afterwards. Where the item keeps a criteria
  ledger the goal arm reads it, and the gate on the change reads the rest.
- **Two false-red shapes are planted in both directions**: the source marker is matched
  case-sensitively, so the ordinary English `todo queue` in a reply reporting that queue *empty* is
  green; and a section of open items accepts statements of absence beyond the bare word. Each
  carries a plant that must stay green, and reverting the reading reddens it.
