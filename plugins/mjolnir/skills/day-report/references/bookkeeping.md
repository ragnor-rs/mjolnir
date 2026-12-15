# Day report: the tooling's own upkeep, step 2

### The tooling's own upkeep is not work, and the script removes it

**A turn opened by one of the harness commands — saving, clearing, exiting, switching model or
connector, invoking this skill — or by a sign-off that ends a session, is bookkeeping until the
next thing is typed**, and its minutes are out of the total. The list is `BOOKKEEPING` in the
shared script and is **closed**; the header prints what was excluded, and `--keep-ritual` prints
the total without the deduction.

- ⛔ **The loop's own skills are not on that list and must never join it.** Filing, starting,
  finishing and reviewing a work item, and deploying, are the work — not the upkeep around it.
  The two bookkeeping roles are the stated exception: keeping the session's books and restoring
  its context are the upkeep, and the enumeration above is the whole of what counts as work.
- **It only bites where nothing else was running.** Ritual events stop *anchoring* time rather
  than being subtracted from it, so a save inside real work costs nothing and a save that was the
  only thing holding an evening open stops holding it. The deduction is therefore small — a
  fraction of an hour on a day that has one at all, and on many days nothing. **A zero is a
  normal result.**
- **A bookkeeping turn is capped at `RITUAL_CAP`, fifteen minutes.** Past it the minutes count
  again: saving takes minutes, so a turn running an hour is either real autonomous work or an
  empty room, and the idle cutoff already removes the second.
- **A carrier's injected text is what the pattern matches, and it differs by carrier.** A command
  expands into a record carrying its own name in a `<command-name>` tag; a skill injects a
  `Base directory for this skill:` preamble instead, at the path the role is *installed* at —
  which is inside the plugin, not inside the project. **Rename either, or move one, and the
  deduction stops working silently** — the suite beside the script catches that, and it carries
  both forms.
- **Namespacing changes the string**, and the script matches the bare and the `<plugin>:<name>`
  form of every name on its list: one project's own history carries `/mjolnir:save` beside a bare
  `/start`.
- **A command this project used to have is `day_log.ritual_retired`**, because no shared list
  can hold one project's history and a retired name stays matched for as long as it is still in
  the transcripts a day can be backfilled from. **It takes a name, never a pattern** — the
  anchoring stays the script's, which keeps that key from being a route by which this list
  widens.
- ⛔ **Never widen the list to make a day smaller.** It is a closed list of commands that drive
  the tooling plus a closed list of farewells. A pattern that catches one real instruction —
  "save progress and fix the failing test", "commit and open the pull request" — removes a
  working hour and nothing reports it. Run the suite after touching it.
- ⛔ **The deduction is the script's, never yours.** Do not shave the total by hand for a block
  that felt slow, distracted or unproductive, or for work that felt like overhead. Either it is
  one of those commands or it counts. The §1 exclusions leave earlier and by name, before the
  arithmetic starts, and each block they cut is named in the report — that is the only route by
  which a minute the script measured leaves the total.
