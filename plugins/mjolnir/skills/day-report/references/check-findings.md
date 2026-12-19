# Day report: what the validation prints, step 4

## 4. Validate against every other report

It recomputes every recorded day and **fails** on the ways an entry can be wrong against
its neighbours, plus the one way its hours line can be wrong on its own:

- **`OVERLAP`** — an active block runs through a day boundary, so two entries each measure part
  of it and the same minutes get counted twice.
- **`UNREPORTED`** — a day has measured activity and no report at all. Where a monthly roll-up
  exists, it leaves that day out of the total without saying so.
- **`GRID`** — the hours line is off the grid, where `enforce_grid` is true. That figure was
  written by hand rather than read off the script, so any delta beside it is measured against a
  number the script never produced.

`UNDER` is a warning, not a failure: the §1 exclusions and `--skip-session`/`--skip-chat`
legitimately remove measured time, and the check cannot know what left. **The reply's cut list
is what an `UNDER` is read against**; a delta it does not account for is a real gap. A stated
total *above* measured is normal — meetings account for it, and the check prints the delta so the
meeting can be confirmed to explain all of it. Both comparisons tolerate half a rounding step
first, so the rounding alone can never raise either one.
