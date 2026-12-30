# Accept: an item read inside a check and fix of a deploy

Read only where the run of
[`§ 63`](../../../config/schema/70-s63-the-check-and-fix-of-a-deploy.md#63-the-check-and-fix-of-a-deploy-repeated-until-no-defect-is-left)
entered this role on one item of its round. The item and the target are the run's, so neither is
asked for.

**What stays as it is.** Every reading, its bucket, its environment, its instrument and its date.
This role still writes no status, fixes nothing it finds, files nothing and launches no tier.

**What changes inside a run:**

- **Every criterion read on the target or elsewhere carries a `verdict`**, `pass` or `fail`, in the
  readings file step 6 hands to `verify.py record`. It says whether the reading meets the criterion,
  and never whether the item is accepted. ⛔ One this role cannot tell is no `pass`: it is reported as
  a criterion nobody can answer, naming whose it is to supply.
- **What `verify.py record` printed is written to a file and handed to the run**, beside the comment
  step 6 writes:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_check.py" --root <skills-root> reading --run <the run> \
    --item <the item> --record <that file>
  ```

  An item that states no criteria is handed over with `--no-criteria`, and one that could not be
  read with `--unread "<why>"`.
- ⛔ **No step back is asked for in step 8.** A failed item keeps its status, and the run holds it on
  the failed criterion and names the umbrella item on it.
- **A residue line is a defect of no item**, which the run takes from the record. This role files
  none, as ever.
- **The person's verdict is not asked for here.** The run lists every item that waits for it once,
  at its end. ⛔ A criterion only a person can judge is still handed to them in the pass, by step 7,
  and what they say is recorded as its reading.
- **No reply is written for one item.** The run's own reply carries the readings.
