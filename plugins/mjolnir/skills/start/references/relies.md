# Start: what an item is done through, step 3

The rule is
[`§ 3 → What a blocked item needs`](../../../config/schema/06-s3-tracker-port.md#what-a-blocked-item-needs-read-before-its-blocker-is-related-and-before-it-starts).

Look for each thing in the code at `<code-root>`, write the reading in the form `covers.py form`
prints under `relies`, and hand it over:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/covers.py" relies --file <the reading>
```

- **It exits 0** ⇒ everything is there, or the item builds it. On to the next step.
- **It exits 1** ⇒ `refused` names what to fix. Fix it and run it again.
- **It exits 2** ⇒ the item or the reading could not be read. The reply reports the step as
  unanswered.
- **It exits 5** ⇒ something is missing, or could not be established. Put `question` through the
  question tool exactly as printed, before the claim and alone, its header "Missing: go?", by
  [`§ The loop`](../../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest).
  Then run it again: it reads the answer. ⛔ `Leave the item` ends this start, with nothing claimed.
  `Take it as it stands` goes on to the claim, and the reply carries the finding.

⛔ An auto-picked item that stops here is not skipped for the next candidate: the finding is a
question about this item. A run with no person claims nothing, and its report names the item and
what is missing.
