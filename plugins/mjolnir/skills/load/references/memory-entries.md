# Load: checking each memory entry against the tree, step 8

An entry states the premise it rests on, which makes the check takeable. Hand each back through
the carrier, which reads it — in the entry form, or the shape a store whose admission never ran
holds — and reports what it states, what it **reads as**, and which fields it lacks:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/save.py" recall --file <the entry>
```

Then read the premise against the tree yourself and hand the answer back: `--premise holds`,
`--premise broken`, or the default where nothing checked it. What comes back is the **standing**
[`§ 25 → The standing a recalled fact is reported under`](../../../config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#the-standing-a-recalled-fact-is-reported-under)
states, and the record carries it:

- `stale` is reported as stale, and the fact never restated as current.
- `holds` is refused over an entry stating no premise, and the refusal is the answer: the fact
  comes back unchecked rather than current.
- **`unchecked`** is [`§ 11`](../../../config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)'s
  shape and not a verdict — reported, with what could not be read named.
- What a fact `reads_as` is reported and never improved on: an entry stating no provenance reads as
  `repeated`, not measured.

Under a derived store the admission never ran, so expect entries to come back with provenance and
premise **unstated** — the cost
[`§ 25`](../../../config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#what-a-reader-does-with-a-store-whose-admission-never-ran)
names for that carrier, which step 2's report states once. A given entry's answer is still the one
the command gave for it, never the one the carrier made likely: an entry in the form can sit in
such a store and reads back whole.
