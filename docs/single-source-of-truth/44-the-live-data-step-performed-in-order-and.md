## The live data step performed in order, and the reading the carrier gave up on

`plugins/mjolnir/scripts/live_data.py --self-test` holds
[schema § 35](../../plugins/mjolnir/config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#35-the-live-data-step-a-deploy-performs-and-the-rails-it-is-performed-under)
and runs in the `Live data carrier` workflow, with no credential and no network.

**The ordering is the module's, not the role's.** A role free to reach the write before the dump has
been read back is a role with no rail, so the sequence is performed where it can be asserted, and
the deploying skill beside it asks for a plan, a preparation and an apply. The split into two
subcommands is the rail: a preparation that ran its three steps and then stopped is the outcome
rather than a failure, because the go is given on the rehearsal's output and a module that carried
straight on would have answered for the person, which
is [schema § The loop](../../plugins/mjolnir/config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s
test for an ask.

**What this repository is not a subject of.** `deploy` here is `[]`, so no target states a step and
pointed at this project the carrier exits 3. Every behavioural arm is asserted against trees and
commands the suite builds — each command a script that exits with the status the arm needs, rather
than a shell builtin, so an arm about a non-zero status can produce one.

What it holds: the plan naming every step in order and running none; each stop planted alone and
asserted to stop at its own step, with the record an apply would read left absent in every case; a
completed preparation leaving that record and writing nothing itself; a go missing the target's
name or a verdict word refused in every shape, the placeholder phrases with no value among them,
and one naming both values writing; a go naming target, step, grouping value, verdict and *no
backup* writing, the same go without the target's name refused naming it; a write
with no preparation on record refused; a target stating no rehearsal completing with the row still
in the plan and the report saying there was none rather than that it passed; the hand-over making
no write and handing the command over whole; a hand-over under an unbound go still refused, which
is what makes `apply_by` a statement about who runs the command and not about whether it was
approved; and a write that ran and failed naming what the store is left holding along with the dump
a recovery reads.

**The rehearsal's output is not read for a verdict.** A guarded rehearsal may have to
report **no divergence** to pass, so the passing output carries the same word the failing one
does, and a module stopping on the word *divergence* stops a clean rehearsal. The exit status is the
verdict, by the surface's own rule, and the output is carried verbatim for a person to read before
the go. What that leaves open is named, by
[schema § 11 → A report names what it could not establish](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish):
a project whose dry variant finds a divergence and exits zero anyway has to make that comparison
inside its own command.

The every-stop-leaves-no-record arms resolve the record's path through a configuration with an
artifacts directory: without one it falls back to the system temporary directory, a path `prepare`
never writes. The record-prepared-for-another-target arm uses the pair of names the slug cannot
tell apart — `a target` and `a-target` — since two plainly different targets already miss each other
by file name; that pair is why the carrier writes the name itself into the record.

No store exists in this tree and no arm of this suite reaches one: a step performed against a
project that states one is the first exercise of that half.

**What the reader's companion refusal does not reach.** The load-time refusal of a command that
carries its own answer is lexical, so it sees a here-string and a pipe whose left-hand side is a
printing command, and it does not see one wrapped in another interpreter — a shell invoked with its
program as an argument, whose first word is that interpreter rather than the printing command inside
it. Reading inside a quoted argument is where the false refusals are, and
[schema § 35 → Who performs the apply](../../plugins/mjolnir/config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#who-performs-the-apply-and-the-go-that-is-never-the-commands-own-prompt)
already bounds that direction. The ask is not weakened by it: the go is unconditional, so a project
that evaded this refusal still reaches a person, and loses only the reader saying so at the load.
