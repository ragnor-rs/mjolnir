# File a work item: the item's audience

Contents: writing the governed sections for the triple's audience, the register reading before the
write and on the fetched text, and what the reply carries.

**Who the item's sections are written for is the project's own triple**, where it states one —
[`§ 8 → Who a work item is written for`](../../../config/schema/11-s8-language-register-audience--per-artifact.md#who-a-work-item-is-written-for)
states which sections it governs and which it exempts. Write every governed section in the triple's
register for its audience, whatever register the request arrived in, and keep code, paths and
identifiers for the sections it exempts. Then read the body for what slipped through:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/item_sections.py" register --body-file <the body>
```

- **Exit 0** ⇒ no governed section carries code, a path or an identifier.
- **Exit 1** ⇒ each finding is named with its section, line and text. **Rewrite the section for
  its audience**, or keep a finding the reading misjudged — a product name — and say which in the
  reply.
- **Exit 3** ⇒ no item audience is configured, and the body is written as before; the reply says so.
- **Exit 2** ⇒ the configuration or the body could not be read, which is not a pass.

At the read-back, in § 6:

**Read the register the same way, on the fetched text**: step 4's `item_sections.py register`, run
on the body as the tracker returns it. Each finding is reported with its section, and one that
stands is fixed on the item before the pass ends.

The reply carries the register and audience the triple states, the sections it exempts, and
every finding with what became of it.
