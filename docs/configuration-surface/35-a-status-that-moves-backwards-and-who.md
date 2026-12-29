## A status that moves backwards, and who moves it

A status ladder usually runs one way, and every writer on it advances
([`schema.md § 4.2`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer)).
A move in the other direction has several causes:

| What happens | How it is answered |
|---|---|
| acceptance is a person's judgement against the item's own criteria, **and the same person may send the item back** out of the deployed column instead of on | the person moves it; the deploy role is barred from touching the next column at all |
| new criteria are appended under a finished item whose work was never implemented | **surface it and ask whether to reopen** — the answer is a question rather than a move |
| a board's automation writes the code-landed status off every closing merge, so a second change under an item already past that status steps it back | nothing answers it unless the surface does, and a rule never to hand-edit a status answers the opposite question |

The answer is a function of *what happened*, not of where the item sits, so the edge is keyed on the
trigger and carries its own writer —
[`schema.md § 32`](../../plugins/mjolnir/config/schema/35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards).

The first case also settles the writer, which § 4.2 does not say: the status's forward writer is the
deploy, and the person sending it back is the one who ordered the work. So a reverse edge's writer
is not the target status's — two writers on one transition pair.

The third case makes it a facet. A release gate can read every item *below* the deployed status and
fail the release where one owns a commit on the integration branch. An item that stepped back is
caught; an item that should have stepped back and did not is invisible to it, ships in the batch and
is named in no report. The gate is sound and the ladder is wrong, so the edge belongs on the
surface.

A deploy that fails after the advance was written is not a trigger: a deploy role does not step the
item back on a failed run, and a failed release is not repaired by moving anything backwards.

The criterion is what a project's work *does*, ruled or not
([`schema.md § 32`](../../plugins/mjolnir/config/schema/35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards)).
Two near-miss criteria each drop a case:

| Criterion | What it wrongly excludes |
|---|---|
| *What a role in this procedure observes* | the acceptance rejection, which a person makes — so it drops a case with a rule behind it |
| *What a project has **ruled*** | the merge case, which is easily ruled nowhere — so it drops the case with **no** rule, which is the one that needs a key |

A facet that lets a project rule what is already happening to it cannot take *already ruled* as its
admission test. What would add a missing trigger is a project whose work does it.

Two words are in the set on a different ground: the procedure itself creates their cases.
`claim_released` is one, since the procedure advances an item to `in_flight` when its claim is
taken, so a claim released with its work unlanded leaves an item in a role nothing is working it
under. That is the test
[the section on what a deploy role has to do](36-what-a-deploy-role-has-to-do-and-what-its.md#the-trigger-that-is-left-out-and-why)
states for the word it leaves out — an advance that runs first — met by the procedure's own advance,
not by a project's. `qa_rejected` is the other, since the procedure is what asks a person for a
verdict on landed work.
