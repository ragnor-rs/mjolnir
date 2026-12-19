# Day report: the size of the bookkeeping deduction, step 2

### The tooling's own upkeep is not work, and the script removes it

- **It only bites where nothing else was running.** Ritual events stop *anchoring* time rather
  than being subtracted from it, so a save inside real work costs nothing and a save that was the
  only thing holding an evening open stops holding it. The deduction is therefore small — a
  fraction of an hour on a day that has one at all, and on many days nothing. **A zero is a
  normal result.**
- **A bookkeeping turn is capped at `RITUAL_CAP`, fifteen minutes.** Past it the minutes count
  again: saving takes minutes, so a turn running an hour is either real autonomous work or an
  empty room, and the idle cutoff already removes the second.
