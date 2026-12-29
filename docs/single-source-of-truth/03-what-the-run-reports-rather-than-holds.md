## What the run reports rather than holds

Two things are printed with no verdict attached, because **a citation costs the whole document it
points into**: a role settling one sentence against the schema pays for every line of it.

- **A per-file footprint** — lines, characters and ⛔/⚠️ markers, for every file the checks
  already walk, so a role that doubles in size shows in the build log. Check 7 stops the report
  shrinking in silence: a file the checks read and the footprint skips is a cost reported by
  nothing. The marker count is of the emoji form anywhere in the file, code spans included, and
  the advisory marker **without** its variation selector is not counted — a bare codepoint is a
  script's output quoted, not a directive.
- **A count of coarse citations** — every citation naming a section that states something itself
  *and* has subsections, grouped by section with the documents that cite it. Check 6 holds the
  decidable end of this and nothing holds the rest.

⛔ **Neither carries a threshold in this script** — the local half of
[`schema § 11`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#11-session-context), whose statement that the
window degrades before it fills carries no number either. A budget is a judgement, and a judgement
hardcoded in a check is the copy
[the next section](04-the-check-must-not-become-one-more-copy-of.md#the-check-must-not-become-one-more-copy-of-the-principles) rules out.

A threshold on the **window** is a key, because a hook can read it as it fills: every transcript
record carries its request's usage, and the number lives in a project's configuration ([`schema §
11`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#the-window-a-session-spends-read-while-it-fills)).
A budget on **files** is not that threshold. Every size is readable from the tree, and the number
lives once, in a project's configuration rather than in the check, so the documents facet holds it
where a project states one ([`schema §
38`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#a-documents-size-held-against-a-budget-the-configuration-states)).
Printing alone does not stop the growth it shows; what the window's own threshold is read against is
in
[`configuration-surface.md`](../configuration-surface/18-the-window-is-a-resource-the-loop-spends.md#the-threshold-the-window-is-read-against).

A third report of the same kind is printed by the documents run rather than by this gate: every
run of words two governed documents carry verbatim, at a length the configuration states
([`schema § 38`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#a-run-of-words-two-documents-share-reported-and-never-held)).
It holds nothing for the reason [the granularity check](05-what-it-deliberately-does-not-check.md#what-it-deliberately-does-not-check) leaves fidelity alone: whether a
shared sentence is a rule copied away from its statement, a stock phrase or a citation's own
wording is a reading, and a verdict on it would be the quoting kind.

### What the granularity check deliberately does not hold

**Which subsection states the fact.** That is the *quoting* kind, so the verdict is confined to
the one case needing no reading: a section with no text of its own cannot be where any fact is.
That verdict reaches `##` sections only: a cited `###` whose whole content is in `####`
subsections passes. The surface carries no such subsection, so the limit is latent. Every other
coarse citation is counted and left standing; reddening on all of them would make a legitimate
section-wide citation unwritable and ask for a hand pass the gate could not check.
Repointing one is a reader's judgement, as fidelity is.
