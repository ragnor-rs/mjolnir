# Day report: what the validation prints, step 4

## 4. Validate against every other report

Two of `read_hours`' answers are about the store rather than about a day, and they are not one:
the days inside the period it could not read, and whatever the store holds that it could not place
in a day at all. Only the first says anything about the period asked for. Each is reported, never
counted as zero hours. A store that could not be reached is never an empty period, which reads
exactly like a period nobody worked.

The check **fails** on the ways an entry can be wrong against its neighbours, plus the one way its
hours line can be wrong on its own:

- **`OVERLAP`** — an active block runs through a day boundary, so two entries each measure part
  of it and the same minutes get counted twice. Recording the entry cannot clear it: the hours
  belong to two days, and it is resolved by changing the entry, never by re-running the script.
- **`UNREPORTED`** — a day has measured activity and no report at all. Where a monthly roll-up
  exists, it leaves that day out of the total without saying so.
- **`GRID`** — the hours line is off the grid, where `enforce_grid` is true. That figure was
  written by hand rather than read off the script, so any delta beside it is measured against a
  number the script never produced. **`enforce_grid` is separate from `round_to`**: the check
  prints the figure the entry should have carried, and a project stating finer figures sets it
  false, asserting no grid.

`UNDER` is a warning, not a failure: the §1 exclusions and `--skip-session`/`--skip-chat`
legitimately remove measured time, and the check cannot know what left. **The reply's cut list
is what an `UNDER` is read against**; a delta it does not account for is a real gap. A stated
total *above* measured is normal — meetings account for it, and the check prints the delta so the
meeting can be confirmed to explain all of it. Both comparisons tolerate half a rounding step
first, so the rounding alone can never raise either one.
