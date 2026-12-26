## An item's research, handed to workers that cannot write

Before this, an item's research ran in one window: the duplicate search, the specification copy,
the built check and the code reading each filled the window the implementation then worked in.
Three outside sources shaped the remedy. The research-plan-implement pattern finds that research
done in one thread re-reads files and fills the window, while subagents in separate contexts return
compressed findings. A survey of provider-built agents (arXiv:2609.00006) found every one of them
using sub-agents and structured notes for long tasks. And Anthropic's account of its multi-agent
research system records the costs: vague briefs made subagents misread and duplicate each other,
early versions spawned fifty subagents for simple questions, and multi-agent runs cost about
fifteen times the tokens of a single chat. The rule is
[`schema.md § 47`](../../plugins/mjolnir/config/schema/50-s47-an-items-research-and-the-read-only.md#47-an-items-research-and-the-read-only-workers-it-may-be-handed-to).

- **Off by default, and sized by the estimate under `auto`**, at
  [`schema.md § 47 → When workers run`](../../plugins/mjolnir/config/schema/50-s47-an-items-research-and-the-read-only.md#when-workers-run-and-how-many).
  The token cost is why the default is the old behaviour and why `auto` runs workers only in the
  upper half of a project's estimate ladder. The fifty-subagent failure is why the carrier caps the
  code readers at three and runs one reader per other slice, rather than leaving the lead to size
  its own fan-out. The key is declared in § 46's fence with `none` as its default, and it is the
  first of that fence's `# unread` keys to lose the mark: the implementing role acts on every value
  of it, so a stated `auto` is obeyed rather than resolved to `none`.
- **The web reader is the person's opt-in, per invocation, for an item's research.** A search query
  is published, so a standing project setting would publish an item's text on every run that
  nobody chose. A practice lookup sends a general question that carries none of it, which is why
  [`schema.md § 59`](../../plugins/mjolnir/config/schema/65-s59-the-practices-a-projects-software-is.md#what-a-lookup-sends-and-what-it-may-not)
  can put that one query under a setting.
- **Measured on 2026-12-01, what a worker's shell holds.** A headless session loaded the plugin from
  the item's tree (`claude -p --plugin-dir <tree>/plugins/mjolnir --permission-mode acceptEdits`)
  and dispatched one `mjolnir:researcher` subagent, with a hook beside it that recorded every tool
  call's payload. In the worker's shell, `printenv CLAUDE_PLUGIN_ROOT` printed nothing and exited 1:
  **the variable is not set there**. A script named by its absolute path ran. The worker invoked
  `mjolnir:load` through the `Skill` tool, and the skill's text arrived with every script path
  already absolute. Each recorded payload carried `agent_type: mjolnir:researcher` and an
  `agent_id`. So the plan carries the scripts directory and the skills root as absolute paths, at
  [`schema.md § 47 → What a brief carries`](../../plugins/mjolnir/config/schema/50-s47-an-items-research-and-the-read-only.md#what-a-brief-carries), and the guard keys on the
  agent type.
- **Measured the same day, what holds a worker's shell**, at
  [`schema.md § 47 → A worker writes nothing`](../../plugins/mjolnir/config/schema/50-s47-an-items-research-and-the-read-only.md#a-worker-writes-nothing-and-what-holds-it-to-that).
  The shipped worker, asked to run one read
  and three writes into the item's tree (a file, a branch, a work tree), ran the read and declined
  the three writes on its definition's instruction, so the hook was never reached. A probe copy of
  the plugin, whose `researcher` definition had the same name and tools and no instruction against
  writing, ran all four. The plugin's own `research.py guard` denied the file, the branch and the
  work tree, and let the read through. Afterwards the tree held none of them. The worker also
  rewrote one measurement command on its own, adding `; echo exit=$?`, which is the drift that
  makes the guard refuse a chained command whatever it chains.
- **The plan is kept before any worker runs, and the research is bound to the tree**, at
  [`schema.md § 47 → The plan, then the research, then the implementation plan`](../../plugins/mjolnir/config/schema/50-s47-an-items-research-and-the-read-only.md#the-plan-then-the-research-then-the-implementation-plan).
  The lead writing its plan first is the research system's own practice: a context that is lost
  shows what was asked of whom. The research is refused where the tree moved since the plan,
  because nothing but a worker was meant to be running, and no worker writes.
- **What the research finds wrong in the item is corrected on the item, and the plan waits for
  it**, at
  [`schema.md § 47 → A correction to the item's own text`](../../plugins/mjolnir/config/schema/50-s47-an-items-research-and-the-read-only.md#a-correction-to-the-items-own-text).
  The record is `corrections.json`, beside the item's other documents, and `research.py` carries its
  four commands. It establishes that the text changed as recorded and that the person answered where
  the condition changed. It does not establish that a correction is right, that the evidence it
  names says so, or that the words recorded as an answer are the person's.
- **A kept test plan and a written scenario change only on the person's go**, at
  [`schema.md § 47 → A kept test plan and a written scenario change only on the person's go`](../../plugins/mjolnir/config/schema/50-s47-an-items-research-and-the-read-only.md#a-kept-test-plan-and-a-written-scenario-change-only-on-the-persons-go).
  The record is `frozen.json`, beside the item's other documents, with each scenario's text under
  `texts`. It adds no key: which files are scenarios is read from the register facet and the
  `end_to_end` tiers. It establishes that a change was put to somebody and answered on the item. It
  does not establish that a stated repair is one, or that the words are the person's.
- **The fresh context is the documents, not a new process**, at
  [`schema.md § 47 → The implementing leg starts from the documents`](../../plugins/mjolnir/config/schema/50-s47-an-items-research-and-the-read-only.md#the-implementing-leg-starts-from-the-documents).
  The implementing role reads the
  research and the implementation plan, never the workers' transcripts. Running the implementing
  leg itself in a separate process is a carrier choice for the whole item, and § 47 leaves it to
  the section that states one.
- **The carrier holds the shape, the order and the binding, and never the findings**, at
  [`schema.md § 47 → What the research carrier holds`](../../plugins/mjolnir/config/schema/50-s47-an-items-research-and-the-read-only.md#what-the-research-carrier-holds-and-what-it-never-decides).
  Whether a worker found the right thing is a reading. What a script can hold is that the worker's
  shell ran nothing that writes, that the plan was kept first, and that the research describes the
  tree the implementation starts from.
