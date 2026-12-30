## 29. The host's run operations

```yaml
host:
  runs:
    kind: github | none        # required; port: runs
```

**[§ 2](05-s2-code-host.md#2-code-host) states which runs exist and how one is read; this section states what a role
*does* with them.** The acts are a closed set and the table below is it — no count of them is
written here and no prose above the table repeats them, by § 3's rule for its own list. ⛔ No role
and no hook invokes a host client for any of them. The finishing role waits for a pull request's
runs and reads a failed one's log. Before the change is opened it also starts a scenario workflow
on the person's go and reads its run
([§ 31](34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened)).
The reviewing role does both and re-dispatches once a resolution
is in, [§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes)'s deploying role dispatches
with typed inputs and verifies a delivery from the log rather than from a conclusion, and a guard
asks whether the host's checks are answering at all; one call written once per reader drifts, and a
reader that does not exist yet is the cheapest one to not write it in. The deploying role reaches
all three operations through this port and carries no client.

A manual dispatch with typed inputs, a run listing keyed on a commit, a log retrieval and an
environment gate on a run are each a **host kind's** shape, as a workflow definition is
([§ 2](05-s2-code-host.md#the-facet-against-the-hosts-own-definitions)) — so they are implementations behind a port,
not a client every consumer spells out.

What being a port costs and settles is
[§ 26](29-s26-the-day-logs-destination-port.md#which-section-a-ports-operation-list-is-read-from)'s, for every port; this section adds
only what those rules are parameterised by.

⛔ The kind is a second key inside the host block and is deliberately not [§ 2](05-s2-code-host.md#2-code-host)'s own
`kind`. A port's kind set carries the word for *addresses nothing*
([§ 3](06-s3-tracker-port.md#the-trackerless-adapter-and-a-kind-with-no-implementation)), and `host.kind: none` would be
a project with no code host at all — which the `host` block contradicts wherever it marks one of
its keys required, the slug and [the landing](05-s2-code-host.md#how-a-pull-request-lands) among them. So the two keys
answer two questions: `host.kind` says who holds the code and answers about a pull request, and this
one says who can be asked about a *run*. A host that holds code and whose runs nothing here can
reach is the configuration the second word exists for.

It is not a second statement of `checks: []` either, and the pair is legitimate in both directions.
`checks: []` says the host defines no run this surface states — a fact about this project's
workflows; `kind: none` says no run here can be listed, read or started through a port at all — a
fact about the host. A project whose continuous integration is a service its code host knows
nothing about states both; a project whose host defines nothing today states `checks: []` with a
kind that answers, and `runs_for_ref` legitimately comes back with nothing. ⛔ Neither is derived
from the other.

⛔ The key is required and deliberately not defaulted, unlike
[§ 26](29-s26-the-day-logs-destination-port.md#26-the-day-logs-destination-port)'s. A default here would have to pick a **host kind** —
the assumption [§ 2](05-s2-code-host.md#the-facet-against-the-hosts-own-definitions) refuses to make about a workflow
definition. Defaulted to the word that addresses nothing, a project that never looked would be
indistinguishable from one that decided its runs are unreachable — [§ 2](05-s2-code-host.md#2-code-host)'s
absence-of-signal rule, the argument
[§ 21](24-s21-a-command-that-could-open-a-session-on-a.md#21-a-command-that-could-open-a-session-on-a-live-machine) makes for requiring its own list
and accepting an empty one.

Its kind sits in a block a code root may narrow, `host` being one of the two
[§ 1](04-s1-roots.md#a-projects-code-is-not-always-one-repository) lets an entry state over — so a project with
several roots may state this kind per root, and then there is no project-level answer at all. ⛔ A
reader asked for one refuses, naming the roots that carry it, and a consumer of the port names the
root instead, as § 4.7 has a role answer it off the item. The tracker port takes no root because one
tracker answers for every root of a project; this is a property of which block a kind sits in, not
a rule about ports.

This key invalidates every configuration written before it, and
[§ 1](04-s1-roots.md#the-surface-is-resolved-beside-the-configuration) states what such a change owes: the absent
form is stated in the same commit — `none`, with the whole block's own example carrying it — and
configurations outside this repository are refused until they write the key. Such a project gets
the reader's refusal naming this key, which is one line to answer.

### The run operations, and what each absence does

| Operation | What the procedure asks for | When the capability is absent |
|---|---|---|
| `merge_state` | whether **one change** conflicts with its base, as one of [§ 2](05-s2-code-host.md#a-changes-merge-state-is-read-before-its-runs)'s merge readings and never as the host's own words, a state the host has not computed yet being read again inside the operation before it is handed back as such — and, whatever the reading, the change's page as the host states it, as `url`, empty where the host states none, which [§ The loop](03-the-loop.md#the-ask-names-the-change-by-its-address-on-the-host) reads | the merge state is reported **unread**, which is not *clean*: the role says so, and an empty listing that follows is reported as possibly the conflict rather than as precondition 2 unmet |
| `runs_for_ref` | every run the host made **for one commit**, each named by the workflow [§ 2](05-s2-code-host.md#2-code-host)'s `checks` is keyed on — and, given the change, its merge state at that commit read first and carried beside the listing, a view of another head read again and then answered as uncomputed | the role has **no answer** about which runs exist, so [§ 2](05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is)'s precondition 2 is reported unanswered — never as *no run exists*, which is the same absence rule one key over |
| `conclusion` | one run's own answer, as one of [§ 2](05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is)'s five readings and never as the host's conclusion word — and the wait is asked for here, a run the host has not concluded being read again at the implementation's stated interval until it concludes or the wait's bound passes, a wait that ran out saying so. Given the change and asked to wait, its merge state is read before the wait, and anything but *not conflicting* is handed back with the reading withheld and nothing waited on. While it waits on a run [§ 2](05-s2-code-host.md#2-code-host)'s `checks` states, whether the run's commit [conflicts with its base](05-s2-code-host.md#a-branch-in-conflict-with-its-base-and-what-its-session-does) is read by git on every pass, and a conflict cancels as `cancel` does and ends the wait. A run whose job several checks share carries `checks`, below | preconditions 3 and 4 are reported unanswered and the run is reported **unread**: not green, not failed, and not something to wait for |
| `settle` | for one change's head, whether **every run [§ 2](05-s2-code-host.md#2-code-host)'s `checks` says reaches the change** exists and has concluded, and each run's reading — the change's merge state read first, which workflows reach it read off the facet against the change's own base and paths, and every run's conclusion and step count read from one listing of the commit's runs rather than a request per run. Asked to wait, it holds until every reached workflow has a run and every run has concluded, or its bound passes, re-reading at the implementation's stated interval: a pass asks only whether every run exists and has concluded, and the conclusions and step counts are read once, when the wait ends. A conflicting or closed change is handed back at once, an uncomputed one is read again, a conflict is read by git too on every pass of a wait and ends it whichever says it first, with what was cancelled under `cancelled`, and a head the host reports ahead of the commit asked about is said at once rather than waited out. Only a run of the change's own event answers for a reached workflow, and a reached workflow with no such run is named, and a wait that ran out says so — never a listing reported whole. `failed` and `not_run` name the checks of every run read, below | the role lists with `runs_for_ref`, compares the listing against what [§ 2](05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is)'s `covers` reports reached, and reads each run with `conclusion` — and reports any reached workflow with no run as precondition 2 **unanswered**, never as green over the runs that were listed |
| `await_merge` | whether **a person has merged one change** on the host, waited for at the implementation's stated interval until the change is merged or closed, or the wait's bound passes. It ends as `merged`, `closed` for a change closed unmerged, `timed_out` for one still open at the bound, or `throttled`, and carries the head, the branch, the base and the change's page as the host states them. A read that fails is read again on the next pass, and a wait whose reads keep failing is a failed call, never `timed_out`. What each end releases is [§ The loop](03-the-loop.md#a-merge-a-person-makes-on-the-host)'s | nothing waits: the change is named as waiting on the person's merge, and its state is read when the finishing role is entered on it again |
| `log` | the text one run printed, for the reading a conclusion cannot carry — and **how much of it came back out of how much there was**, since a log returned in part and reported as a log reads as the whole of what the run printed | the role has no log, so a failure stays undivided between an environment failure and a finding, and anything a log would have verified is reported **unverified** rather than taken off a conclusion |
| `dispatch` | one run started by hand: the workflow, the ref it is against, and the typed inputs it takes. ⚠️ A dispatch's ref is the named kind — a branch or a tag — the opposite form from the listing's, and a host kind's shape rather than this port's choice | nothing is started, and the role **names what the operator must run by hand** — the workflow, the ref and every input — and reports no run made. ⛔ A deploy is never reported as performed |
| `rerun` | one run started again whole, by its id: the run a role names because it concluded over something that has moved since, such as a body edited after its job read it. The run keeps its id, and what the new attempt answers is read with `settle` or `conclusion` | nothing is re-run, and the role **names the run the operator must re-run by hand**, by its id and its page on the host, and reports no run made |
| `cancel` | the runs of **one commit** that are still going, and of the commits before it on its branch, stopped because the commit can no longer be merged. It answers with the runs cancelled, those that had ended already and those the host refused, and it is refused itself unless what [a cancel is held to](#a-cancel-carries-no-go-and-what-holds-it) holds | nothing is stopped: the runs end by themselves, and what they conclude is not judged |

⛔ `conclusion` carries the reading and not a status for each caller to interpret. Which of the five
a run is in is [§ 2](05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is)'s, read from the host's own
facts; turning those facts into a reading happens **once**, behind the operation. The host's
conclusion word is not an input and does not reach a caller, for the reason that subsection states:
on the one host measured, one word arrives on several of the five readings.

⛔ **A result is named by its check, over every run.** A run of a workflow whose checks are
[steps of a shared job](05-s2-code-host.md#several-checks-in-one-job-each-a-named-step) carries `checks`: each check's name, its
reading and the reason. The run's own reading is green only where every one of them is. `settle`
puts beside `runs` two lists over all of them: `failed`, each check that failed, and `not_run`, each
with no result, whether skipped, cancelled, not there or unread, with its reason. A check with a
workflow of its own is in them under that workflow's name. A run a later one retired is in neither.
`left_out` is a third list: the checks [§ 2's
`selection`](05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them)
keeps off the change, each with its reason. One of them is neither missing, green nor under
`not_run`, and one that ran all the same is read like any other and is not in the list. `conclusion`
carries the list too where it is given the change. Without the change it cannot tell such a step
from one that was skipped, and reads it as not run.

⛔ A reading this port withholds is a precondition reported as the step it was. An unstated step
count is precondition 3 — an empty step list is a fact the host declined to give, while zero steps
is the never-started reading, so reading the first as the second would report *the queue ate this
run* about a run that may have executed everything. A run the host has not concluded, where the
wait was not asked for, is precondition 4. ⛔ Neither is a verdict and neither is a red
([§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)).

⛔ **A wait and a sweep each keep a stated request budget**, because every session on a machine
spends the one account's limits together. Measured on this repository: one session was refused
while 4,428 of 5,000 requests remained, and the read refused was the merge guard's.

| What reads the host | The budget it keeps |
|---|---|
| one wait, `settle` or `conclusion` asked to wait | **at most 28 requests in any 60 seconds**, for a commit of up to 100 runs and a change of fewer than 100 files, and 4 a minute once the host has computed the change's merge state for its head. A pass is one serial read on a fixed schedule, at most one every 30 seconds, so a minute holds at most two. A pass makes at most 13 requests: up to five reads of the change view, back to back while the host has not computed the merge state for the head; then either one comparison of the two heads, or one listing per 100 runs and, on a pass whose listing reads nothing pending, the full reading at one request per 15 runs (7). The change's base and paths are read once per wait (2). Two passes and that once is 2 × 13 + 2 = 28. A run whose jobs or steps run past the full reading's page adds one request to it, and a change of 100 files or more one request per hundred. `conclusion` makes one request a pass |
| one wait for a merge, `await_merge` | **at most 2 requests in any 60 seconds, and at most 221 in one wait.** A pass is one read of the change, one every 30 seconds for at most 6600 seconds (1 hour 50 minutes), a pause for a throttle counted inside that bound. The bound sits under the two hours a harness may allow a background command, so the wait ends itself and says how, rather than being stopped with nothing said |
| one `cancel` | **one request for each 100 runs of the branch and one for each run still going**, with one more for each cancel the host refuses, which is read back. A wait makes it once, as it ends |
| one sweep at a session's start | **at most one request, plus one per tree its local readings leave undecided and one per tree read as landed.** The host's activity listing is read once for the whole sweep's readings, never once per tree, since it is not filtered by branch, and a refused read is held as refused rather than asked again per tree. The undecided trees each need their branch's change listing, and a landed tree needs the confirmation of its merge before its removal |

A wait never asks the host's own watching client, which reads the host every three seconds. A wait
is made [in the background](05-s2-code-host.md#a-check-run-and-a-wait-for-one-are-started-in-the-background).

⛔ **A rate-limit refusal is failed and throttled.** Its wait: `retry-after`, else to the reset,
else 60 s, doubled per repeat; paused in a wait's bound, else `throttled`.

⛔ Every operation but `dispatch`, `rerun` and `cancel` writes nothing on the host, and `settle` and
`conclusion` write only through `cancel`, where they were asked to wait and met a conflict. An implementation of any
other whose call writes is a defect in that implementation, and is held there, where the calls are.

⚠️ `runs_for_ref` is keyed on a commit, and a branch is not one. A branch names whatever is newest
at the moment it is read, and precondition 2 asks about *this* commit, so an operation answering for
a branch would report a run that exists against a change nobody pushed yet.

### A dispatch, a re-run and a cancel are the only writes

A dispatch and a re-run each carry a go of their own. A cancel carries none, and is [held
otherwise](#a-cancel-carries-no-go-and-what-holds-it).

⛔ A dispatch does not happen without a go that names it, and the refusal is the port's. The
confirmation before a live environment is the one rail between a routine command and a production
write — so the refusal sits on the one operation that performs the act, not in each role that
reaches it.

⛔ The go names the dispatch it was given for — the workflow, the ref and the inputs — and a go that
does not is refused, naming which it failed to name, never composing the sentence that would
satisfy it: a refusal that handed the words back would be a form to fill in. That binding meets
[§ 19](22-s19-a-command-that-spends-and-the.md#what-an-approval-is-per-and-the-one-price-stated-before-a-turn-runs)'s *per invocation*
standard: an approval obtained for last week's ref does not clear this week's, and one for a
staging input does not clear the production one.

⚠️ What moved to the port is the refusal, not the asking. Every token the go must carry is one the
caller already holds, so the port cannot establish that a person gave the go at all — only that
whatever was passed names *this* dispatch and no other. A go replayed against a byte-identical
dispatch is one dispatch to this rail. ⛔ So the asking stays the role's, per dispatch, and the port
ensures an approval cannot be stretched to cover a dispatch it was not given for.

⛔ Every dispatch carries a go here; narrowing to a live target alone is not this section's. Which
targets are live is configured and never inferred from a name, in
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#which-target-and-what-makes-one-live) — § 21's allowlist names machines a session reaches
and answers nothing about a run's target. This refusal sits on the operation and reads no facet: a
guard that asked only where the surface could already tell would be silent on precisely the project
that names its deploy after an environment. Which target the role itself asks about is § 33's
question, and the two composing leaves a dispatch to a target nobody calls live still carrying a
go — [§ 7](10-s7-carrier.md#which-direction-a-guard-fails-in)'s direction and
[§ 21](24-s21-a-command-that-could-open-a-session-on-a.md#the-machines-named-are-the-ones-that-are-not-live)'s inversion: what is named is what is
*not* live.

⛔ A re-run is held the same way: it does not happen without a go naming the run's id as a whole
token, and the refusal is the port's, naming what the go failed to name. A go for one run does
not clear another, a run whose id merely begins or ends with the same digits included. The
asking stays the role's, per run, as it does for a dispatch.

#### A cancel carries no go, and what holds it

⛔ A cancel starts nothing and spends nothing, and a person asked first would be asked while the
runs they are asked about finish. So it is held by what it is made on, and the port refuses it,
naming which does not hold:

- the commit conflicts with its base, read by git at the call, and an unread base is no conflict;
- it is on a branch checked out in a tree this session holds, or in the tree the call is made from
  where no holder is recorded. A branch another session holds is that session's to act on.

Of that branch's runs it cancels the ones still going, of the named commit or of one before it,
whose workflow [§ 2](05-s2-code-host.md#2-code-host)'s `checks` states and no [deploy
target](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes)
names. So a run of the commit that fixes the conflict, of another branch, of the base and of a
deploy is never one of them. A cancel the host refuses is read back: a run that has ended is
reported as ended, and one still going as refused, with what the host said.

#### What a dispatch delivered, and whose approval the go is

⛔ A dispatch that went through is not a delivery, and what a run delivered is read from its log. A
green conclusion says the job ended — a fact about the run, not about the thing arriving, which
[§ 2](05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is) says a conclusion cannot carry. So `log`'s
absent case reports a delivery **unverified** rather than falling back to the conclusion beside it.

The go is not the approval a harness collects for a shell call.
[§ 19](22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without)'s rail and
[§ 21](24-s21-a-command-that-could-open-a-session-on-a.md#21-a-command-that-could-open-a-session-on-a-live-machine)'s each read a command a session
is about to run; a dispatch performed inside the port is no such call, and neither guard sees it.
