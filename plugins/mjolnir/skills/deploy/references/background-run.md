# Deploy: a run put in the background, step 6

⛔ **Where step 3's resolution carries a `background` block, the command is not run here at all but
started by its one consumer**, which is
[`§ 33 → A run put in the background`](../../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#a-run-put-in-the-background-and-what-is-handed-over-while-it-runs)'s
order performed rather than followed by eye:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_run.py" start --target "<the entry's name>" \
  --choose "<a choice's name>=<a value>" [--grouping-value "<the grouping's own value>"]
```

- ⛔ **The log and the follow command it prints go to the person before anything waits**, as a
  message of their own, so a run the session is about to block on can be followed while it runs.
- **Then the wait, bounded per call**, repeated until the run is no longer running:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_run.py" wait --target "<the entry's name>" --up-to 540
  ```

  Exit 5 is the run still running, and the call is made again rather than read as an outcome.
  ⛔ **Step 7 is not entered until the state is `ended`**, and a `lost` run, ended with no status
  written, holds every advance, every `after` step and the grouping's mark: what it delivered is
  reported **unestablished**, with the log named for a person to read.
- **Exit 1 is a run of this target still in flight from an earlier session**, and that run is waited
  on and read rather than started again; `status` lists every run the store records, which is what a
  session resuming a deploy reads first.
- ⚠️ **A session that ends during the wait leaves the record behind** in the artifact store, and
  that record is the report of the run in flight; the reply says so where the pass ends before the
  run does.
