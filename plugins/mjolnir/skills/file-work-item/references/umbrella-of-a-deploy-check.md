# File a work item: the umbrella item of a check and fix of a deploy

Read only where a run of
[`§ 63`](../../../config/schema/70-s63-the-check-and-fix-of-a-deploy.md#the-one-umbrella-item)
entered this role. The request is what `deploy_check.py entries` printed, and the person's start of
that skill is what asks for the filing.

- **One item, and no split.** Section 1's split is not proposed: every defect of the run is fixed
  under this item, whichever deployed item it belongs to.
- **The duplicate search of section 2 is run whole**, over the title and each entry. ⛔ An open item
  that is already the umbrella item of a run on this target is never a second one's reason: it is
  named, and the run is opened again with `--umbrella <that item>`. An open item that records one of
  the defects is related to this one and does not stop it.
- **The grouping, the type, the labels and the relations** are taken as for any item, by the
  sections that state them.
- **The title is the one printed**, since a run in another clone finds the item by it.
- **The body carries one entry for each defect**: what failed, where it was seen, and which item
  and criterion it belongs to, or that it belongs to none. Its acceptance condition carries both
  criteria printed for each entry, the one answered in the tree and the one read on the target.
- **The create carries the run in place of the person's words:**

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --deploy-check <the run> \
    --invoke create_item --argument "<the title>" --argument "<the body>"
  ```

  The other flags section 5 names go beside it. ⛔ It admits one item for one start. A refusal is
  reported to the run, and the item is never created without the flag.
