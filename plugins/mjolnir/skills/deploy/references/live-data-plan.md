# Deploy: the live data step's plan, step 3

**Where the entry carries a live data step, its own plan is taken here** — read-only, by
§ 35's own carrier, because establishing what is about to be invoked reaches those commands as it
reaches the entry's:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/live_data.py" plan --target "<the entry's name>" \
  --choose "<a choice's name>=<a value>" [--grouping-value "<the grouping's own value>"]
```

`--choose` is exactly what step 3 was handed for the reader, and every call to the carrier in
step 5a takes the same flags: a step whose side is a choice is resolved by them, and a reading
taken under one selection licenses no write handed another
([`§ 35`](../../../config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#a-side-chosen-for-one-run-and-the-go-that-names-it)).

It runs none of them. It exits 3 where this target writes no live data, the ordinary case: the
deploy is what § 33 states, step 5a does not run, and the reply says the target states no step,
not that the step found nothing to do. A step the configuration could not be read for is a
**stop before the go**, named with the key. A plan coming back is what step 5a reads.
