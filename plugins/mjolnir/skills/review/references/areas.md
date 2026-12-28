# Review: the areas of a change, steps 4b, 5 and 9

Read where `config.py --facets critic_areas` prints `by_change`
([`§ 45`](../../../config/schema/48-s45-the-critic-and-the-reader-that-judges.md#the-areas-several-critics-answer-for)
states the areas, when a change needs each and what every critic still reads).

**Before the critics are dispatched**, with the base and the head the host reports and the number of
critics [`diff.md`](diff.md) or [`radius.md`](radius.md) gave:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/critic.py" areas --base <the base's ref> --head <the change's head> \
  --critics <that number> [--add <area>="<why>"]… --root <work-root> --skills-root <skills-root>
```

The paths do not show everything, so read the diff and the result `product_documents.py read` prints,
and add with `--add`:

| What is seen | What is added |
|---|---|
| a document that describes what changed, though the change touches none | `texts` |
| code that pays, publishes, deletes or changes who may do what | `harm` |
| code moved from one file to another | `structure` |

- **Each entry under `critics` is one critic.** Its `brief_line` goes into that critic's brief as
  printed, on a line of its own, and nothing else in the briefs differs. Every brief also carries
  the table of `§ 45` as `surface.py` prints it, and the classes of [`diff.md`](diff.md) with
  their `Area:` markers.
- The format handed over is the one `critic.py form --with-areas` prints, so the report states its
  areas. A report that states none covers none, and one stating areas its brief did not give is not
  handed to `covered` below. ⛔ The role never writes the areas in.
- **The reply carries `reply_line` as printed**: each area read, and each left out with the reason.

**Before this review ends, and after the last push of a fix**, with every report of this change and
the same `--add`s, together with any the fix calls for:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/critic.py" covered --base <the base's ref> --head <the change's head> \
  --file <a report>… [--add <area>="<why>"]… --root <work-root> --skills-root <skills-root>
```

- **Exit 0** ⇒ every area the change needs has a report. The `brief_line` printed then names every
  needed area, for a critic [`radius.md`](radius.md) still owes.
- **Exit 1** ⇒ ⛔ the review does not end. `missing` names the areas. A critic
  [`radius.md`](radius.md) still owes takes them; where it owes none, one critic is dispatched at
  the new head with the `brief_line` printed. Its findings are reproduced, counted and fixed as
  the first ones were, and the command is run again. Where no critic can be dispatched, the depth
  `quick`, this pass stops there and the reply names the areas. An answer of `refused` alone is a
  wrong `--add`: correct it and run the command again.
- **Exit 2** ⇒ the reading was not taken: a stop that names what could not be read, never an area
  taken as read.
