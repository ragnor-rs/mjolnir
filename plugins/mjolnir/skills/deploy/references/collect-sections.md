# Deploy: collecting what each change owes the target, step 4b

**The reading is the gate's own and is never made by eye**, which is what the collecting mode of
the shipped checker is for: whether a section states work or closes with the project's *nothing*
answer turns on a normalisation — a list marker, a trailing period, the emphasis a body wraps a
line in, its case.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/check_body_sections.py" --collect \
  --body-file <the change's body, as the host holds it> --skills-root <the skills root>
```

- **It is no verdict about the change** and its status is not one: the gate is what holds a body.
  An `unheld` section is a step this role cannot establish either way
  ([`§ 11`](../../../config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)),
  reported as that and never as answered; which bodies read that way is the gate's own list and
  is not copied here.
- **It exits 3 where the project states no section**, which is the stated absence and not a run
  that found nothing.
- **One change at a time, and every change in the batch.** A step is owed by one change.
