# Deploy: the target's own steps after its verification, step 7

- **Then the target's own steps after its verification**, where the entry states
  `after_verified` — planned by the carrier and never composed here, over the same outcomes
  handed to `--advance-for`, the run's choices and the commit the deploy serves:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --after-verified-for "<the target>" \
    --reading "<check>=<outcome>" --choose "<name>=<value>" --deployed-commit "<the commit>" \
    [--grouping-value "<the grouping's own value>"]
  ```

  Where it reports the verification not clean, no step runs, and the reply names the checks
  that held it. Otherwise each step runs **in the order it printed**, the command it printed run
  whole where it printed: `procedure` runs it, and `human` hands the printed command to the
  person running this and asks whether it was done. The first step that is not `done` stops
  the sequence; then every outcome read is handed back with `--step "<name>=<outcome>"` added to
  the same call, and what it reports left standing goes in the reply. What those steps are, their
  outcomes, and why a failed one is not a failed deploy are
  [`§ 33`](../../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#what-runs-after-a-verified-deploy-and-what-a-failed-step-leaves-standing)'s
  and are not restated here.

**Step 10's reply reports every step the target runs after its verification** — its name, who
performed it, and its outcome, or that it did not run and why: the verification not clean, or an
earlier step that stopped the sequence. A step that failed is reported with what it left standing
and never as a failed deploy.
