## The critic: a reader that cannot write, and a finding that counts only when reproduced

The reviewing role's delegated read of the diff holds neither the contract, the tests nor the
running behaviour to a reader that did not write the work. Two outside sources shape the remedy.
Anthropic's *Harness design for long-running apps* finds that a separate evaluator, tuned to be
sceptical, is a stronger lever against an agent's positive skew about its own work than asking the
writer to be self-critical. A gan-style harness rule adds that a critic which proposes a fix and
then grades it is grading itself. The rule is [`schema.md §
45`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#45-the-critic-and-the-reader-that-judges-work-it-did-not-write).

- **One role with four uses, not four roles**, at [`schema.md § 45 → The four
  uses`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#the-four-uses).
  The contract, the tests, the running behaviour and the diff are judged by the same kind of reader
  under the same rules. Four definitions would be four tool lists to hold and four formats to count,
  and one of them would drift. The diff use is dispatched by the reviewing role. The test use has a
  dispatcher wherever an item keeps a ledger, which the implementing role opens where
  `contract.scope` reads other than `none`. The qa use has one in the reviewing role's step 8b,
  under the same condition, and is handed the evidence bundle of § 48. The contract use has two: the
  implementing role before it opens that ledger, and the filing role over a grouping's proposed
  criteria (§ 51).
- **Read-only by its tool list**, at [`schema.md § 45 → Read-only by its tool
  list`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#read-only-by-its-tool-list-never-by-an-instruction).
  A reader told not to write can plant files anyway, and containment holds only through the tool
  list. A critic holds exactly `Read`, `Grep` and `Glob`, so a write it is asked for is refused by
  no prompt: there is no tool to make it, under any permission mode. A definition naming no tool
  list inherits every tool, which is why the check refuses a missing list as well as a list naming a
  writer.
- **A critic critiques and never fixes**, at
  [`schema.md § 45 → A critic critiques and never fixes`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#a-critic-critiques-and-never-fixes).
  The format carries no field for a fix, so a finding carrying one is refused rather than edited.
- **A reproduction is the score**, at [`schema.md § 45 → A finding counts only where it was
  reproduced`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#a-finding-counts-only-where-it-was-reproduced).
  A confidence cut can read *no issues* on a file carrying real defects, and independent readers can
  agree on a finding that is false. So a finding counts only where its probe ran in the item's tree,
  at the state being judged, and exited as the finding said it would. The carrier works out
  *reproduced* from the exit status each time, because a stored flag would be a word. A run is bound
  to the same head and working-tree digest as § 44's evidence, so a reproduction taken before a fix
  says nothing about the head after it.
- **The probes are run by the dispatching role, not by the critic.** A critic that could run a
  command could write, which would undo the containment above, so the critic writes a probe and the
  role that already owns the tree runs it. That is the reviewing role's existing rule that the plant
  belongs where the gate runs. The cost is that a critic cannot check its own probe before handing
  it over, and a probe that does not reproduce reads as unreproduced rather than as wrong.
- **One critic per point unless a project says otherwise**, at [`schema.md § 45 → How many critics
  run`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#how-many-critics-run).
  Every setting defaults to what the loop does without it, which is one delegated read. The section
  names the key without declaring it, as § The loop does for the merge setting, and § 46 declares
  it.
- **Areas over a whole reading, and never halves**, at [`schema.md § 45 → The areas several critics
  answer
  for`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#the-areas-several-critics-answer-for).
  A change split in halves between two critics has each half read once, on the changes given two
  critics to be read harder, so a defect one reader misses has no second reader. An area keeps the
  whole reading and says who answers for what: each critic reads the whole change, and findings are
  grouped and never dropped. The definition stays one, and the areas travel in the brief.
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
  [`schema.md § 45 → A critic's report is kept as it is handed
  back`](../../plugins/mjolnir/config/schema/48-s45-the-critic-and-the-reader-that-judges.md#a-critics-report-is-kept-as-it-is-handed-back).
  Findings copied by hand from a critic's final message spend tokens in the coordinator's window and
  make a second copy free to differ. Multi-agent systems pass a reference instead
  (<https://www.anthropic.com/research/multi-agent-research-system>, "Subagent output to a
  filesystem"). A hook catches the report rather than a write tool, because a writing critic would
  undo the containment above. Every report crosses `SubagentHandback` in auto mode or the subagent's
  stop otherwise (<https://code.claude.com/docs/en/hooks>).
  The suite plants the payloads it reads. Whether the harness delivers the replaced message to the
  dispatching role is read on a live run, and the suite does not hold it.
