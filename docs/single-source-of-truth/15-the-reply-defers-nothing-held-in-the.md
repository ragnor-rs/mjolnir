## The reply defers nothing: held in the session, not on the gate, part 2

### The goal arm: read from the ledger, never from the reply

The goal arm holds
[schema § The loop](../../plugins/mjolnir/config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s
third reading that makes a return. Where the session stands in a tree whose branch is a claim on an
item a criteria ledger is kept for — the ledger's own identifier matched against the branch, so a
tracker key that is not a number is found as a number is — it reads that ledger
([§ 44](../../plugins/mjolnir/config/schema/47-s44-the-criteria-ledger-and-the-evidence.md#44-the-criteria-ledger-and-the-evidence-each-criterion-is-read-from))
at the tree's state now, and runs the `goal.metric` command where
[§ 46](../../plugins/mjolnir/config/schema/49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps)
states `goal.source: metric`. Passing evidence from an earlier commit that changed none of its
inputs still reads `passing`, by § 44. A criterion `stated`, `failing` or `stale`, or a metric
exiting non-zero, hands the stop back with each open criterion and the tail of its latest evidence
as the next iteration's brief, and spends one iteration in the ledger. Once the count has reached
`goal.budget` the stop is not handed back: the person reads a stop naming the head, what is still
open and the returns spent. The reply is not read at all, so a reply printing a completion phrase
over an open ledger is handed back like any other.

It is not held to the one-hand-back guard, because its bound is the budget, kept in the ledger
rather than in a turn marker: a session that stops again over the same open goal is the loop
working, and each stop spends one return. Where the grammar arm also has findings, they ride on the
goal's hand-back and spend that turn's grammar hand-back.

A goal that cannot be read hands nothing back and is reported to the person. That covers a reader
that cannot be loaded, a configuration or ledger that does not read, a metric the shell cannot run
or that outruns the hook, and a metric goal for an item no ledger is kept for, since a count that
could not be read is never zero. An item with no ledger under a condition goal is answered with
nothing. Until a role opens ledgers, that is every item.

What it does not hold:

- **Whether the ledger's criteria are the item's.** The ledger is held to its format by § 44's
  carrier and nothing more; a ledger opened with weaker criteria than the item states reads as
  met.
- **A metric's figure.** The command's exit status is the verdict, and the figure is relayed as
  printed. A metric slower than the hook's timeout reads as unread rather than short.
- **`goal.on_spent: ask`.** The key is still marked `# unread`, so a spent budget is the stop.
- **Whether a stop is a question.** A reply that ends on a question for the person is handed back
  and spends a return like any other stop over an open goal. § The loop has the question asked
  through the harness's question tool instead, which takes no stop. The person ruled it on
  2026-12-01 over exempting a reply that ends in a question mark, which any reply could do to
  slip the goal, and over handing it back uncounted, which goes on without the answer.
- **A session outside the item's tree.** The item is the branch at the event's directory, so a
  session that left the tree is not held to the item's goal.

### The entry arm: read from the turn's tool calls, never from the reply

The entry arm holds
[schema § The loop](../../plugins/mjolnir/config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s
rule that the starting role enters the work itself as its last act. On #804 a start took the claim,
entered the tree, replied that the work "is starting now through the implementing role", and ended
the turn; nothing was entered and neither of the other arms could see it, the grammar arm because
that sentence is the one the start role's step 6 asks for, and the goal arm because no ledger exists
until the implementing role opens one.

It reads the transcript the `Stop` payload names, through `entering.py`'s one walker of a
transcript's tool parts. The turn is the records after the last prompt a person sent: a tool result,
a skill's expanded body, a peer agent's message, a harness notification, a queued prompt and a local
command's echo open none, and a typed slash command does. It applies only to a turn holding a
`claim.py take` whose result carries the carrier's `claimed` line and, after it, an `EnterWorktree`
whose result is no error. A take whose command carries `--no-item` is not counted, since no
implementing role follows a claim with no issue. After that entry, the turn has gone on where it
holds:

- a `Skill` call, its result no error, naming the shipped skill that declares `implement`, bare or
  under a plugin's prefix;
- a `Skill` call naming the carrier a `config.py --route-for` answer in the turn printed — its
  result an error being the stated stop for a refused routed carrier;
- an `orchestrate.py decide` printing `runs: true`, then `orchestrate.py script`, `plan` or `leg`:
  the workflow mode enters by `script`, the subagents mode by `plan` and `leg`;
- a stated stop: `decide` printing no answer (its exits 1 and 2), a `--route-for` that printed no
  route (two carriers, a missing carrier file), or a route of `kind: person` followed by
  `claim.py brief`, whatever the brief exited, since one that printed what it lacks is a stop too;
- where `carriers.implement` is absent, or names a `command` or `hook` carrier, an `Edit`, `Write`
  or `NotebookEdit` whose result is no error, by the person's ruling on #810.

Otherwise the turn is handed back once, with `decision: block`, under the marker it shares with the
grammar arm, asking for the leg entered in this turn. That marker is keyed on the prompt that
opened the turn rather than the payload's `prompt_id`: a turn a notification or a peer agent's
message opens has an id of its own and reads the same calls, and keyed on the payload the same
start would be handed back once per notification. A turn whose one hand-back is spent tells the
person so in a `systemMessage`. It says nothing where the payload sets `stop_hook_active` or names
an `agent_id`, and a reading the goal arm left no time for is reported rather than started. Every
command a shell call runs is read, so `decide && script` in one call is the pipeline entered, and
each is read by what it printed, never by its exit status: measured on a live start,
`cmd; echo "exit $?"` and a `for` loop over takes each wrote a refused `claim.py take` and a
non-zero `decide` as results with no error at all. A transcript that is not named, cannot be read
or holds no record that parses is said to the person once per session and hands nothing back, so a
reader failure is read as neither entered nor not entered.

What it does not hold:

- **Work done only through the shell, on the route with no implementing skill.** An edit made by a
  generator script or `git mv` is not an edit call, so that turn is handed back once; one sentence
  naming the call that did the work is the whole answer.
- **A routed `command` carrier.** A command carrier is named on no tool event
  ([schema § 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-hook-can-establish-about-the-role-it-is-running-under)),
  so it counts as entered only through a `Skill` call naming it; whether the harness's skill tool
  invokes one by name is not measured.
- **A prompt it does not recognise.** An unrecognised person prompt moves the turn boundary earlier,
  reading an earlier turn's calls as this one's; the shapes are measured on this repository's
  session transcripts and planted.
- **A routed item absorbed.** A turn whose route named a carrier and which entered the implementing
  role instead reads as entered; that is a § 7 violation, and this arm does not hold it.
- **The order of two hand-backs on one stop with #808's save-owed check**, left by #808 to whichever
  of the two lands second.
