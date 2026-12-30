# Finish: the evidence that withdrew the ask, step 8

Exit 1 withdraws the ask, and the reply names every reason `withdrawn` carries. A stale reading,
a QA pass that is stale or was never recorded, and a dormant finding such a pass keeps are the
reviewing role's to take or to fix, so this role enters that role on the change. Only the criteria
named are taken again: one whose inputs no commit changed still holds. A section that only differs
from the render is rendered again with `qa.py render --into` and written back to the change, and
this step is run again.

A reason naming a unit suite or an end-to-end scenario is a test result the change owes that is
failed, missing or taken at another commit, by [`§ 7`](../../../config/schema/10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened). The command it names is run on the head
as it stands, the section is rendered again and written back to the change, and this step is run
again. A reason that names something to configure instead, a suite with no way to run here or one
whose command prints no count, is a stop put to the person with what it names: running it again
gives the same answer. A failed one is the reviewing role's to fix, entered on the change. ⛔ The
change is never closed for it.

A reason naming a done check a person answers, or the try-it run, sends this role back to step 7
and its reading for a check a person answers: the run is made and posted where it is missing, a
check the offer does not carry is put on its own and its answer recorded, and then this step is run
again. An unanswered `human_verification` is no reason here, since the offer carries it. One the
person declined at this head is: the change goes back for the fix, never to the question again. A
reason naming a head that moved on the host is the head read again, and this step run at it.

A reason naming the measuring comment sends this role back to step 7 and
[`performance.md`](performance.md): a comment missing, or written for another head, is measured and
posted at this one, and a target that holds the merge is what that reference says to fix. Then this
step is run again.

A reason naming the documents that describe the product is answered by what it names, by
[`§ 62`](../../../config/schema/69-s62-the-documents-that-describe-what-a-project-does.md#what-is-refused-while-an-answer-is-missing).
A result that is missing or out of date is the implementing role's step
[`product-documents.md`](../../implement/references/product-documents.md), taken again here. A
review of it that is missing or out of date, and a finding still open, are the reviewing role's,
entered on the change. Where the project maps no reviewing role, this role takes that reading
itself, by [`diff.md`](../../review/references/diff.md)'s first class, and fixes what it finds. Then
this step is run again.

A reason naming a gate that reads the body is answered by its own kind. A run not yet concluded,
or no run at the head, is waited out with the `settle` command the reason prints, asked to wait in
the background for the `edited` event, and then this step is run again. A run that concluded red
is the reviewing role's, entered on the change. A green run that started before the body's last
edit read an earlier body: re-running it is a host write, so it is put to the person as its own
question, never in the merge ask. On a yes, the `rerun` command the reason prints is run with the
go as given, then `settle` with the wait, then this step again. On a no, the change stays open and
the reply says which run would answer for the body.

A reason naming a choice a role took by
[the test § The loop states](../../../config/schema/03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked)
is answered by what it says of it. One the review has not read at this head, and one whose work was
not done the way the person chose, are the reviewing role's, entered on the change. One the
question's text leaves out, or shows as taken where it is the person's, is this role's: the line
`research.py choices --item <the item>` prints is copied into the text. One on which the person chose
another option at this head goes back to the implementing role with that option, and never to the
question again. One no question is put for is put on its own, and its answer kept by
`research.py answer-choice`. Then this step is run again.

A reason naming a check that is red on the base holds every change but its fix, by
[`§ 2`](../../../config/schema/05-s2-code-host.md#a-check-red-on-the-base-and-the-merges-it-holds).
Where this change is that fix, the base is merged in, the check has to pass at the new head, and
this step is run again. Where the change's own files do not start the check, it adds them to the
check's lists in the configuration, so that the check runs there. Where this change is not the fix,
it stays open, and the reply names the check, the commit and the run. ⛔ It is never merged on a
person's go in place of the green run.

Exit 2 is a body, ledger or bundle that could not be read, or a change the host did not answer for,
which is a stop and never a pass.
