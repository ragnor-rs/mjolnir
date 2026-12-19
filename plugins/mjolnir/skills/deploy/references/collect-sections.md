# Deploy: collecting what each change owes the target, step 4b

**Each change's section is collected, one change at a time and every change in the batch**, and
performed where each entry's `when` puts it, by
[`§ 33`](../../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#what-a-change-in-the-batch-owes-this-target-and-where-the-step-falls).
The reading is the gate's own, never made by eye — whether a section states work or closes with the
project's *nothing* answer turns on a normalisation (a list marker, a trailing period, emphasis,
case):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/check_body_sections.py" --collect \
  --body-file <the change's body, as the host holds it> --skills-root <the skills root>
```

- **It is no verdict about the change**, nor is its status: the gate is what holds a body.
- **An `unheld` section is a step this role cannot establish either way**
  ([`§ 11`](../../../config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)),
  reported as that and never as answered.
- **It exits 3 where the project states no section** — the stated absence, not a run that found
  nothing.
