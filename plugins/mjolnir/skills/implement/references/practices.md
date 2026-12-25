# Implement: the practices a project names, design stage step 2

**`practices.py decide` exits 0** ⇒ the files it lists are read as part of the research, and the item's topics are
named from them and from the item: each thing the item touches that a practice could govern.
Where it lists `enforcement` — the project names no source — those of the files that bear on what
the item touches are read too, and named in the note's `read`: a rule the repository's lint or CI
already enforces is a stated practice, and a criterion it answers is a check rather than a test
somebody writes again.
Where a file read states the practice, that is the answer. Where none does and `lookup` came back
true, write the question as
[§ 59 → What a lookup sends](../../../config/schema/65-s59-the-practices-a-projects-software-is.md#what-a-lookup-sends-and-what-it-may-not)
bounds it. ⛔ Before any is sent, hold the questions, one to a line, to the carrier and then to
the outward check, and send none that either refuses:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/practices.py" questions --file <the questions> --root <work-root>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/boundary.py" write --file <the questions> --surface 'a web search' --no-project
```

Otherwise the topic is written as unstated, with why.

Once the research is kept, whether it was done in this window or by workers, write the note in the
form `practices.py form` prints and keep it, before the implementation plan:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/practices.py" keep --item <the item> --file <the note> --root <work-root>
```

A refusal is fixed and handed over again. What the practices reader found, read off the `kept:`
file the hand-back hook wrote for it (§ 45), is written into the note as `looked_up`; what a `web`
reader found for the item is the research's, and is not. A practice
that was looked up and that the design follows is written into the project's record, with the
address it was read at, so the next item reads it as stated; one that asks for comments in code
never is, by § 59. The record is in the tree, so the
planner returns each such practice under `record` and the implementing session writes it:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/practices.py" record --rule "<the practice, as one sentence>" \
  --case "<what it governs here>" --source "<the address>" --root <work-root>
```

The reply carries, where the practices step ran, the files read, each topic with its answer —
stated and where, looked up with its source, or unstated with why — and that the note is kept.
