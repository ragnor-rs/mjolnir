# Start: whether the work is already built, step 3

- **It exits 0** ⇒ read the code at `<code-root>` against each acceptance bullet of the item, write
  the finding in the form `built.py form` prints, and hand it over:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/built.py" check --file <the finding> --root <code-root>
  ```

  A refusal is fixed and handed over again, never worked around. What comes back says what this
  role does: **proceed** to the claim with the finding in the reply, or **stop** before the claim
  with the finding put to the person, alone and with the header `Built: go?`, by
  [`§ The loop`](../../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest).
  ⛔ **Nothing is closed, reopened or rewritten here.** An item
  whose work is built is the person's to close.
- **Before a bullet is given `read_on`**, read
  [`§ 42 → The finding`](../../../config/schema/45-s42-whether-the-work-is-already-built-and.md#the-finding-and-what-it-has-to-carry),
  which says which bullets take it. ⛔ The reply names every bullet the answer lists under
  `unread`, with where it will be read where it has a place, whatever this role does next.
- An auto-picked item that stops here is not skipped to the next candidate. The finding is a
  question about this item, and a pass that fell through would bury it.
