## 32. A status that moves backwards

```yaml
reversals:                  # the reverse edges this project rules; required
  - trigger: merged_under_a_later_role
    to_role: code_landed
    writer:  automation
```

The vocabulary an entry draws on, stated under the key it belongs to — the device
[§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check) uses, because a
member of a list sits at no path a marker can reach:

```yaml
reversals:
    trigger: merged_under_a_later_role | work_added_under_a_finished_item | acceptance_rejected | claim_released | qa_rejected
    to_role: "<one of § 4.2's own roles, read there>"
    writer:  "<one of § 4.2's own writers, read there>"
```

[§ 4.2](07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer) is an ordered set and every writer in it
advances; what this facet adds is the edge that section does not describe, and
[§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s `set_state` row names both directions
because one operation performs them.

⛔ The key is required, so a configuration that does not state it stops loading —
[§ 1](04-s1-roots.md#the-surface-is-resolved-beside-the-configuration)'s case of a change that makes a key
required: the absent form is `[]`, written into every configuration this repository carries, and
configurations outside this repository are refused until each writes the key. No check here can
reach them.

⚠️ This facet does not read that order either. An entry names the role it steps **to** and no role
it steps *from*, so there is no pair for a position to be compared across: what makes a move here a
step backwards is the project saying it is, by ruling the trigger. Nothing holds an entry to going
backwards at all — a project could rule an edge that steps an item forward, and it would be
performed. What would close it is an entry naming both ends, which no rule on this surface needs.

⛔ The failure it prevents is an item that ships invisibly. A role that deploys a batch reads each
item's role to decide what the batch carries, so an item left in a role its code no longer answers
for is in no batch and named in no batch report
([the reasons](../../../../docs/configuration-surface/35-a-status-that-moves-backwards-and-who.md#a-status-that-moves-backwards-and-who-moves-it)).

⛔ A reverse edge is configured and never derived, and `[]` means no reverse move. A role does not
step an item back on its own judgement, and a project that rules none has a procedure that performs
no reverse move at all.

⛔ It is asked for as one. The procedure does not discover a backwards move inside an advance: a
role that means to step an item back names the trigger, and an ask naming a trigger this project
does not rule is **refused with the key named**. That rules out the write nobody decided — a
tracker's own automation that writes the code-landed status off every closing merge steps an
already-deployed item back with no rule anywhere and nothing reporting it.

Both halves of that pair have a caller, and they are different roles.
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#the-batch-and-the-two-ways-of-assembling-one-that-are-wrong)'s role reads an item's role
where it advances it and is held to the rule below. The **ask for a step back** has five callers.
One is [§ 39](44-s41-what-a-deployed-item-is-judged-against.md#what-a-failing-criterion-does-and-the-step-this-facet-does-not-invent)'s, made on
this section's `acceptance_rejected` trigger when a criterion fails against the target the item was
deployed to. Another is the claim's own carrier, made on `claim_released` when a claim is given
up with its work unlanded ([§ 10](13-s10-branch-model.md#the-claim-on-a-work-item)). The third is the batch QA carrier,
made on `qa_rejected` when a person fails a landed item in a batch's QA
([§ 58](61-s58-the-batch-a-person-is-asked-to-qa-and.md#58-the-batch-a-person-is-asked-to-qa-and-the-verdict-recorded-per-item)). The
fourth is a session whose landed item was found undelivered, made on
`work_added_under_a_finished_item` where the `Stop` hook hands it back
([§ Nothing is deferred](03-the-loop.md#what-holds-found-work-to-its-item)). The fifth is a run of
[§ 63](70-s63-the-check-and-fix-of-a-deploy.md#the-one-umbrella-item),
made on the same trigger when a later round adds a defect to the umbrella item its last merge
finished. None invents an edge of its own:
a project ruling none has the ask refused with this key named. The one trigger left is reached
by no invocation; what is stated for it is the rule.

Inside a run of § 63 a failing criterion asks for no step back on `acceptance_rejected`: the fix is
made under the umbrella item, and the failed item keeps its role and is held until it passes.
Outside one that ask is made as § 41 states it.

**The trigger set is closed on the cases known to happen in a project's work**, ruled or not, and on
the cases the procedure's own acts create, stated below ([the
reasons](../../../../docs/configuration-surface/35-a-status-that-moves-backwards-and-who.md#a-status-that-moves-backwards-and-who-moves-it)).
Ruled is not the test: a tracker's own automation can perform a case the project's process rules
nowhere. A set closed on *ruled* would exclude the one case with no rule, which is the one that
needs a key.

One more case is deliberately not a word here — a deploy that fails after the advance was already
written — because the deploying role writes its advance only after the deploy is verified, so no
project's work performs it. A case a project's work performs is a word here whether or not that
project has a rule for it and whether or not a role in this procedure observes it; whether *this*
project configures it is a separate question its own `[]` answers.

⚠️ `claim_released` is created by the procedure and not by a project's work. It is admitted by the
test the next paragraph states for the excluded case — an advance that runs first: the procedure
itself advances an item to `in_flight` when its claim is taken, so a claim given up unlanded leaves
an item standing in a role nothing is working it under. The edge is ruled per project like every
other, and `[]` leaves the item where the claim put it.

⚠️ `qa_rejected` is created by the procedure too, and it is not `acceptance_rejected` under another
name. That trigger is a criterion failing against a target the item was deployed to, and a project
ruling it has ruled where a deployed item goes. A batch's QA is given on landed work, deployed or
not, so reusing the word would step an item back on a ruling made for a different event. It is
admitted on the same test as `claim_released`: the procedure's own act creates the case, since
§ 58 is what asks the person. A project ruling no edge for it has a failed item stepped back on
`work_added_under_a_finished_item` where it rules that one, and reopened by the person where it
rules neither
([§ 58](61-s58-the-batch-a-person-is-asked-to-qa-and.md#what-a-failed-item-becomes)).

The excluded case is the deploying role's, whose order is stated in [§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes), and the case is
**unreachable by construction**: the advance is written after the deploy it advances on has been
verified, so no failure meets an advance already written. What would admit the word is a project
whose advance runs first ([the reasons](../../../../docs/configuration-surface/36-what-a-deploy-role-has-to-do-and-what-its.md#what-a-deploy-role-has-to-do-and-what-its-targets-differ-in)).

⛔ A `to_role` no status maps is refused with the key named — a reader's refusal, not a role's
report: § 4.2's absent-role case is a legitimate configuration met against an item, and this one is
written in the file. ⛔ Two entries for one trigger are refused the same way, for the reason § 4.2
gives where two status words answer one role: the ask names a trigger, and two entries leave the
move undefined.

⛔ The writer read for a reverse move is the reversal's own, and the target status's writer is not
read for it. § 4.2's writer answers who advances *into* a status on the forward route, a different
act from stepping back into it, and the two legitimately differ — a deploy may write a status that
the person who ordered the work sends back. It is checked exactly as the forward one is: the ask is
refused where the configured writer is not the one asking, `never` refuses with no writer to hand
the move to, and each refusal **names the writer** (§ 4.2).

⛔ Only the role moves. The move writes the state and asks for nothing else on the item. A move that
edited the body would make the reversal a second author of the item —
[§ An artifact states what is true now](03-the-loop.md#an-artifact-states-what-is-true-now) answered by the wrong
party. Naming what the step back contradicts in the body is the obligation of whichever role asks
for the step back, not the port's.

⛔ A role reads an item's role where it *acts* on it, and never from a value read earlier in the
pass. A reversal can land between a read and a use, and a batch is then assembled from a role the
item no longer holds — the invisible shipment above, with no configuration wrong. It reaches a role
that acts and not one that reports: a reading carried across one pass to *say where the work
stands* is this rule's subject only once something is written on the strength of it.
