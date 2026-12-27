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
judgement a forbidding check cannot make. The grammar and entry arms share that one marker, by the
person's ruling on #810: where both find something on one stop, the one hand-back carries both, and
a turn either has handed back is not handed back by the other. A payload naming no turn cannot be
guarded, and that is **reported rather than treated as a spent hand-back**, naming which half could
not be established.

It asks for the work and never for text — the form
[§ Nothing is deferred](../../plugins/mjolnir/config/schema/03-the-loop.md#nothing-is-deferred) states. Asked to
replace a parked span or re-send the reply, the cheapest compliant answer is to delete the sentence
that named the parked work: over the record, three real parkings were caught, three sentences were
rewritten, and **no work item moved**.

The work it asks for goes under the item the session holds, read off where the session stands:
a branch whose leaf opens with an item's number or key, which the host does not record as landed.
On the integration branch or a branch naming no item, the claims the session took answer instead: an
item held in a tree elsewhere keeps the held route, naming the tree. Where the item landed — its
tree is gone, or its commit is one a merged request on the host carries — the hand-back reopens it
and takes it again, by
[§ What holds found work to its item](../../plugins/mjolnir/config/schema/03-the-loop.md#what-holds-found-work-to-its-item).
Only a session that has had no item is asked for a new one filed and started. Its reads share one
budget under the carrier's timeout, and none starts without time left. Three limits are measured
rather than closed: a landing the host could not be read for keeps the held route and says so,
while a project with no code host to ask keeps it silently; a tree that committed past the merged
head reads as held; and an item closed with no pull request reads as held, because no host record
joins its branch to the closing.

### What the record says, measured 2026-10-20

Over every session store of this project, 358 fires of this check and its predecessor:

| answer | fires | what followed |
|---|---|---|
| green | 265 | the turn ended |
| reported, `systemMessage` only | 64 | the turn ended, 64 of 64 |
| handed back | 29 | a further reply, 29 of 29 |

Of 30 recorded hand-backs, 3 were true, all one form — an offer standing in for the work. 17
fired on an emphasis density and 2 on a single arrow chain, both arms this project demoted; of the
11 parking hand-backs, 7 were false and 1 unreadable from its span. Four of the seven false reds
were cascades — a reply *about* this check reddening on this check's own vocabulary.

`systemMessage` never reaches the writer: a hook emitting a random token in that field alone fired,
wrote both a `hook_success` and a `hook_system_message` entry to the transcript, and the next turn
could not name the token. So a reported finding is a line to the person and nothing else. For
`additionalContext` the opposite holds, measured the same way: every summary carrying it recorded
`preventedContinuation: false` and every one was followed by a further reply, so **injecting
context costs a reply whether or not the answer blocks**.

### The forms #709 added

A reply can work around a fault on every command and then close on a `### Still open` heading over
work it could have done, or on a sentence saying what *would make* a check *work here again*.
Unread, each of those shapes is green, and only the person catches it, after the turn has ended. The
forms added for them, each read in the turn-final reply — an assistant text with no tool call after
it, which is what a `Stop` payload carries:

| form | reading |
|---|---|
| a `Still open` or `Not done` heading or label, a list item's included, qualifier allowed, not answered by an absence that defers nothing | two honest senses are carved and planted: a save naming an artifact the project keeps no place for, and a stopped start listing the steps it never reached. Some honest reports remain red — a judgement not to write something, a reading that could not be taken. The rest are work or a person's go listed instead of done or asked: the person's ruling of 2026-12-14, and the one form held past this arm's safe direction |
| a piece of work, its noun the subject, *still open* | a parking. The bare noun list is not used: it also reddens states — a fix version, a check run |
| *would make … work/pass/run … again* | a remedy named and not taken |
| *would fix it* | a parking. An option row or item naming a cost is carved, as the asking form, and so is a hypothesis reported as tested (*whether … would fix it*) |
| *you could* with a repository act | work handed over. *You can* is not read: a reply uses it to tell the person how to act |

`Remaining` and `Outstanding` are not read as headings: a report of fixes and a backlog table carry
the first honestly, and no occurrence of the second stands behind reading it.

### The two forms about what a stack left

A landing reply can tell the person to delete a stack's volume if they do not want it, or ask
whether to (#894). Two forms are read for it, each in a landing alone: a removal verb beside *if you
don't want it*, and *should I* or *want me to* before a removal verb. Read without a subject, both
are wrong far more often than right — a draft, a line of a document, an unused import — so both are
narrowed to a line naming a volume, an image, a container, a network, a stack, a database, a cache
or a dump. A right match about something else, such as a landed item's own temporary folders, is
given up by it. What holds the two wordings of #894 is the suite, which plants both.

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
Both floors are this design's own choice; no published figure was found.

- `stop_log.py read` prints counts by arm, reason and outcome, then each arm's verdicts.
- `stop_log.py list --unjudged` names the hand-backs waiting to be judged, and their transcripts.
- `stop_log.py judge` writes one verdict.

The log opens empty, so the figures here are read from this repository's stored transcripts, as of
2026-12-22. Each reply was judged by the implementing session on #864, from the flagged passage and
what the session did next:

| arm | stored | judged | right | wrong | reading |
|---|---|---|---|---|---|
| grammar | 114 | 89 | 18 | 71 | usually wrong, and narrowed. The other 25 were made on earlier wording of the ask |
| save owed | 21 | 17 | 17 | 0 | too few to judge at the floor of 20; it stays. The other 4 are scripted probes |
| entry | 1 | 0 | – | – | too few to judge; it stays |
| goal | 0 | 0 | – | – | too few to judge; it stays |
| window, on a stop | 1 | 0 | – | – | too few to judge; it stays |

All 18 right ones led to a tool call. Of the 71 wrong ones, 16 did and 55 were answered in text
alone.

The 17 save hand-backs were judged on the rule that asked an item in work for a save. Since #898 no
save is asked for before the landing
([schema § 11](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-stop-that-leaves-work-no-save-covers)),
so their verdicts say nothing about the arm as it stands.

The grammar arm by the first form each hand-back named:

| form | right | wrong | outcome |
|---|---|---|---|
| § 8's own `Next step` line | 0 | 11 | carved in the dress a reply writes it in |
| `left out` | 0 | 17 | narrowed |
| `what is left` | 3 | 9 | narrowed |
| `left open` | 1 | 8 | narrowed on the person's answer, under the floor |
| `follow-up` | 0 | 7 | narrowed on the person's answer, under the floor |
| `a later session` | 0 | 5 | narrowed on the person's answer, under the floor |
| `next step` anywhere else | 7 | 5 | stays |
| `have not` run, started, done or touched | 4 | 2 | too few to judge; stays |
| `left undone` or `unfixed` | 1 | 2 | too few to judge; stays |
| `left for` or `left to` somebody | 1 | 2 | too few to judge; stays |
| `Not done`, `Still open` as a section | 1 | 0 | too few to judge; stays on its ruling |
| `out of scope`, `Open items`, the conditional remedy | 0 | 1 each | too few to judge; each stays |

`left` is a form the person named on 2026-10-20, so nothing about it was narrowed without their
answer. Two were given on 2026-12-22, each an option chosen as it was worded:

- "Narrow both (Recommended)": "`left out` is sent back only when the writer is its subject, as in
  `I left out the two arms`, and `no` counts as a denial the way `nothing` and `none` do. Cost: work
  parked as `the second arm is left out` would pass unnoticed."
- "Narrow all four (Recommended)", for `what is left`, `left open`, `follow-up` and `a later
  session`: "Each still sends a reply back where it hands work over: `What's left:` as a heading or
  label, `I left the second arm open`, `I'll fix it in a follow-up`, `that waits for a later
  session`. Estimate, at best: 17 right and 15 wrong remain. Cost: one known right hand-back is
  lost, and three of the four were judged on fewer than 10 cases."

Run over the same 89 replies, the narrowed check hands back 17 of the 18 right ones and 19 of the 71
wrong ones. The right one given up is `What's left to test`, written inside a sentence.

One hand-back a scripted test had recorded as a false alarm is reproduced in the suite: the grammar
arm, form `next_step`, on `- **Next step:** your review; the work ends here`. § 8 requires that
line, and only its bare spelling was excused.

What the log does not hold:

- **A record it could not write.** A lock held past its bound, or a store that cannot be written,
  loses the record; the answer is unchanged either way.
- **A stop outside a repository, or in a tree git cannot read.** There is no store to resolve.
- **That two scripts were handed the same reply.** The shared record rests on it; it is planted, and
  has not been observed on a live stop.
- **Two stops of one turn over the same words, told apart whatever the order.** A script that speaks
  only on the second, and before the others there, is recorded on the first.
- **A transcript the harness has deleted.** Its outcome is `unread`, and nobody can judge it.

### What it deliberately does not hold

- **Work parked in a form narrowed above.** `The second arm is left out` and `What's left to test`
  inside a sentence pass, and so does a parked noun that `no` denies in the same clause.
- **Every property of prose**, which
  [§ 8](../../plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role) states as a rule
  nothing mechanical reads — on this artifact or any other. A density over a reply's own lines is a
  form, but it still answers whether the prose is any good, which a machine may not judge. Both
  artifacts once held this way are retired; see
  [§ The file-prose floor, retired](18-the-file-prose-floor-retired.md#the-file-prose-floor-retired).
- **A reworded parking.** The forms are a closed list: a parking the list does not carry passes.
  The person reading the reply catches a rewording only after the turn ends, which is the cost this
  hook exists to remove, so each one caught is measured and added, as #709's were above.
- **A filing that did not happen, and an artifact deliberately not written.** Adding `unsaved` to
  the list reddens **9** replies using *Deliberately unsaved* in the save role's own ruled sense,
  and adding *no issue was filed* reddens **6** honest reports: *No item was filed — #70 was
  reopened and edited*, *No work item filed: found and fixed in the same pass*. An artifact not
  written is not work not done, and declining a filing is what the measure-it rule asks for when
  the pass fixed the thing; no grammar here separates either pair. So a parking phrased as
  *## Left deliberately unsaved* is missed by rule, and the green side of both forms is planted.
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
  case-sensitively, so the ordinary English `todo queue` in a reply reporting that queue *empty*
  is green; and a section of open items accepts statements of absence beyond the bare word. Each
  carries a plant that must stay green, verified by reverting it.
