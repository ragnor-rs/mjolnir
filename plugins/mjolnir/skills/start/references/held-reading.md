# Start: an item held for a figure its landed change has to move, step 2

Taken before the gate and before any claim: the item's change landed, and the item is open because a
criterion is unread or read failing
([`§ 41`](../../../config/schema/44-s41-what-a-deployed-item-is-judged-against.md#a-criterion-only-a-deploy-target-can-answer-and-what-holds-it-past-the-merge)).

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/held.py" read --item <the item>
```

- **Exit 3** ⇒ nothing is held. The item is taken as any other, from step 3.
- **Exit 1** ⇒ the hold is unread. An auto-picked item is passed over and named so; a named one is
  a stop.
- **Exit 0** ⇒ every held criterion reads passing. The item is taken as any other.
- **Exit 4** ⇒ `unread` lists what is left. Each row is handled by its `target`:
  - a **deploy target** ⇒ the accepting role's, and never read here;
  - **`sessions`** ⇒ this role's, below.

**Whether the change landed is read first**, off the host:
`gh pr list --state merged --head <the item's claim branch> --json number,mergedAt`. None merged ⇒
the hold was written and the change has not landed: nothing is read, and the item goes on to step 3
and to the claim.

**Then whether the figure was already read**, off `readings`, which lists each criterion's in order.
⛔ A criterion whose latest reading is `fail`, with no change of the item merged after the end of the
range that reading names, is not read again: the figure did not move, and a longer range is the same
change read until it turns. The item goes on to step 3 and the claim, the work left being what makes
the figure move.

**The after reading**, by
[`§ 11`](../../../config/schema/14-s11-session-context.md#a-token-item-is-held-until-its-after-figure-is-read).
Its range opens at `mergedAt`, or at the later time the installed copy those sessions ran took the
change, and that time is fixed before the first figure is read. Where the item landed more than
once, it opens at the latest landing. Run it once for each project the criterion's before reading
covered, with the number of sessions the criterion asks for:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/session_figures.py" read --root <the project's checkout> \
  --since <the fixed time> --at-least <the number of sessions>
```

| what came back | what this role does |
|---|---|
| exit 0 | the figure is judged |
| exit 4 | the figure is judged, with the number of transcripts not read said beside it, never counted as zero |
| exit 3 | too few sessions yet: no reading is recorded and nothing is claimed. An auto-picked item is passed over for the next candidate, and the reply says how many sessions there are and how many are needed; a named one ends the pass with the same two numbers |
| exit 1, 2 or 5, or a project whose transcripts are not on this machine | that project is unread and the criterion stays held, named in the reply |

**Then the reading is recorded once**, over every project the criterion covers:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/held.py" reading --item <the item> --id <the criterion's id> \
  --verdict <pass or fail> --reading "<the reading>" --by "the starting role"
```

The reading's text gives the figure the criterion names, by that name: its before value, its after
value in each project, and the after `summary` line, which carries the range and the counts.

- **`pass`** only where the figure moved the stated way in every project read, and by the amount
  where one is stated. The last pass closes the item where open and closed are its tracker's only
  record, so nothing is claimed: an auto-picked start goes to the next candidate, and a named one
  ends with the reading.
- **`fail`** where it is unchanged or moved the wrong way in any one of them. The item goes on to
  step 3 and the claim: the work left is what makes the figure move, under this item. Where the
  tracker keeps a status, it is stepped back first, by
  [`§ 41`](../../../config/schema/44-s41-what-a-deployed-item-is-judged-against.md#what-a-failing-criterion-does-and-the-step-this-facet-does-not-invent).

⛔ On an item in Mjolnir's own tracker the reading is taken over Mjolnir's own checkout alone, and
says nothing of another project, by
[`§ 14`](../../../config/schema/17-s14-what-a-role-holds-and-what-may-cross-the.md#no-figure-and-no-description-of-another-project-leaves-its-machine).
