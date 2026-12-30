## 63. The check and fix of a deploy, repeated until no defect is left

A deploy can leave a defect on its target with nobody working on it: a person starts every
check, fix and new deploy after it by hand. The role this section states does them in one run: it
checks what the target serves, fixes every defect in one work item, has the target deployed again
and checks again, until a check finds nothing. It states no key of its own. What it reads is
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes)'s
targets and
[§ 41](44-s41-what-a-deployed-item-is-judged-against.md#smoke-and-rounds-and-what-a-check-of-a-deploy-reads)'s
`identity`, `smoke` and `rounds`.

It is a run of roles that exist. The accepting role reads the items, the filing role files the one
item, the starting, implementing, finishing and reviewing roles make the fix, and the deploying
role deploys. What each states of its own work holds inside a run, but for what this section says
changes.

### How a run starts, and what stops it before a round

⛔ **A person starts a run by typing the skill's name, and nothing else starts one.** No role, agent,
hook or pipeline enters it, a run over a milestone included
([§ 51](54-s51-a-groupings-contract-and-the-run-that.md#what-stays-the-persons)): the run spends
several changes and several deploys, and that is the person's to order.

One run covers one target. With none named, or more than one, the person is asked which, also where
the project states one target alone. These stop the start, each naming the setting:

| what is missing | the setting |
|---|---|
| a deploy target | `deploy` |
| a role that judges on a target | `verify.carrier` |
| the command that prints the commit this target serves | `verify.identity.<target>` |
| the command that says which items this target serves | `deploy[].batch` |

### One round, and which items it reads

**A round is one check of what the target serves at one commit.** It reads every item the target's
batch command returns for the purpose `check`
([§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#what-the-batch-command-is-handed-and-what-its-answer-is-matched-against)),
the items of earlier deploys and the ones a person already accepted included, then every item an
earlier round of this run read, and the umbrella item. An item that passed is read again, since a
fix can break it. An item that is served and could not be read, or that the tracker does not hold,
is named. So is one the target's `excludes` leaves out, and the round can still be clean.

The accepting role takes the readings, each with a `verdict` of `pass` or `fail`
([§ 41](44-s41-what-a-deployed-item-is-judged-against.md#what-the-role-records-and-what-it-may-not-record)).
⛔ A record taken on another commit than the round's is refused, and so is a smoke test the target
served another commit before or after.

### The smoke test on a deployed target

Every round runs the target's own smoke test, `verify.smoke.<target>`, and has one of three results:

| the result | when |
|---|---|
| passed | it exited 0 and printed that it ran at least one case |
| failed | it printed that it ran at least one case, and exited otherwise |
| not run | none is stated for this target, a variable it needs holds no value, it could not start, it did not finish in ten minutes, or it printed no count or a count of zero |

⛔ **Not run is never passed**, and it is reported with its reason. A test that
started and did not finish, or exited otherwise than 0 and printed no count, stays not run and owes
a cause as a failed one does: what was deployed, the environment, or the test itself. One whose
command the shell could not start, or that printed a count of zero and exited so, has said itself
that it ran nothing: it may be given a cause and owes none. A target is only ever given the test stated for it.

It is a third thing beside the two this surface already calls a smoke test. A suite's
`smoke_scenarios`
([§ 31](34-s31-test-tiers--what-each-one-needs-before.md#how-many-scenarios-run-by-how-much-the-change-can-break))
run on a change before it is opened. The smoke tier of
[§ 56](59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases)
runs at the head of a release before anything is written. This one runs against a deployed target
and changes nothing there.

### What is a defect, and what is not

| what the round met | what it is |
|---|---|
| a criterion of an item read as failing, an accepted item's included | a defect of that item, once for each criterion |
| a smoke test that failed or was stopped, or a target that does not come up, because of what was deployed | a defect of no item |
| the same because of the environment, or a variable with no value | no defect: what is missing is named, and no round is counted |
| the same with a cause nobody can tell | the person is asked, and the round waits for the answer |
| a smoke test that was stopped because its own command is wrong | no defect: what to correct is named, and the round is no clean one |
| a defect the accepting role met that belongs to no item | a defect of no item |
| a defect the person reports during the run | a defect, as any other, kept in their words beside a reading of the same criterion. It may name any item the run has listed, also while the target is down. One reported between two rounds is written on the umbrella item at once, or when that item is filed, and is a defect of the next. A run that stops writes there every defect it had not yet written. Where it had filed no such item, the next run on that target takes up what the person reported |
| an item with no criteria, an item that is unread, a criterion nobody can answer | no defect: named, and the round is no clean one |
| a criterion only a later target can answer | no defect: held by § 41, named, and the round can still be clean |

### How a round ends

⛔ **Every defect of a round is collected before its fix starts**, so a round makes one fix and one
new deploy. A round closes once every item has a reading, the smoke test has a result and every
failure has a cause. The commit the target serves is read again then:

| the round closes as | when | what follows |
|---|---|---|
| `clean` | no defect, the smoke test passed and nothing unread | the run ends |
| `defects` | at least one defect | the fix, or the question at the limit |
| `incomplete` | no defect, and something was not read | what was not read is named, and the round is taken again once it can be |
| `moved` | the target serves another commit than when the round began | the round is taken again on the commit served now |
| `environment` | the environment failed, whatever else was read: a criterion read as failing then may be the same failure, so it is read again | what is missing is named, and the round is taken again once it is repaired |

⛔ **`clean` is no acceptance.** The run moves no item to the accepted status, the umbrella item
included: that is the person's by § 41. The reply lists each item that waits for them, with its
readings, and names each accepted item that failed in a round.

### The one umbrella item

**All defects of a run are fixed under one work item.** It is filed after the first round that
closes with a defect, and a run that finds none files nothing. Each defect is an entry saying what
failed, where it was seen and which item and criterion it belongs to, or that it belongs to none. It
gives the item two criteria: that the cause is removed, read in the tree, and that the failing check
passes on the target at a commit that holds the fix, which is held past the merge
([§ 41](44-s41-what-a-deployed-item-is-judged-against.md#a-criterion-only-a-deploy-target-can-answer-and-what-holds-it-past-the-merge)).
A defect of a later round is an entry of the same item, also where a merge closed it. It is then
stepped back on [§ 32](35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards)'s
`work_added_under_a_finished_item`, or reopened by the person where the project rules no such edge.

⛔ **The person's own start admits that one item and nothing else.** Its create carries the run,
`port.py --invoke create_item --deploy-check <run>`, and passes only where the start is read off
the session's transcript as typed by the person, a round closed with a defect and the run has no
umbrella item. A start that could not be read files nothing until the person is asked. While a run
is open, every other create is judged by [what holds found work to its
item](03-the-loop.md#what-holds-found-work-to-its-item).

**A failed item says so.** Each one gets a comment naming the failed criteria and the umbrella item.
One that is not accepted yet is also held on them, so no writer that asks through the port can move
it to the accepted status until each is read as passing on the target. It keeps its status and is
not stepped back, so the next round is still handed it. An accepted item keeps its status and gets
the comment alone.

### The fix, the new deploy and the go

⛔ **The fix has no way of its own to the integration branch.** It goes through the starting,
implementing, finishing and reviewing roles, with the tests, the review and the merge approval of
any other change.

⛔ **A go for an earlier round does not cover this one.** The deploying role is entered for each new
deploy and asks as
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#which-target-and-what-makes-one-live) has
it ask. A go that is refused or unanswered stops the run with nothing deployed, and so does a target
whose `requires_role` some item is short of. The reply then names each such item and each fix that
is not on the target.

⛔ **A merged fix is not a deployed one.** The new deploy counts once the commit the target serves
holds the fix, which git answers. No reading of the next round is taken before it does, nor on a
target that went back to a commit without it. A comparison git could not make is not established,
and is read as neither.

### How many rounds, and the question at the limit

A round that closes with defects is counted; no other is. `verify.rounds` is how many are taken
before the person is asked, three where the project states none. The round that reaches the limit is
closed first, since only a check can show what is left. The question names the defects left and what
each round tried, and the person allows more rounds or stops the run. No fix starts before the
answer.

**The count is kept on the umbrella item**, as marked comments: each counted round, each fix with
what it tried, each answer at the limit and the end. A run another session or another clone goes on
with reads the count there, and a run they say ended clean is not continued. Only comments of the
identity the tracker authenticates count. ⛔ A count that could not be read stops the run and is
never read as none.

### The carrier, and what it does not hold

`plugins/mjolnir/scripts/deploy_check.py` decides a run: `open` starts or continues one, and `items`,
`smoke`, `cause`, `reading`, `defect` and `close-round` are a round. `entries` and `tell` serve the
umbrella item and the failed ones, `limit` the question, `fix`, `redeploy` and `redeployed` the way
back to the target, and `stopped` and `state` the end. Each answer names the step that follows, as
`next`. A run is kept in the clone's record store
([§ 11](14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe)).

| exit | what it says |
|---|---|
| 0 | answered |
| 1 | refused, or not established, with why |
| 2 | the configuration could not be read |
| 3 | `question` is put to the person before anything else |
| 4 | the run stopped: what is left, and each fix that is not on the target |

⛔ **What it does not hold.** Whether a reading was right is the accepting role's, whether the cause
of a failure was found is the session's, and whether a smoke test is a good one, or changes nothing
on the target, is the project's. The harness holds that only a person starts the skill, by the
`disable-model-invocation` its file states.
