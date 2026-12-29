## The settings a verified loop reads, and why each default is what it is

A verified loop reads these settings: what criteria are written against, how many critics read the
work, what the goal is and what it may spend, how far the legs run on their own, and whether a
proven change merges unasked. The keys are declared in one place, because several roles read them,
setup has to reach each, and a key a configuration states that the surface does not declare is
reported rather than read. The rule is [`schema.md §
46`](../../plugins/mjolnir/config/schema/49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps).

- **Every default keeps the behaviour the loop has without the setting, and a setting added here
  takes such a default**, so a project that states nothing sees no change. The reader's suite holds
  it directly: a configuration stating none of the keys resolves to the same facts and the same
  report as one stating each at its default.
- **A value no role acts on resolves to the default and is reported**, through the `# unread` mark.
  Declaring only each default would leave setup asking questions with one answer and the other
  values undeclared. Accepting every value silently would let a project state a value and see
  nothing say that it did nothing, which [`§
  11`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)
  forbids. The mark sits on the key, so the role that starts reading a key removes it in the same
  change, and no list in the reader can go on calling a key unread after its reader has landed.
- **`goal.budget` is § The loop's bound on returns**, not a second counter for the Stop hook. Two
  figures that both default to three would be the same fact stated twice. So the budget carries no
  mark: a stated budget is read, and the count it is held to is [`§
  44`](../../plugins/mjolnir/config/schema/47-s44-the-criteria-ledger-and-the-evidence.md#44-the-criteria-ledger-and-the-evidence-each-criterion-is-read-from)'s
  iteration count, which a new window does not reset. Zero is refused, since it would forbid the
  returns rather than bound them.
- **`critics` is read by the reviewing role, for the diff alone.** Its default is one, and every
  other use runs one critic whatever the key says.
- **`critic_areas` is `none` unless a project states otherwise.** The areas cost no further critic,
  and whether critics with areas find more than critics with one brief is not established: one study
  reports that four specialists judged code no better than one judge did
  ([2511.16708](https://arxiv.org/abs/2511.16708), as reported).
- **The empty arm is spelled `none`, never `off`.** The configuration is YAML, and a YAML 1.1
  reader takes a bare `off` as the boolean false, which would then be refused as a value outside the
  alternation it was written from.

### What this does not establish

`goal.on_spent` is the one key of the fence no role reads at any value but its default.
`orchestration.research` is read by the implementing role, by [`schema.md §
47`](../../plugins/mjolnir/config/schema/50-s47-an-items-research-and-the-read-only.md#47-an-items-research-and-the-read-only-workers-it-may-be-handed-to),
and `merge.mode` is read by the finishing role through [`schema.md §
49`](../../plugins/mjolnir/config/schema/52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes).
Under `person_on_host` it is also read by the merge guard, which refuses every merge, and by the
sweep, which stops what the merged branch's tree holds, by [`schema.md § The loop → A merge a person
makes on the
host`](../../plugins/mjolnir/config/schema/03-the-loop.md#a-merge-a-person-makes-on-the-host). The
fast-forward of the shared checkout reads no mode, by [`schema.md § The loop → The shared checkout
after a
merge`](../../plugins/mjolnir/config/schema/03-the-loop.md#the-shared-checkout-after-a-merge).
