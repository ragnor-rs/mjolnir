# Day report: the bookkeeping list, step 2

### The tooling's own upkeep is not work, and the script removes it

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
