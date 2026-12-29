## 4. The rulings, part 8

### 105. Whether a long document is split, and what a whole file is held to

| # | Divergence | Ruling | Outcome lives in |
|---|---|---|---|
| 105 | A document of `docs/` had a recommended size for each section and none for the file, so three grew to several times what a session can read at once, and the step that reads documents against a change would read one of them whole on every change (#954) | **Every document has a recommended size for the whole file, and one over it is split into an index and parts.** The person's words, 2026-12-26: "repo shouldn't have large docs" and "the large documents should be split as part of #954. budgets should be set". A split moves text and drops none. The sizes stay recommended, by (92): a file kept over its target is named in the baseline with its size. Reading every part of a split document on every change was declined, since the split would then save nothing: the index is read and the parts the change concerns, and the choice is stated and made again by the review | [schema § 38 → A document's size](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#a-documents-size-held-against-a-budget-the-configuration-states), [schema § 62 → A document split into parts](../../plugins/mjolnir/config/schema/69-s62-the-documents-that-describe-what-a-project-does.md#a-document-split-into-parts) |

### 106. Whether a Mjolnir bug is filed from a session opened on another project

| # | Divergence | Ruling | Outcome lives in |
|---|---|---|---|
| 106 | By (104) a person who asked for a Mjolnir bug in another project's session was refused even where the text described Mjolnir alone, and had to start a second session and carry the text over (#972) | **That session files the issue, once the person has read exactly that text and said yes.** Asked on 2026-12-27 whether it may, "once you have seen the whole text and the outward check has passed", the person chose "Yes, allow it on my yes". They were told first that it changes (102) and (104), and that wording describing the other project becomes public where they and the check both miss it. The ban itself stands: a yes never overrides the check, and a figure or a name of the other project is refused on both routes. The yes covers one title and one body; a comment, an edit and every other text stay refused there. Without it the whole draft is kept privately, and a session on Mjolnir finds it by itself at its start. Keeping the words alone, as (104) had it, was dropped: the next session had to write the issue again from them | [schema § 14 → No figure and no description of another project leaves its machine](../../plugins/mjolnir/config/schema/17-s14-what-a-role-holds-and-what-may-cross-the.md#no-figure-and-no-description-of-another-project-leaves-its-machine), [schema § 61 → When a review is due](../../plugins/mjolnir/config/schema/68-s61-the-review-of-what-mjolnir-recorded.md#when-a-review-is-due-and-when-it-is-skipped) |

### 107. Whether a person may approve a session's merges before the changes exist

| # | Divergence | Ruling | Outcome lives in |
|---|---|---|---|
| 107 | People typed approvals such as "i approve merge. don't ask me" in eight sessions of this repository. The rules said nothing about them and what they did say was against them, so each session decided for itself: ten changes were merged on such words, and one session asked four more times after them (#994) | **The words are an approval of every merge of that session, and the session does not ask again.** They have to say both that merging is approved and that it is approved in advance or without being asked, and an ordinary yes stays an answer about one change. An approval still covers one commit: each merge gets its own record at its own commit, quoting the words, and the guard reads them again in the session's own transcript. Red, unfinished or unread checks hold the merge, and a failing criterion or a missed target is still put to the person. Wording that leaves it open is asked and never guessed. No setting was added, since the act is the person's and not the project's | [schema § The loop](../../plugins/mjolnir/config/schema/03-the-loop.md#an-approval-the-person-gives-in-advance), [schema § 7 → What a hook refuses](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads) |

### 108. Whether the configuration repeats the links the documents state

| # | Divergence | Ruling | Outcome lives in |
|---|---|---|---|
| 108 | (46) had each governed document declare its links in the configuration, checked against the text in both directions. In this repository that was 429 rows and 2,466 links, about 253,000 of the file's 362,350 bytes, every one of them measured from the text and none chosen as a restriction (#1010) | **A governed document needs no row, and its links are read from its text.** A row stays for a document a project restricts, held both ways as before, and it may leave `derived_from` out. An unreachable document and a broken link still fail. The person who ordered it was told on 2026-12-29 that it goes against (46) and § 38, and what is lost, and chose it. Two things are lost: adding a document or a link is no longer a deliberate edit of the configuration, so a link nobody intended is reported only where its document keeps a row; and the record of what each document was written from goes with the rows | [schema § 38 → The two edges](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#the-two-edges-and-which-of-them-is-enforced) |

### 109. Which design choices a role takes without asking

| # | Divergence | Ruling | Outcome lives in |
|---|---|---|---|
| 109 | Every open design question went to the person, and every new issue asked which milestone it goes in, by the rule that a role never picks a default and carries on. The person answered 141 design and scope questions and took the first option 113 times; all 20 questions about the milestone named the one being worked in (#997) | **A role takes its recommended option where the choice is easy to undo, and lists it in the change; a new issue may go into the first open milestone unasked.** The person's words, 2026-12-29: "mjolnir feels below the required level of autonomy", with the proposal they accepted: "For choices that are easy to undo, take the recommended option and list it in the pull request. Default new items to the current milestone. Keep asking about product behaviour, public text, spending and releases." In the other 28 answers the person chose differently, so what is taken is recorded with its other options, listed, read again by the review and named in the merge question. It is never kept as the person's answer. Settled in the item's design: a listed choice does not hold a merge the project's policy admits, and the reply after that merge lists it. A project turns the milestone default on by a setting | [schema § The loop](../../plugins/mjolnir/config/schema/03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked), [schema § 4.8](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into) |

### Where a ruling overrode a stated counter-argument

- **(8) was procedure and is now a choice.** It held that a project able to configure it would be
  choosing whether its tracker may hold two statements of one job. An appended section is one
  item, though, and the case against it was the scope's readability. Where somebody outside the
  build accepts items before work starts, a rewrite changes accepted text with only a comment to
  show for it. `rewrite` stays the default. A project choosing `append` pays the
  readability cost: its items' scope is read across the body and every dated section in order.
- **(5) overrides a direct argument against rounding down**: a deliberate under-statement is as
  wrong as an invented hour. It pairs with (4), since both cut one way.
- **(1) overrides its own first form**, the one ruling here replaced rather than extended. It was
  first settled as a project-level value. A key whose value one project needs two of is the shape to
  look for, and the axis is then the role rather than the project.
- **(29) overrides the simplest shape, one file at a stated path.** The four readings that moved it
  are about what a second reader of the store needs and what a store that is not a file has. One of
  the four rests on a role that is proposed and not built. A second copy of the contract per port
  was rejected as a second place a fallback could be defaulted; a sibling module and one entry per
  day across projects were rejected with the argument recorded beside the port.
- **(70) overrides its own first form**, which held that a per-deliverable invoice joined two roles
  each forbidden the other's half. Neither half moved: the hours breakdown still reads no rate, and
  billing still reads no commit. What made it one role's was reading the breakdown's lines as data
  rather than calling it, and seeing the second invoice type as general rather than a project's own.
- **(71), (72) and (73) override three statements of § The loop, each by keeping its reason.**
  Once per head, the self-answer and the ask's not being configuration each argued from a property
  — no fresh cap, nothing merged on a self-reading, no loop that merges unasked — and each property
  is still held, by where the count lives, by which reading a merge may act on, and by the default.
  What is given up is the sentence, and with it the guarantee that no configuration reaches the
  merge.
- **(2) overrides a *measured* claim** rather than a preference — two upstream issue numbers about
  permission-allowlist pollution, not re-verified. Repeated message flags are right either way.
- **(12) overrides the key's own stated purpose**, which was to let a reader tell a facet absent by
  decision from one that did not exist when the file was written. That purpose is met by the
  requiredness and `absent_reason` markers; what is given up is a diagnostic on a stale file,
  stated on the surface beside the retirement.
- **(14) withdraws a deliberate tolerance**: a `mirrors` holding a list of commands, accepted so the
  collision check could read whatever an entry mirrored rather than hold nothing — and
  the reader said in as many words that it promised nothing about this shape. The ruling takes
  the second way of stating one fact and gives back the per-command job and filter the list could
  not carry. A configuration written the tolerated way stops loading, stated on the surface beside
  the refusal.
- **(15) extended a key no consumer read at the time; (16) gave it one**, which matches a trigger's
  clause against the change's own event type and reports *no answer* where that type was never
  established. The counter-argument was that no consumer then read a type, and recording the limit
  would have been legitimate. What decided against it is the consumer that writes a verifier, the
  drift check (#49): comparing the facet
  to the workflow files with a dimension the facet cannot express, it could only report drift on a
  correct entry, green on an incomplete one, or the dimension undeterminable. The ruling rests on
  one entry: every other workflow in this repository states no `types:` key.
- **(10) was provisional and is no longer.** *Almost nothing survives extraction* held for the
  content and not the shape: no host, service, secret, build step or tier selection became
  shareable, while the third invocation shape, the inversion of liveness, the tracker write and the
  batch did. What reading a deploying role by its structure alone misses is what it *does with what
  it learned*.
- **(41) overrides the shape argument** that one role rendering two outputs is less to configure.
  Permissions decide: the two are alike in period and reader and differ in what each may do with
  the hours, and a mode is a switch on a role that may already do both. A project wanting both
  writes two artifact triples, and the rail keeps a presentation of a figure from becoming a
  second measurement of it.
- **(51) overrides a strong case.** A project replacing another plugin with this one needs every
  capability it used carried over or written down as dropped, and this may be one. Neither available
  shape survives its own test: a leg whose
  configured values no other leg reads, or a facet whose values nothing reads. The cost: a project
  arriving with raw sources and no specification gets only the three source rules on the filing
  leg, and a route to a carrier of its own for the writing.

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
