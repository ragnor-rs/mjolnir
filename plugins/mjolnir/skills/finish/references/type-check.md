# Finish: a `type_check` check, step 7

- **A `type_check` check is answered out of each checker's verdict**, by
  [`§ 54`](../../../config/schema/57-s54-the-static-type-check-the-code-mjolnir.md#54-the-static-type-check-the-code-mjolnir-runs-is-held-to), which
  states who answers each entry. One command reads which entries a host run answers and runs the
  rest at the tree:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/type_check.py" run --root <work-root> \
    --base <the ref the change merges into>
  ```

  Where the project states a baseline, the answer is
  [the ratchet's](../../../config/schema/57-s54-the-static-type-check-the-code-mjolnir.md#the-baseline-and-the-ratchet-that-holds-it), and its
  `baseline` block names each file added, kept after it passes, or failing unbaselined.
  Exit 0 answers the check. Exit 4 means nothing run here is red and each check under `host`
  still answers an entry: the check is answered once step 6 has read every one of them green by its
  name, and not before. Exit 1 means a checker is red or could not run, and ⛔ **the check is
  unanswered either way**: the change does not read as done, and the reply carries the checker's own
  output.
