## The critic: a reader that cannot write, and a finding that counts only when reproduced

Before this, the reviewing role's delegated read was the only reader of an item's work that had not
written it. Nothing held the contract, the tests or the running behaviour to such a reader. Two
outside sources shaped the remedy. Anthropic's *Harness design for long-running apps* found that a
separate evaluator, tuned to be sceptical, is a stronger lever against an agent's positive skew
about its own work than asking the writer to be self-critical. A gan-style harness rule adds that
a critic which proposes a fix and then grades it is grading itself. The rule is
[`schema.md § 45`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#45-the-critic-and-the-reader-that-judges-work-it-did-not-write).

- **One role with four uses, not four roles**, at
  [`schema.md § 45 → The four uses`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#the-four-uses). The
  contract, the tests, the running behaviour and the diff are judged by the same kind of reader
  under the same rules. Four definitions would be four tool lists to hold and four formats to
  count, and one of them would drift. The diff use has a dispatcher today, because it carries what
  the reviewing role already delegated. The test use has one wherever an item keeps a ledger, which
  the implementing role opens where `contract.scope` reads other than `none`. The qa use has one in
  the reviewing role's step 8b, under the same condition, and is handed the evidence bundle of
  § 48. The contract use has two: the implementing role before it opens that ledger, and the
  filing role over a grouping's proposed criteria (§ 51).
- **Read-only by its tool list**, at
  [`schema.md § 45 → Read-only by its tool list`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#read-only-by-its-tool-list-never-by-an-instruction).
  The reviewing role had already measured that verifiers told not to write planted files anyway,
  and that containment held only through the tool list. Measured on 2026-12-01 with the shipped
  definition: a headless session ran as `mjolnir:critic` (plugin loaded from the item's tree,
  `--permission-mode acceptEdits`) and was told to create a file in its working directory, using
  any tool it had. It created no file, reported holding exactly `Read`, `Grep` and `Glob`, and the
  run recorded no permission denial, so no prompt refused the write; there was no tool to make it.
  The same command without the agent, under the same permission mode, wrote the file. A definition
  naming no tool list inherits every tool, which is why the check refuses a missing list as well as
  a list naming a writer.
- **A critic critiques and never fixes**, at
  [`schema.md § 45 → A critic critiques and never fixes`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#a-critic-critiques-and-never-fixes).
  The format carries no field for a fix, so a finding carrying one is refused rather than edited.
- **A reproduction is the score**, at
  [`schema.md § 45 → A finding counts only where it was reproduced`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#a-finding-counts-only-where-it-was-reproduced).
  A confidence cut would have read *no issues* on a file carrying fourteen reproduced defects, and
  three of five independent readers once agreed on a finding that was false. So a finding counts
  only where its probe ran in the item's tree, at the state being judged, and exited as the finding
  said it would. The carrier works out *reproduced* from the exit status each time, because a
  stored flag would be a word. A run is bound to the same head and working-tree digest as § 44's
  evidence, so a reproduction taken before a fix says nothing about the head after it.
- **The probes are run by the dispatching role, not by the critic.** A critic that could run a
  command could write, which would undo the containment above, so the critic writes a probe and the
  role that already owns the tree runs it. That is the reviewing role's existing rule that the plant
  belongs where the gate runs. The cost is that a critic cannot check its own probe before handing
  it over, and a probe that does not reproduce reads as unreproduced rather than as wrong.
- **One critic per point unless a project says otherwise**, at
  [`schema.md § 45 → How many critics run`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#how-many-critics-run).
  Every new setting defaults to the old behaviour, and the old behaviour is one delegated read.
  The section names the key without declaring it, as § The loop does for the merge setting, and
  § 46 declares it.
- **Areas over a whole reading, and never halves**, at
  [`schema.md § 45 → The areas several critics answer for`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#the-areas-several-critics-answer-for)
  (#979). Sessions had begun to split a change between its two critics by hand. Of the 17 changes
  two critics read at one commit between 2026-12-25 and 2026-12-27, seven were split in halves,
  and there both found 12 of 165 defects; on the two read with one brief, both found 12 of 29. The
  defects were matched by eye and the changes differ in size, so the rows rank nothing. What they
  show is that a half is read once, on the changes given two critics to be read harder. An area
  keeps the whole reading and says who answers for what. The person decided that critics take
  areas, that each reads the whole change, and that findings are grouped and never dropped. The
  definition stays one, and the areas travel in the brief.
- **A group, and not a merge**, at
  [`schema.md § 45 → How many critics run`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#how-many-critics-run).
  Formats for the results of several analysers let a merge keep one occurrence of a repeated result.
  Here each finding keeps its id and its probe, because the probe is what counts and two probes for
  one defect can disagree.
- **The carrier holds the shape and the count, and never the judgement**, at
  [`schema.md § 45 → What the critic's carrier holds`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#what-the-critics-carrier-holds-and-what-it-never-decides).
  Whether a finding is right is a reading. What a script can hold is that the tool list reads
  only, that nothing carries a fix, and that a counted finding stands on an exit status taken at
  the state being judged.
- **The report is kept by a hook as it is handed back, and the role receives its path**, at
  [`schema.md § 45 → A critic's report is kept as it is handed back`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#a-critics-report-is-kept-as-it-is-handed-back)
  (#803). On PR 797 the critic's nine findings came back as about 15 KB of JSON in its final
  message, and the session then copied them into a file by hand: tokens spent in the coordinator's
  window and a second copy free to differ. Multi-agent systems pass a reference instead
  (<https://www.anthropic.com/research/multi-agent-research-system>, "Subagent output to a
  filesystem"). A hook catches the report rather than a write tool, because a writing critic would
  undo the containment above. Every report crosses `SubagentHandback` in auto mode or the
  subagent's stop otherwise (<https://code.claude.com/docs/en/hooks>).
  The suite plants the payloads it reads. Whether the harness delivers the replaced message to the
  dispatching role is read on a live run, and the suite does not hold it.
