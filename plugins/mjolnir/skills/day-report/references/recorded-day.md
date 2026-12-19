# Day report: a day already recorded, or a redo, the opening

- **`replace_day` for a day the read says is recorded.** A day asked for twice as an append is
  two entries claiming the same hours, and the cross-day validation of §4 reports that as a
  doubled total. Where `read_day` is unavailable its fallback says a duplicate could not be ruled
  out — say that, rather than reporting the day as recorded once.
- **A redo is a `replace_day`, never an edit.** An entry that is rebuilt is rebuilt whole, and an
  edit leaves whatever the redo did not think to touch. Where that capability is absent the entry
  already there stands and the new one is reported — never patched.
