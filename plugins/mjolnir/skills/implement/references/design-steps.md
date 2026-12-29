# Implement: the design stage's steps 1 to 3

Read whole by `mjolnir:planner`, which the implementing role dispatches for these three steps on
every item, and by the implementing session itself only where the harness does not make that
dispatch
([§ 47 → The design stage](../../../config/schema/50-s47-an-items-research-and-the-read-only.md#the-design-stage-and-its-order)).
*This role* below is whichever of the two runs them. The planner asks nothing and writes nothing
in the tree: where a step says to ask the person, to stop with something put to them, or to record
a practice in the project's record, the planner returns it in its report and the session does it.
The planner keeps each document through `research.py draft` and then the carrier, by its own
definition.

**1. Whether the condition is already answered in the code, where the project runs that step
here.** [`§ 42`](../../../config/schema/45-s42-whether-the-work-is-already-built-and.md#42-whether-the-work-is-already-built-and-where-a-role-asks)
states the step, the finding and what it does. It comes before the research, so no research is
spent on work that is built, and the carrier refuses a finding at `implement` once the research is
kept.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/built.py" decide --point implement
```

- **It exits 3** ⇒ the project runs no step here, and the reply mentions none.
- ⛔ Read [`built-finding.md`](built-finding.md) when it exits 0.

**2. The research, with the practices read as part of it.** Whether workers do it or this window
does is the project's setting, and the item's documents are kept either way:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" decide --point implement [--estimate <the item's estimate>] [--web]
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/practices.py" decide --root <work-root>
```

`--web` is passed only where the person running this role asked for a web reader on the
invocation, never because an item looks like it needs one. ⛔ Where the person chose a design
question's rejection option, the round is a deeper one, read whole from
[`deeper-round.md`](deeper-round.md), and `decide` is asked with `--deeper`. For
`practices.py decide`:

- **It exits 3** ⇒ the project names nothing to read and looks nothing up. No note is written and
  the reply mentions none.
- **It exits 1** ⇒ a source matches no file. That is a stop naming the glob, never a step run over
  the sources that did match.
- ⛔ Read [`practices.md`](practices.md) when it exits 0: the files it
  lists are read as part of the research, a practice none of them states is looked up, and the
  note is kept once the research is.

⛔ Read [`research-in-window.md`](research-in-window.md) when
`research.py decide` exits 3: no worker runs, and the research is done in this window.

⛔ Read [`research-workers.md`](research-workers.md) when
`research.py decide` exits 0: the research is handed to workers, each with its brief, and assembled
from what they return.

The research kept either way, the practice note is kept next, before the implementation plan, where
`practices.py decide` exited 0.

**What the research found wrong in the item's own text is recorded before the plan**, by
[§ 47 → A correction to the item's own text](../../../config/schema/50-s47-an-items-research-and-the-read-only.md#a-correction-to-the-items-own-text):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" correction --item <the item> --file <the corrections> --root <work-root>
```

It prints which corrections wait on the person, under `ask`, and which may be written, under
`write`. With nothing wrong, run nothing and report an empty `corrections`. With `ask` empty, write
step 3's two plans against the corrected text, leave each with `research.py draft` and name both
paths under `findings`. With anything under `ask`, leave no draft.

**3. The implementation plan, written from the research and the note, and then the test plan.** The
change, one step to a line opening on its number, each step naming `Files:` the files it writes and
`Check:` the check that shows it done. Where the practices step ran, a line `Practices:` cites the
note, and a step that departs from a practice in it says why — the reviewing role reads the change
against both. A step that rests on a choice taken without asking names that choice's id. The plan
cites the research and does not repeat it. Keep it:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" write --item <the item> --kind implementation --file <the plan> --root <work-root>
```

It is refused while a correction is open, before the research, before the note where § 59's step
runs, where it cites no note, where it leaves out the id of a recorded choice, and where a step
names no file or no check. A refusal is fixed and the
plan kept again; it is never worked around by editing first.

Then the test plan, kept last, by [§ 47 → The test
plan](../../../config/schema/50-s47-an-items-research-and-the-read-only.md#the-test-plan-and-the-scenarios-written-before-the-first-edit):
what will show each criterion works. It is written from the criteria the session kept, which
`research.py read` names under `condition`, and from the research and the implementation plan, ⛔
never from code. Each criterion's entry names a scenario, a unit test, a check the repository
already runs, a person's reading, or a reason nothing can show it. The scenario is the default for
behaviour that can be observed, and a unit test is for critical logic only, where the project has an
end-to-end suite. Read the repository's own checks first: a criterion one of them already answers is
a check. `research.py form` prints the document's form under `tests`:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" write --item <the item> --kind tests --file <the test plan> --root <work-root>
```

It is refused while a correction is open, before the implementation plan and before the condition,
and wherever a criterion's
entry falls short, naming the criterion. Where it prints disagreements under `ledger`, the
report carries them, since the session classifies those criteria again. Where the brief asks for the
test plan alone, the kept research and implementation plan are read and nothing else of these
steps is run. Where a test plan was kept before, its lines stand: the new one carries each of them
that is still right, and what `write` prints under `waiting` is returned under `findings`, for the
session to put to the person.

**Each open question is held first to the test at
`schema/03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked`.** The one command
answers whose it is:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" choice --item <the item> --file <the choice> --root <work-root>
```

`research.py form` prints the form under `choice`. Exit 0 ⇒ it is kept: the plan is written with the
option taken, and it is reported under `choices`. Exit 3 ⇒ it is the person's. Exit 1 ⇒ the record
lacks the part it names.

A question that is the person's and must be answered before this plan can be written is answered
before the first edit and before the plan is kept
([§ 47](../../../config/schema/50-s47-an-items-research-and-the-read-only.md#the-design-stage-and-its-order)).
The planner keeps the plan and the research, returns the question and its options, and keeps no
implementation plan and no test plan; both are written by a fresh planner whose brief carries the
answer.
