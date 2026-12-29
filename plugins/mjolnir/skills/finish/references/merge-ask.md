# Finish: the merge asked of the person, step 8

- ⛔ **It is put through the harness's question tool, with its options**, by
  [`§ The loop`](../../../config/schema/03-the-loop.md#the-ask-is-put-through-the-question-tool-with-its-options),
  and never as a question the reply ends on.
- **After them and not before.** Several of them can turn the merge into a mistake — a dependent
  change the deletion would close, a base that is not the change's own, an item nobody meant to
  close. None of them is irreversible, so a failure among them withdraws the question instead of
  answering it.
- **This is the only question the route puts to a person about its own verification**, so nothing
  of that kind is asked beside it. The reviewing leg answers its own — the depth it read at, and the
  plan it ran — and records both; § The loop states why. An ask a different section owns is not
  that — a spend the person pays for, a dispatch needing their go — and each is made where its own
  section puts it.
- ⛔ **Where precondition 6 printed `offer: true`, the merge is asked as the merge offer**, which
  carries `human_verification`, by
  [`§ 7`](../../../config/schema/10-s7-carrier.md#a-done-check-a-person-answers-holds-the-merge-before-the-ask-does).
  Write the groups the next points name into a facts file, without the merge asked, and compose it:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/merge_offer.py" compose --change <owner>/<repo>#<number> \
    --head <the change's head commit> --item <each item the change carries> --body <the body file> \
    --facts <the facts file> --root <work-root> [--run <the run record step 7 checked>]
  ```

  `--item` repeats, and `--no-item` stands in its place for a change with no item behind it.

  - **Exit 0** ⇒ hand `question` to the question tool exactly as printed, alone in its call. A
    reworded offer is refused by the question hook. ⛔ Where it printed `before`, the run was too
    long for the question, which only points at it: write `before` whole in the message
    ahead of that call, and post it nowhere, since it may carry a withheld value.
  - **Exit 1** ⇒ no offer is put: what it printed names the reason and what answers it. Facts too
    long for the question are shortened by the count it gives, and composed again.
  - **Exit 2** ⇒ something could not be read, which is a stop and never a pass.

  The answer is recorded by its own command, which reads what the person picked and is told
  neither a verdict nor words:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/merge_offer.py" record --change <owner>/<repo>#<number> \
    --head <the same head commit> --by '<who answered>'
  ```

  - **Exit 0** ⇒ it is written. The merge call follows in a later call where the pick approved it.
  - **Exit 1** ⇒ the host did not take the record, and nothing is merged on it.
  - **Exit 2** ⇒ this session's transcript could not be read, so what was picked is unknown. Nothing
    is recorded and the offer is not put again: a stop, and the reply says so.
  - **Exit 3** ⇒ no option was picked, a bare *yes* included. Act on what the person wrote, then
    compose and put the offer again. Words saying the change does not work are recorded as
    `declined` on `human_verification` by step 7's command, and the change goes back for the fix.

  ⛔ This role never records `waived` itself and never picks for the person. A pick of
  `Merge without checking` is reported as the check not made and waived by them.
- **The ask is laid out in lines, grouped**, by
  [`§ 8`](../../../config/schema/11-s8-language-register-audience--per-artifact.md#what-a-reply-says-below-the-opening-and-where-the-rest-goes):
  the change first, then the runs, the reviewing leg's record (its depth, quoted rather than
  summarised), the evidence with each held criterion, the design decisions and what the merge does
  after it, each group labelled once with its facts listed under it and a blank line between
  groups, then the merge asked, alone. A change with no item behind it says so in the words that
  subsection states, here and in the facts file, and names no other item in its place.
- ⛔ **The ask fits the question tool**, which refuses a question over about 2,000 characters and
  shows the person nothing. A plain ask too long for it puts the merge, the address, the item, the
  runs and each design decision in one line, and the rest in the message before it.
- **The ask carries the change's address in its own text**, by
  [`§ The loop → The ask names the change by its address on the host`](../../../config/schema/03-the-loop.md#the-ask-names-the-change-by-its-address-on-the-host),
  which states where the address is read from and what an unread one does.
- **The ask points at the change's `Evidence` section**, by its link on the change, and quotes the
  `summary` line precondition 6 printed: the commit, whether every test result the change
  owes passed there, and, where a ledger is kept, whether the QA pass is confirmed, whether the
  bundle holds, and each criterion whose evidence is held from an earlier commit, with that commit.
  Every criterion that is not passing is named in the ask with its
  reading. The proof is the section, so the ask does not restate its rows. ⛔ It names what the
  `summary` line says of the end-to-end scenarios that did not run: how many the change's radius left
  out, a missing smoke set, and each one the person declined. It does name each line
  `qa.py ask` printed under `disclosed`: a finding the QA pass kept rather than
  refused on, one fixed since the critic read, and the paths changed since.
- ⛔ **Where the change's radius left checks out, the ask says so with the runs**: how many, the
  radius, and that they were not run, by
  [`§ 2`](../../../config/schema/05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them).
  They are never in the count of the passed ones. Their names are in the `Evidence` section.
- **The ask names every criterion held on the item**, by
  [`§ 41`](../../../config/schema/44-s41-what-a-deployed-item-is-judged-against.md#a-criterion-only-a-deploy-target-can-answer-and-what-holds-it-past-the-merge),
  as `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/held.py" read --item <the item>` prints it under
  `ask`: the criterion, the target it is read on, and the role that reads it. Where that role is
  `no role this project maps`, the ask says nothing reads it after the merge and names nothing as
  covered. Exit 1 is the hold unread, and the ask says so rather than naming none.
- **Where the item asks for a figure over later sessions or later merges**, in its text or as a row
  the same command prints under `retired`, the ask names it and says that it will not be read and
  that the merge closes the item. ⛔ A change opened while such a row withheld its closing reference
  gets the reference that `held.py closing` prints written into its body before the ask, since the
  comparison before the merge names the item as missing without it.
- **The ask is not put while the body's plan reads as not run**: `held.py plan --body <the body
  file>` exiting 4 withdraws it, naming each line it printed, since a body edited after the
  reviewing role's `plan_run_by` record is not read again by that record.
- ⛔ **Where [`performance.md`](performance.md) was read, the ask carries the lines of its comment**,
  each in plain words: every target missed or unread with its figure and its limit, the figure
  before the change where one was taken, each target not measured, and each line saying what the
  change loosens. A target that was not measured is never said to be met.
- ⛔ **The ask names each design decision the summary states**, by
  [`§ The loop`](../../../config/schema/03-the-loop.md#a-design-question-is-asked-before-the-first-edit-and-never-after-it).
- ⛔ **It names each choice a role took without asking**, by
  [the test § The loop states](../../../config/schema/03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked).
  Copy each `line` that `research.py choices --item <the item>` prints into the group on design decisions, the
  words of the choice unchanged, since a text that leaves one out is withdrawn. One printed
  `decide: true` is put as a decision with its options, and not as taken; it keeps its words
  *Yours to decide*. ⛔ The merge offer has no option for one: it is put as a question of its own,
  and its answer recorded as below, before the offer is composed. An answer that picks another
  option than the one taken is no approval, whatever else it says. Record it, merge nothing, and
  return the item to the implementing role with that option:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" answer-choice --item <the item> --id <its id> \
    --option "<the option picked>" --given "<the person's words>" --by "<who answered>" --root <work-root>
  ```

  The same command records an answer that keeps the option taken where the ask put the choice as a
  decision.
- **The item's own move after the merge is asked in the same message where it is the person's.**
  ⛔ Not beside the merge offer, which is put alone and says nothing of the move: there it is asked
  on its own once the merge is read back, and the answer is written as a comment on the item whose
  address is the `--approval`, never the offer's record.
  `port.py --after-merge <item> --path <each path the item's changes touched>` reads its terminal
  status on its own type's workflow
  ([`§ 4.2`](../../../config/schema/07-s4-work-item-facets.md#a-status-workflow-that-differs-by-item-type)).
  Where it answers `person`, the ask names that status and the item by identifier and title. On a
  yes, step 9 makes the move with `--advance-to terminal --argument <item> --approval <the merge_now
  record's address>`.
  Without one the move is reported unmade, never as another writer's. `procedure` is step 9's move
  and asks nothing. `nobody` and `unread` are reported as they came back.
- **Where the project maps no reviewing role, this ask says so**, and this pass answers that leg's
  own questions about itself and records them before asking. What moves is the record and never the
  ask — there is one ask either way.
- **An ask does not always reach a person as a prompt**; depending on how the session handles one,
  it can become a decision taken on their behalf from what they have already said. So say where the
  change stands in the message before asking.
- **Nothing answering is not a yes.** An ask that reached no person leaves the change open and the
  reply says it is waiting — [`§ 2`](../../../config/schema/05-s2-code-host.md#2-code-host)'s rule that absence of
  signal is not an answer.
- **An answer that corrects the design is a correction to record**, by
  [`§ 59 → A correction a person gives`](../../../config/schema/65-s59-the-practices-a-projects-software-is.md#a-correction-a-person-gives-and-where-it-goes). The
  change goes back to the implementing role with it, which records the rule and writes the fix in
  one change, and the ask is put again at the new head.
- **An answer that the person merges on the host themselves** is recorded as *later* with the words
  as given, and this role makes no merge call. ⛔ Read [`person-on-host.md`](person-on-host.md) then,
  and run its wait: the merge is noticed in this session, and the person types nothing. A move of
  the item that is the person's is asked for after it, as that file states.
- **Every other later is reported as an outcome**, not as a stop: the change stays open, the item
  stays where it is, step 10 does not run, and what is left is named the way step 7 names it.
- **The plain ask's answer is written where the next pass can read it**, not only into the reply,
  so a *later* answered in one window is not re-asked from scratch in the next. The form and the one
  command that writes it are [`§ 7`](../../../config/schema/10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads)'s, which
  the reviewing role's step 9 names; this role writes `merge_now` under the same keying, with
  `--head` naming the whole head commit it read before asking and `--verdict` from § 7's list. The
  verdict is this role's reading of the words and the words go in as given, so an answer the list
  does not settle is asked again rather than rounded to `approved`. A push after the answer is a
  question asked again, by the same section's rule on what an approval covers.
- **The answer is recorded as it came back, and `--by` names whoever actually gave it.** A person's
  name written against an answer they did not give is a fabricated attestation, and
  [`§ 7`](../../../config/schema/10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads) states that no guard
  can catch one. An answer that has not been given is not paraphrased out of anything the person
  said earlier: it is asked for. The one exception is an approval given in advance, which
  `merge_ahead.py admit` reads and records and this role never does
  ([`merge-ahead.md`](merge-ahead.md)).
- **A guard may refuse the merge call itself, and it is not argued with or edited to get past.**
  Where one is installed it reads this question's record and refuses a merge it does not approve
  ([`§ 7`](../../../config/schema/10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads)), and its refusal
  names what would unblock it. What it establishes is that an approval is recorded, never that a
  person gave it. A `done:` check a person answers holds the merge on its own record before this
  one is read, and where a try-it target is configured the run at the change's head holds it with
  `human_verification`, by
  [`§ 7`](../../../config/schema/10-s7-carrier.md#a-done-check-a-person-answers-holds-the-merge-before-the-ask-does).
  The newest run at the head of a gate reading the change's body holds it too, until it has
  concluded green after the body's last edit, by
  [`§ 7`](../../../config/schema/10-s7-carrier.md#the-newest-run-of-a-body-reading-gate-holds-the-merge-beside-the-done-checks).
- **Where the project states `prompt`, that guard puts such a merge to the person at the harness's
  own prompt instead of refusing it**
  ([`§ 7`](../../../config/schema/10-s7-carrier.md#a-merge-put-to-the-person-at-the-prompt-and-the-record-it-leaves)),
  and records the answer itself — except a merge such a check holds, which it refuses. Nothing
  this role does changes for it: the ask is still made and recorded before the merge call, so the
  guard finds an approval and has nothing to put.
