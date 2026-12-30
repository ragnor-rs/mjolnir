## 4. The rulings, part 8

### 105. Whether a long document is split, and what a whole file is held to

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 105 | Whether a long document is split, and what a whole file is held to | **Every document has a recommended size for the whole file, and one over it is split into an index and parts.** With a size for each section and none for the file, a document grows past what a session can read at once, and the step that reads documents against a change would read it whole on every change. A split moves text and drops none. The sizes stay recommended, by (92): a file kept over its target is named in the baseline with its size. Reading every part of a split document on every change is declined, since the split would then save nothing: the index is read and the parts the change concerns, and the choice is stated and made again by the review | [schema § 38 → A document's size](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#a-documents-size-held-against-a-budget-the-configuration-states), [schema § 62 → A document split into parts](../../plugins/mjolnir/config/schema/69-s62-the-documents-that-describe-what-a-project-does.md#a-document-split-into-parts) |

### 106. Whether a Mjolnir bug is filed from a session opened on another project

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 106 | Whether a Mjolnir bug is filed from a session opened on another project | **That session files the issue, once the person has read exactly that text and said yes.** Refusing it even where the text describes Mjolnir alone would make the person start a second session and carry the text over. The cost is that wording describing the other project becomes public where the person and the check both miss it. The ban itself stands: a yes never overrides the check, and a figure or a name of the other project is refused on both routes. The yes covers one title and one body; a comment, an edit and every other text stay refused there. Without it the whole draft is kept privately, and a session on Mjolnir finds it by itself at its start. Keeping the person's words alone is declined: the next session would have to write the issue again from them | [schema § 14 → No figure and no description of another project leaves its machine](../../plugins/mjolnir/config/schema/17-s14-what-a-role-holds-and-what-may-cross-the.md#no-figure-and-no-description-of-another-project-leaves-its-machine), [schema § 61 → When a review is due](../../plugins/mjolnir/config/schema/68-s61-the-review-of-what-mjolnir-recorded.md#when-a-review-is-due-and-when-it-is-skipped) |

### 107. Whether a person may approve a session's merges before the changes exist

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 107 | Whether a person may approve a session's merges before the changes exist | **Yes: words such as "i approve merge. don't ask me" approve every merge of that session, and the session does not ask again.** With no rule for them each session would decide for itself, one merging on the words and another asking again. They have to say both that merging is approved and that it is approved in advance or without being asked, and an ordinary yes stays an answer about one change. An approval still covers one commit: each merge gets its own record at its own commit, quoting the words, and the guard reads them again in the session's own transcript. Red, unfinished or unread checks hold the merge, and a failing criterion or a missed target is still put to the person. Wording that leaves it open is asked and never guessed. There is no setting for it, since the act is the person's and not the project's | [schema § The loop](../../plugins/mjolnir/config/schema/03-the-loop.md#an-approval-the-person-gives-in-advance), [schema § 7 → What a hook refuses](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads) |

### 108. Whether the configuration repeats the links the documents state

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 108 | Whether the configuration repeats the links the documents state | **A governed document needs no row, and its links are read from its text.** A row for every document, held against the text both ways as (46) has it, makes most of the configuration a copy of links measured from the text, none of them chosen as a restriction. A row stays for a document a project restricts, held both ways, and it may leave `derived_from` out. An unreachable document and a broken link still fail. This goes against (46), and two things are lost: adding a document or a link is no deliberate edit of the configuration, so a link nobody intended is reported only where its document keeps a row; and no row records what a document was written from | [schema § 38 → The two edges](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#the-two-edges-and-which-of-them-is-enforced) |

### 109. Which design choices a role takes without asking

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 109 | Which design choices a role takes without asking | **A role takes its recommended option where the choice is easy to undo, and lists it in the change; a new issue may go into the first open milestone unasked.** Product behaviour, public text, spending and releases are still asked about. A question for every choice stops the work for an answer that is nearly always the recommended option. It is not always that one, so what is taken is recorded with its other options, listed, read again by the review and named in the merge question. It is never kept as the person's answer. A listed choice does not hold a merge the project's policy admits, and the reply after that merge lists it. A project turns the milestone default on by a setting | [schema § The loop](../../plugins/mjolnir/config/schema/03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked), [schema § 4.8](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into) |

### 110. Whether a change runs every check or the ones it can break

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 110 | Whether a change runs every check or the ones it can break | **A change runs the tests its radius calls for, and the full set runs after each merge and before a release.** Unit tests test independent pieces of code, so the tests of code a change leaves alone show nothing about it, and running them makes a small change wait for them. A small change runs the tests of what it touches, a medium one those of the code that uses it too, a large one all. A document or a configuration file a test reads counts as code. The cost is that a break the lists miss is seen on the main branch after the merge, so a check left out is always named as not run, and whatever cannot be read runs everything. It is off until a project turns it on, because it rests on lists the project keeps and on a radius it reads | [schema § 2 → What a check watches](../../plugins/mjolnir/config/schema/05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them), [schema § The loop](../../plugins/mjolnir/config/schema/03-the-loop.md#what-earns-a-test-and-what-makes-its-red-believable) |

### 111. Who carries a deploy from its first check to a target without a defect

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 111 | Whether checking a deploy, fixing what it broke and deploying again is a role of its own, a step of the deploying role or an arm of the accepting one | **A role of its own that a person starts, and that enters the roles which exist for every part of the work.** An arm of the accepting role is declined: that role is trusted with the reading because it fixes nothing. A step of the deploying role is declined: a deploy would then order fixes and further deploys nobody asked for. So it is started by its typed name alone, and no role or milestone run enters it. All defects go into one work item and all of a round into one change, since an item for each defect costs a review and a deploy each; the price is one larger change. The start admits that one item and no other. A go covers one deploy, so a live target is asked about each time. It stops after a stated number of rounds and asks, since a defect no fix removes would otherwise go on spending. It accepts nothing: the verdict is the person's by (54). An item that passed is read again every round, because a fix can break it | [schema § 63](../../plugins/mjolnir/config/schema/70-s63-the-check-and-fix-of-a-deploy.md#63-the-check-and-fix-of-a-deploy-repeated-until-no-defect-is-left), [schema § 63 → The one umbrella item](../../plugins/mjolnir/config/schema/70-s63-the-check-and-fix-of-a-deploy.md#the-one-umbrella-item), [schema § 63 → The fix, the new deploy and the go](../../plugins/mjolnir/config/schema/70-s63-the-check-and-fix-of-a-deploy.md#the-fix-the-new-deploy-and-the-go), [schema § 63 → How many rounds](../../plugins/mjolnir/config/schema/70-s63-the-check-and-fix-of-a-deploy.md#how-many-rounds-and-the-question-at-the-limit), the skill |

### Where a ruling stands against a stated counter-argument

- **(8) is a choice and not procedure.** The argument against configuring it is that a project would
  be choosing whether its tracker may hold two statements of one job. An appended section is one
  item, though, and the case against it is the scope's readability. Where somebody outside the
  build accepts items before work starts, a rewrite changes accepted text with only a comment to
  show for it. `rewrite` is the default. A project choosing `append` pays the readability cost: its
  items' scope is read across the body and every dated section in order.
- **(5) stands against a direct argument on rounding down**: a deliberate under-statement is as
  wrong as an invented hour. It pairs with (4), since both cut one way.
- **(1) stands against the simpler shape, one value for a project.** A key whose value one project
  needs two of is the shape to look for, and the axis is then the role rather than the project.
- **(29) stands against the simplest shape, one file at a stated path.** What decides it is what a
  second reader of the store needs and what a store that is not a file has. A second copy of the
  contract per port is declined as a second place a fallback could be defaulted; a sibling module
  and one entry per day across projects are declined with the argument recorded beside the port.
- **(70) stands against the argument that a per-deliverable invoice joins two roles, each forbidden
  the other's half.** Neither half moves: the hours breakdown reads no rate, and billing reads no
  commit. What makes it one role's is that billing reads the breakdown's lines as data rather than
  calling it, and that the second invoice type is general rather than a project's own.
- **(71), (72) and (73) stand against three other statements, each by keeping its reason.** One
  return per head, *implemented* as the session's own answer about its work, and an ask that is no
  configuration each argue from a property: no fresh cap, nothing merged on a self-reading, no loop
  that merges unasked. Each property is held, by where the count lives, by which reading a merge may
  act on, and by the default. The cost is that a configuration can reach the merge.
- **(2) does not rest on its claim about permission-allowlist pollution**, an upstream defect whose
  presence is an open question. Repeated message flags are right either way.
- **(12) stands against the purpose of a revision key**, which is to let a reader tell a facet
  absent by decision from one that did not exist when the file was written. That purpose is met by
  the requiredness and `absent_reason` markers; the cost is a diagnostic on a stale file, stated on
  the surface beside the retirement.
- **(14) stands against tolerating a list.** A `mirrors` holding a list of commands would let the
  collision check read whatever an entry mirrors rather than hold nothing. It would also be a second
  way of stating one fact, and it cannot carry the per-command job and filter. A configuration
  written that way does not load, stated on the surface beside the refusal.
- **(15) and (16) stand against leaving the event's type out and stating the limit.** (16) matches a
  trigger's clause against the change's own event type and reports *no answer* where that type is
  not established. What decides it is the drift check: comparing the facet to the workflow files
  with a dimension the facet cannot express, it could only report drift on a correct entry, green on
  an incomplete one, or the dimension undeterminable. ⚠️ The ruling rests on one entry: every other
  workflow in this repository states no `types:` key.
- **(10) stands against the reading that almost nothing about a deploy is shareable.** That holds
  for the content and not the shape: no host, service, secret, build step or tier selection is
  shareable, while the third invocation shape, the inversion of liveness, the tracker write and the
  batch are. What reading a deploying role by its structure alone misses is what it *does with what
  it learned*.
- **(41) stands against the shape argument** that one role rendering two outputs is less to
  configure. Permissions decide: the two are alike in period and reader and differ in what each may
  do with the hours, and a mode is a switch on a role that may already do both. A project wanting
  both writes two artifact triples, and the rail keeps a presentation of a figure from becoming a
  second measurement of it.
- **(51) stands against a strong case.** A project replacing another plugin with this one needs
  every capability it uses carried over or written down as dropped, and this may be one. Neither
  available shape survives its own test: a leg whose configured values no other leg reads, or a
  facet whose values nothing reads. The cost: a project arriving with raw sources and no
  specification gets only the three source rules on the filing leg, and a route to a carrier of its
  own for the writing.

### Further things that are configuration, not procedure

The **readiness gate**
([schema § 5](../../plugins/mjolnir/config/schema/08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)),
the day log's **exclusion list**
([schema § 9](../../plugins/mjolnir/config/schema/12-s9-day-log.md#9-day-log)) and **what counts as done**
([schema § 13](../../plugins/mjolnir/config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check))
— each an ordered list of named checks drawn from a shared library rather than a fixed sequence. The
reasons are in `configuration-surface.md`.

What counts as done also has each check state who answers it: one rule can be split between a person
and a machine in ways a single human-answered flag gets wrong in opposite directions.
