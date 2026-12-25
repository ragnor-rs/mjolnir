# Deploy: the live data step, step 5a

Contents: where the step falls and in what order; the preparation, which stops on its own; the
second go, what it shows and how its option is labelled; the go not asked where nothing is
pending; and what a refused, unanswered, handed-over or failed write reports.

⛔ **The facet is [`§ 35`](../../../config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#35-the-live-data-step-a-deploy-performs-and-the-rails-it-is-performed-under)
and this file states none of it again.** The ordering is not performed here either: a role free to
reach the write before the dump has been read back is a role with no rail at all, so the sequence
is the carrier's and this step asks it.

**The plan was taken in step 3 and is not taken again here**, so a rehearsal that is not there
stops the deploy before the go, not after a dump has been taken.

- **Lettered because its position is the configuration's.** `order` states which side of step 6 a
  step falls on, and `sides` may place one phase of it on the other — the plan from step 3 carries
  the side of every phase. Whatever falls `before_invoke` runs here, and whatever falls
  `after_invoke` runs once step 6 has come back. Neither is this role's to choose: whether the new
  code requires the schema is that project's knowledge of its own code. Where the step places a
  choice there, the side is the value the run was handed or the choice's default, and the plan
  names which.
- **A target listing several steps is performed one step at a time**, in the order the plan lists
  them, on each side in turn — every command below then carries `--step "<the step's name>"`, and
  the carrier refuses one that names no step. A step whose phases fall on both sides is prepared
  once per side, with `--side` naming the side being performed; the carrier refuses to run such a
  step without one, and answers a side no phase of it falls on with nothing run and no stop.
- **The order taken is named in the go below**, so the person rules on it. The configured value is
  what this role proposes; where it is a choice, the value is the person's selection, and one
  changed after the preparation is a different deploy, prepared again.

**Every call to the carrier takes the `--choose` flags step 3's plan was handed**: a side that is a
choice is resolved by them, and a reading under one selection licenses no write handed another
([`§ 35`](../../../config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#a-side-chosen-for-one-run-and-the-go-that-names-it)).

**The preparation, which stops on its own:**

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/live_data.py" prepare --target "<the entry's name>" \
  [--step "<the step's name>"] [--side <the side being performed>] \
  [--choose "<a choice's name>=<a value>"] [--grouping-value "<the grouping's own value>"]
```

- ⛔ **A non-zero exit is a stop for the deploy and not for the step**, and the carrier names which
  of the sequence it stopped at. Nothing after it runs and step 6 is not reached.
- **The rehearsal's output is read.** A target stating no rehearsal is reported as *no
  rehearsal*, never as a clean one, and the go below is asked with that said.
- The carrier reads no word out of that output — § 35 makes the exit status the verdict — so what
  the output says is a **person's** reading and this role carries it to them verbatim.

**Then the go, which is a second ask and is not § 33's:**

It is asked here because the evidence did not exist when step 5's question was put: a verified dump
and a rehearsal's output. The test is
[`§ The loop`](../../../config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s —
the write cannot be taken back — and ⛔ **no key turns it off**, `apply_by` deciding only who runs
the command once it is recorded. The one go not asked is for a write that will not happen, below.

**Show, in the question:** the target, that the entry states it live, the dump's path or name and
that it was read back, or that the step takes no backup with the reason the plan quotes —
the preview of the pending writes **whole** — or the path the carrier names where the step states
`preview.at` — or that no preview is stated, the rehearsal's output **whole** or that there was
none, the order being taken and that it is the configured one — or, where the side is a choice, the
side taken, whether the run chose it, and the warning declared for it — and who the entry says
performs the write. ⛔ **A go on a chosen side names that side**, and the carrier refuses one that
does not. ⛔ **The preview is shown as a preview and never as the rehearsal**: it runs nothing
against the store, so a step stating one and no `rehearse` is still asked with *no rehearsal* said.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/live_data.py" apply --target "<the entry's name>" \
  [--step "<the step's name>"] --given "<the option they picked, verbatim, or what they typed>" \
  [--choose "<a choice's name>=<a value>"] [--grouping-value "<the grouping's own value>"]
```

**Where the preparation reports nothing pending, the go is not asked.** The step's preview stated
it by its own exit status or by a command
([`§ 35`](../../../config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#a-preview-that-establishes-nothing-is-pending-and-the-go-that-is-then-not-asked)),
so `apply` runs with no `--given` and records the step as `written: no-op`, writing nothing. The
reply names the step and says no go was asked because nothing was pending. ⛔ That is the
carrier's reading, never this role's: a preview whose text *looks* empty of writes is still asked
for its go, and `apply` with no `--given` on a step with writes pending is refused.

⛔ **One go per write, asked once that step's own dump, preview and rehearsal are on record** — never
one go for every step of a target, and never before the rehearsal a later side still owes. The
carrier refuses the write while any of them is missing, whichever order was asked for, and on a
listed step it refuses a go that does not name that step.

⚠️ **The flag is `--given`**, this toolkit's own word for an answer a gate reads back — not the
shorter spelling, which the names check reads as the build tool of the same name and refuses the
whole command.

**Put as an option set, as step 5's question is**, alone and with the header "Data: go?" by
[`§ The loop`](../../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest).
The approving option's label states every value
the plan lists as what the go must name, as values rather than as the plan's descriptions of them,
in any order that reads as a sentence — for example
`Go staging before-image 5.7, rehearsal clean, no backup` for target `staging`, step
`before-image`, grouping value `5.7`, a rehearsal that ran and a step taking no backup — with
*no rehearsal* in the verdict's place where the step states none. The other option declines. The
label states what the evidence above showed and nothing it did not: a rehearsal that ran is
labelled with a verdict word, never on a step that states none.

- ⛔ **The option the person picks is their answer, handed to `--given` verbatim** — the label
  exactly as it was shown, or the free text they typed instead, never edited between the pick and
  the call. Nothing is composed after the answer to satisfy the carrier. It refuses a go missing any
  value it binds to — the target's name, a verdict word (*clean*, *passed*, *ok*, *no divergence*)
  or *no rehearsal*, the step on a listed target, *no backup* on a step taking none, the side taken
  where it is a choice, the grouping value where the step places one — and that refusal is
  reported, not worked around: the question is put again with the label the plan states.
- **Silence is not a yes.** Nothing is invoked, the deploy stays unmade, and the reply says the
  question went unanswered.
- **Where `apply_by` is `person` the carrier makes no write and hands the command over**, and the
  reply reports **no apply made** in those words — § 33's `by_hand` one level down.
- **Where the write ran and failed, what the store is left holding is named rather than
  omitted**, along with the dump a recovery reads. A command that exited zero is still a fact
  about the invocation and not about the store.
- **Where the target lists several steps, any stop names every step by name as written, a no-op,
  handed over or not made** — the carrier's `writes`, read from this deploy — above all a stop after
  step 6, where the new code is already serving.

**Step 10's reply reports the live data step** — that the dump was verified and by what, or that
the step takes none and why, whether a preview ran and where its output is, whether a rehearsal ran
at all, what its output was read as, which order was taken and whether the configured one was
overruled, and whether the write ran or was handed over — per step, by name, where the target lists
several, with the writes made and not made — and **what a live store is left holding** where the
write ran and failed.
