## 46. The settings a verified loop reads, and the default each one keeps

```yaml
contract:
  scope: none | item | grouping           # default: none
  grouping: <a grouping § 4.8 carries>    # required_when: contract.scope = grouping
critics: 1                                # default
critic_areas: none | by_change            # default: none
qa_passes: 3                              # default
goal:
  source: condition | metric              # default: condition
  metric: <a command exiting zero once the goal is met> # required_when: goal.source = metric
  budget: 3                               # default
  on_spent: stop | ask                    # default: stop; unread
orchestration:
  research: none | auto | always          # default: none
  item: none | subagents | workflow       # default: none
  attempts: 1                             # default
  milestone: none | workflow              # default: none
  width: 1                                # default
merge:
  mode: ask | auto_when_proven | person_on_host   # default: ask
  tiers:                                  # optional: absent, no path or size limit narrows it
    - name: "<the name a record carries>"
      paths: ["<a glob every path the change touches matches>"]
      max_changed_lines: <lines added plus lines deleted, across the change>
      max_deleted_lines: <lines deleted, across the change>
```

A loop that drives an item to its criteria, checks it with readers that did not write it, and lands
it reads the settings above. **Each default is the behaviour this surface states everywhere else**,
so a project that states none of these keys reads exactly as one written before this section
existed.

⛔ **`# unread` marks a key no role on this surface acts on at any value but its default.** A value
stated for such a key is still held to the key's alternation, so a misspelling is refused as it is
anywhere else. A value that differs from the default then **resolves to the default**, and the
reader reports it in `unavailable`, naming the value and this section. What the route does is
therefore what the default does, and the person reading the report knows the stated value did
nothing. A role that comes to act on a key removes the mark here, in the same change that teaches
the role to read it. The mark is never a promise about which values will one day be read, and a
project stating a marked value is not configured for anything by stating it.

