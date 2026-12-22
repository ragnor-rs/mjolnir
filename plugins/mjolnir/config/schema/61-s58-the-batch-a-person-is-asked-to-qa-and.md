## 58. The batch a person is asked to QA, and the verdict recorded per item

```yaml
qa_batch:
  asked: never | on_close       # default: never
  since: "<a commit or tag>"    # required_when: qa_batch.asked = on_close
  closes_alone:
    labels: []                  # default
    changed_lines: <lines added plus lines deleted by one item's change>
  bound:
    items: <how many landed items close a batch>
    changed_lines: <lines added plus lines deleted, across the landed changes>
```

Every look a person takes at the work is per item or never.
[§ 41](44-s41-what-a-deployed-item-is-judged-against.md#41-what-a-deployed-item-is-judged-against-and-the-readings-a-person-is-handed)'s acceptance
judges one deployed item, and only when a person starts it.
[§ 51](54-s51-a-groupings-contract-and-the-run-that.md#the-groupings-qa)'s grouping QA is machine readings, reported and then left. A project
carrying no grouping ([§ 4.8](07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)) has no point at
which a set of landed work is complete at all. So a person is asked about every item, which costs
too much for a typo fix, or about none, and nothing tells them what to try or records what they
found (#584).

This facet states when landed work is a **batch**, has the person asked for QA once when one
closes, and records their verdict on each item. It is no further leg of [§ The loop](03-the-loop.md#the-loop) and
no `carriers` entry answers for it: the finishing role reads it after a merge, and the starting role
before it takes an item.

### What the project states about a batch

| key | what it states |
|---|---|
| `asked` | `never`, the default, forms no batch, asks nobody, and no reply mentions one. `on_close` asks the person once when a batch closes |
| `since` | the commit or tag landings are counted from. Nothing at or before it is ever in a batch, so a project turning this on is not asked about its history |
| `closes_alone.labels` | the kinds of item that are a batch on their own: an item carrying one of these labels closes the batch it lands in |
| `closes_alone.changed_lines` | the size at which one item's change closes a batch on its own |
| `bound.items` | how many landed items close a batch |
| `bound.changed_lines` | the total size, across the landed changes, that closes a batch |

⛔ **A project asking for batch QA states at least one thing that closes a batch.** One stating
none would accumulate landed work for ever and ask nobody, so it is refused. Each number is a whole
number of one or more.

⛔ **The size and the kind are read, never guessed.** A change's size is the lines it added plus the
lines it deleted, read from the repository at the commit it landed as. A file git counts no lines
of is named beside the size and adds nothing to it. An item's kind is the labels the tracker
answers for it.

### What a batch is

A batch is the changes on the integration branch after `since` whose items carry no verdict, read
newest first. It is derived from the repository and the tracker on every read, and the carrier
keeps no record of its own: a store under a temporary directory does not outlive the days a batch
takes to fill, and a verdict belongs on the item.

- **It closes** when an item in it closes one on its own, or when a bound is reached. A run over a
  grouping ([§ 51](54-s51-a-groupings-contract-and-the-run-that.md#the-run-a-chain-of-workflows-split-at-every-ask)) that reads `done` closes the
  batch of what it landed, whatever the bounds say.
- **Which item a change is for is read from the message it landed with**: the tracker's closing
  reference ([§ 3](06-s3-tracker-port.md#3-tracker-port)'s `link_for_close`) or a line opening in the project's title
  form ([§ 2](05-s2-code-host.md#what-a-pull-request-title-opens-with)), and an item is named by the number that
  message carries. So a project whose landed messages carry neither forms no batch: where a squash
  keeps the change's title and drops its description, the reference has to be in the title or the
  subject the finishing role passes. A change whose reference § 41 withholds names no item in its
  message, and is not counted for one. ⛔ Where the tracker composes no reference and the project
  states no title form, the read stops as unread.
- **It is named** by the item-naming landings it runs between, oldest then newest.
- **A change naming no item** is shown in the batch and counted in its size, and carries no verdict,
  since a verdict is recorded on an item. A batch holding no item at all is not asked about.
- **An item that lands again** awaits a verdict of its own. A verdict names the commits it was given
  for, so an earlier one does not answer for a later landing.
- ⛔ **What could not be read is not an empty batch.** An item or its comments the tracker did not
  answer for, a `since` that names no commit on the branch, and a record edited after it was written
  each stop the read, by [§ 2](05-s2-code-host.md#2-code-host)'s rule that absence of signal is not an answer.

The branch read is the remote's copy where there is one, and nothing is fetched: the ref and the
commit it stood at are reported. Only the integration branch is read, so a change landed on another
of [§ 2](05-s2-code-host.md#2-code-host)'s `bases` joins a batch when it reaches that branch.

### The ask, made once

When a batch closes, the person is asked for QA in the reply, with the batch named and one section
per item:

- the item's identifier and title, and the change it landed as;
- each criterion with what its evidence showed when the change merged, read from the `Evidence`
  section of the merged change's body
  ([§ 48](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-section-the-changes-body-carries-and-the-merge-ask-it-holds)), with the tests tied
  to it where the section shows them
  ([§ 55](58-s55-an-items-criteria-tied-to-the-tests-that.md#55-an-items-criteria-tied-to-the-tests-that-exercise-them));
- what is left for a person to try: every criterion no reading showed passing, and every criterion
  of an item whose change shows no evidence.

⚠️ The section is read and the bundle is not. A reading holds only at the state of the tree it was
taken at, by § 48, and after the merge that tree is gone, so the bundle reads stale by its own rule.
The section is the copy rendered at the merge ask. A change whose body was not handed over reads as
evidence **unread**, never as none.

Where a grouping keeps a contract, its own QA is cited in the ask by criterion and reading. Its
wording and its evidence are § 51's and are not restated.

⛔ **The ask is made once.** It is marked on the batch's newest item when it is put. A batch already
asked reads as waiting on the person: it is named by the finishing role after a later merge and by
the starting role before it takes an item, it blocks neither, and it is put again only where the
person asks. What lands after the ask stays open for the next batch.

### The verdict a person gives on each item

The person answers per item: `passed`, `failed` or `not_checked`, in their own words. The verdict
is written onto each item as a comment carrying the batch, the commits, the verdict, the words as
they were given, who gave them and when.

- ⛔ **A verdict covers its batch whole.** A file answering for some of a batch's items, or for an
  item outside it, is refused and nothing is written. An item the person did not look at is
  recorded as `not_checked`, in their words, which is what happened.
- ⛔ **A record a failed write left part-way is finished under the batch's own name.** The newest
  answered batch is read to its oldest landing, and an item of it with no verdict is reported as
  owing `record`. The same file handed over again writes only the verdicts not yet on an item, and
  one stating a recorded verdict differently is refused.
- ⛔ **No later batch is recorded while anything is owed**, a failed item's follow-up included.
  That is what lets the read stop at the newest answered batch: every batch behind it was settled
  before the next could be recorded.
- ⛔ **A verdict names a person.** One whose giver names the route is refused, as
  [§ 43](46-s43-the-persons-go-on-the-approach-before.md#43-the-persons-go-on-the-approach-before-the-first-edit) refuses it, and a verdict with no
  words is refused for the same reason. A run that cannot reach a person stops with the ask put and
  records nothing.

### What a failed item becomes

⛔ **A failed verdict is work, and never only a remark.** One of two things follows it, and the
carrier reports the item as owed until one has:

- **The item is stepped back**, where the project rules a reverse edge for `qa_rejected`, or for
  `work_added_under_a_finished_item` where it rules none for the first
  ([§ 32](35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards)). The ask is made on that trigger and the edge decides
  where the item goes.
- **The person is asked to reopen it, or types a request to file it**, where the project rules
  neither or the step back was refused. A reopening is recorded once the tracker shows it. A
  failure is found work of the item that failed, so a new
  item is filed through the filing role only as
  [§ Nothing is deferred](03-the-loop.md#what-holds-found-work-to-its-item) admits one, and it is
  named beside the verdict.

Either way the failure is on the tracker: the verdict on the item it is about, and then the status
or the item it led to.

### The batch QA carrier, and what it never decides

`plugins/mjolnir/scripts/qa_batch.py` is the one carrier.

| subcommand | what it does | exits |
|---|---|---|
| `decide` | reads the batch and says whether it is closed | 0 closed and the ask is owed now, 4 no closed batch, 5 closed, asked and waiting on the person |
| `checklist` | prints the ask, with each item's criteria, evidence and what is left to try | 0, or 1 where no item awaits a verdict |
| `asked` | marks the batch as asked, on its newest item | 0 |
| `form` | prints the verdict file's format | 0 |
| `record` | holds a verdict file to this section and writes each verdict onto its item, newest landing first | 0, or 1 where it is refused |
| `follow` | steps a failed item back, or names the item filed for it | 0, or 1 where it is refused |

Every subcommand exits 3 where the project states `never`, and 2 where the configuration, the
repository, a file or the tracker could not be read. `decide` reports everything the newest answered
batch still owes, whatever else it reads: a failed item's step back or filed item, and a verdict a
failed write did not put on its item. The carrier gives no verdict, judges no item and chooses no
step: whether an item works is the person's, and which of the two follow-ups a failure gets is the
project's ruling.

What was measured: the carrier's own suite, over a scratch repository and a tracker it fakes. No
project states `on_close` yet, so no batch has been closed against a real tracker.
