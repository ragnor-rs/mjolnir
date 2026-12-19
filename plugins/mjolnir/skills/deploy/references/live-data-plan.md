# Deploy: the live data step's plan, step 3

**The plan is taken here** — read-only, by § 35's own carrier, since what is about to be invoked
includes those commands:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/live_data.py" plan --target "<the entry's name>" \
  --choose "<a choice's name>=<a value>" [--grouping-value "<the grouping's own value>"]
```

It runs none of them. Exit 3 is a target writing no live data: step 5a does not run, and the reply
says the target states no step, not that it found nothing to do. A step whose configuration could
not be read is a **stop before the go**, named with the key. A plan coming back is what step 5a
reads.