| key | what its default does, which is what every value does while the key is marked | what the other values name |
|---|---|---|
| `contract.scope` | **read**: `none`, the item's own acceptance condition ([§ 4.4](07-s4-work-item-facets.md#44-template)) is the only statement of what done means, and no criteria are written before the work for anything wider | `item`: the implementing leg opens the item's criteria ledger from its acceptance condition before its first edit, after the contract critic's pass over them ([§ 44](47-s44-the-criteria-ledger-and-the-evidence.md#44-the-criteria-ledger-and-the-evidence-each-criterion-is-read-from), [§ 45](48-s45-the-critic-and-the-reader-that-judges.md#45-the-critic-and-the-reader-that-judges-work-it-did-not-write)). `grouping` does the same for every item, and the grouping `contract.grouping` names keeps a contract of its own per value: criteria agreed by the person before any item is filed into it, every item filed naming the criteria it covers, and a QA over the whole grouping, by [§ 51](54-s51-a-groupings-contract-and-the-run-that.md#51-a-groupings-contract-and-the-run-that-takes-its-items-as-a-set) |
| `critics` | **read**: `1`, one critic reads the diff, the reviewing role's one delegated read, by [§ 45](48-s45-the-critic-and-the-reader-that-judges.md#how-many-critics-run) | a larger whole number, the critics that read the diff side by side. Every other use runs one |
| `critic_areas` | **read**: `none`, every critic of a diff is given the same brief and no area | `by_change`: the areas a change needs are shared out over the critics that read it, by [§ 45](48-s45-the-critic-and-the-reader-that-judges.md#the-areas-several-critics-answer-for) |
| `qa_passes` | **read**: `3` QA critic passes may refuse on one head before the person is asked, by § 48 | a whole number of one or more |
| `goal.source` | **read**: `condition`, the goal a return is counted against is the item's stated acceptance condition, as [§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask) states | `metric` adds a figure to it: the command in `goal.metric`, run at the tree's top, prints the figure and exits zero once it meets its target and non-zero while it is short of it. The target is the command's own, and no key states it |
| `goal.budget` | **read**: the returns a goal may spend, the bound [§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask) counts in [§ 44](47-s44-the-criteria-ledger-and-the-evidence.md#44-the-criteria-ledger-and-the-evidence-each-criterion-is-read-from)'s iteration count, the fence's default where the project states none | a whole number of one or more |
| `goal.on_spent` | `stop`: the reading that would spend one return past the budget is a stop for the person, naming the head, the criteria still failing and the returns spent | `ask` puts the same facts to the person as one question with its options |
| `orchestration.research` | `none`: an item's research — the duplicate search, the specification, the built check and the code reading — runs in the window of the role that needs it. **Read, and unmarked**: the implementing role acts on every value, by [§ 47](50-s47-an-items-research-and-the-read-only.md#47-an-items-research-and-the-read-only-workers-it-may-be-handed-to) | `auto` hands it to read-only workers where the item is large enough to repay their cost; `always` does so for every item |
| `orchestration.item` | `none`: each leg of [§ The loop](03-the-loop.md#the-loop) enters the next as that section states, in the session holding the item. **Read, and unmarked**: the session holding the claim acts on every value, by [§ 50](53-s50-an-items-legs-run-as-one-pipeline-and.md#50-an-items-legs-run-as-one-pipeline-and-the-session-that-owns-it) | `subagents` runs the legs through subagents the session dispatches; `workflow` runs them through one workflow the session starts, which ships in the optional second plugin `mjolnir-orchestration` |
| `orchestration.attempts` | **read**: `1`, the implementing leg runs once, in the claim tree, exactly as [§ 50](53-s50-an-items-legs-run-as-one-pipeline-and.md#50-an-items-legs-run-as-one-pipeline-and-the-session-that-owns-it) states without it | a whole number of two or more: a pipeline runs that many implementations of the item side by side, each in a tree cut from the same base, graded by the criteria ledger's checks, by [§ 50 → Several attempts](53-s50-an-items-legs-run-as-one-pipeline-and.md#several-attempts-and-what-grades-them) |
| `orchestration.milestone` | **read**: `none`, items are started one at a time, from the ordering ([§ 12](15-s12-ordering.md#12-ordering)) | `workflow`: a grouping's items are run as a set, as a chain of workflows from the optional second plugin, split at every ask, by [§ 51](54-s51-a-groupings-contract-and-the-run-that.md#51-a-groupings-contract-and-the-run-that-takes-its-items-as-a-set) |
| `orchestration.width` | **read**: `1`, a run over a grouping runs one item pipeline at a time | a whole number of two or more: the item pipelines one link of [§ 51](54-s51-a-groupings-contract-and-the-run-that.md#51-a-groupings-contract-and-the-run-that-takes-its-items-as-a-set)'s chain runs side by side, and never more |
| `merge.mode` | **read**: `ask`, every merge is put to the person, by [§ The loop → The merge ask is the default](03-the-loop.md#the-merge-ask-is-the-default) | `auto_when_proven` admits a proven change without the ask, inside one of `merge.tiers` where the project states them, and where everything [§ 49](52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes) reads admits it, under the record that section writes. `person_on_host` leaves the merge to the person on the code host's own interface: the finishing role waits for it, the guard refuses every merge a session attempts, and the host's report of the merge releases the tree, by [§ The loop → A merge a person makes on the host](03-the-loop.md#a-merge-a-person-makes-on-the-host). Under every value the shared checkout is fast-forwarded after a merge, by [§ The loop → The shared checkout after a merge](03-the-loop.md#the-shared-checkout-after-a-merge) |

**The keys here a role reads carry no mark: `contract.scope`, `contract.grouping`, `critics`,
`critic_areas`, `qa_passes`, `goal.source`, `goal.metric`, `goal.budget`, `orchestration.research`, `orchestration.item`,
`orchestration.attempts`, `orchestration.milestone`, `orchestration.width`, `merge.mode` and
`merge.tiers`.** What reads the two `merge` keys is the finishing role, through
[§ 49](52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes)'s carrier, and the guard on
a merge, which holds the record that carrier writes. Under `person_on_host` the guard reads
`merge.mode` to refuse every merge, and the sweep on the event that opens a session reads it to
stop what the merged branch's tree holds. What reads the three `goal` keys is the
goal arm of the `Stop` hook
([§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s third reading that makes a
return), and § The loop's returns are counted against the budget wherever they are made.
[§ 47](50-s47-an-items-research-and-the-read-only.md#47-an-items-research-and-the-read-only-workers-it-may-be-handed-to) states what the
implementing role does at each value of `orchestration.research`, and
[§ 50](53-s50-an-items-legs-run-as-one-pipeline-and.md#50-an-items-legs-run-as-one-pipeline-and-the-session-that-owns-it) what the session
holding a claim does at each value of `orchestration.item` and `orchestration.attempts`, and
[§ 51](54-s51-a-groupings-contract-and-the-run-that.md#51-a-groupings-contract-and-the-run-that-takes-its-items-as-a-set) what a run over a
grouping does at each value of `contract.scope`, `orchestration.milestone` and
`orchestration.width`. A pass cap, an attempt count and a width are each a whole number of one or
more, and zero is refused as it is for the budget. A stated budget is the bound, and the count it is
held to is the ledger's, so a new window does not reset it. A budget of zero would not bound the
returns but forbid them, and one written blank is refused too. A metric that is a figure with no
target is not a goal, so the command carries the target itself: whether the figure meets it is its
exit status, and the figure is what it prints.

`goal.metric`, `contract.grouping` and `merge.tiers` carry no mark because they have no default to
resolve to. Each is read only under its arm — `goal.source: metric`, `contract.scope: grouping`,
`merge.mode: auto_when_proven`. The reader holds the first two to being written where their arm is
stated, and holds `contract.grouping` to naming a grouping
[§ 4.8](07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into) carries: one of the collection's names,
or `grouping` for the single form, which is the name the reader gives it. `merge.tiers` may be left
out, and one that is written is held to the shape § 49 states.

These keys belong to no facet of [§ 4](07-s4-work-item-facets.md#4-work-item-facets) and to no leg of [§ The loop](03-the-loop.md#the-loop):
no `carriers` entry answers for them. Which role reads each one is that role's own file, and while a
key is marked no role's file reads it.
