## The filing role's two readings, and the reply held to carry both

`plugins/mjolnir/scripts/file_window.py --self-test` runs in the `Filing window` workflow, with no
credential and no network. The rule is the filing role's own, in its duplicate check.

What the suite holds: a reading's count and highest over every identifier shape a tracker answers
with; a failed search kept apart from an absent one; a move seen where the count and the highest
both stand still; a reply refused where either reading is missing, the two are reversed, one is
written twice, or a second item has only its first; and that the role names each of the three
commands, so the carrier cannot go uncalled.

### What it deliberately does not hold

- **That a role ran the check on its reply.** The role is told to and nothing fires it.
- **That a line was printed by a comparison rather than typed.** The check reads the reply's own
  text.
- **That the create followed the second reading immediately.** Nothing sees the gap between them.
