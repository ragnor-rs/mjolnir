# Start: whether the work is already built, step 3

Read where `built.py decide --point start` exits 0.

- **It exits 0** ⇒ read the code at `<code-root>` against each acceptance bullet of the item, write
  the finding in the form `built.py form` prints, and hand it over:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/built.py" check --file <the finding> --root <code-root>
  ```

  A refusal is fixed and handed over again, never worked around. What comes back says what this
  role does: **proceed** to the claim with the finding in the reply, or **stop** before the claim
  with the finding put to the person. ⛔ **Nothing is closed, reopened or rewritten here.** An item
  whose work is built is the person's to close.
- An auto-picked item that stops here is not skipped to the next candidate. The finding is a
  question about this item, and a pass that fell through would bury it.
