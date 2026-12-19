# Deploy: each check's figures, step 7

**Each check's figures are the carrier's to read.** The outcomes read so far are handed over and
come back with every figure — its value, or why it is unread — and the outcomes to hand on, a bound
having lowered one where
[`§ 33 → A check's figures`](../../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#a-checks-figures-and-the-bound-that-lets-one-decide-anything)
says so. `--advance-for` takes the outcomes that came back, never the ones handed in:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/figures.py" \
  --target "<the target>" --reading "<check>=<outcome>" --reading "<check>=<outcome>" \
  [--grouping-value "<the grouping's own value>"]
```

**Step 10's reply reports every check's figures**, as `figures.py` returned them — each value
beside its check's outcome, each unread one with why, which carry a bound, and every outcome a
bound lowered.
