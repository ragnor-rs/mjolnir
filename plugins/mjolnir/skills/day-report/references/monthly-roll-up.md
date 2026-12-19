# Day report: the monthly roll-up, step 6

## 6. The monthly roll-up

Where the project rolls up, one month's stated hours summed:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/day_log.py" --month YYYY-MM
```

It prints every day's stated hours, the sum, and every day in the month with measured activity
and no report. **Fix those before using the total.**

**Why the dailies exist:** hours are only knowable on the day. A month later the evidence is all
still on disk, but the memory needed to read it — which session was product work, which block was
a meeting, what the commits were actually for — is gone. So each day is measured once, while it
can be. A month with holes in it is wrong in one direction only, too small, which is why §4 and
this section both fail loudly instead of shrugging: a missing daily does not make the month look
wrong, it makes it look smaller, which is the failure nobody notices.

A grid coarser than the measurement moves every entry by up to half a step, and the errors do not
cancel. A roll-up therefore reads a little off the measured sum; that is the price of the grid,
not a fault to chase. What it must never absorb is a missing day or a §1 cut — those are much
larger and stay visible.
