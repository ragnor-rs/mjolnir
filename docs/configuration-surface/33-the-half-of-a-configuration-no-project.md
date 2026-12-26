## The half of a configuration no project could commit

The payoff of a configuration file is that it is **committed**: a day-log procedure stated there is
one shared, reviewable statement. Some of its values cannot be committed — the address of a private
archive on the machine the log is kept on, or names an organisation does not want in a repository;
the reasons are in [the decision record](../divergences-and-rulings.md). A project that git-ignores the
whole file for the sake of those values loses the review of everything else.

The end state — *only the chat patterns, calendars and exclusions local* — had no mechanism behind
it, and
[`schema.md § 28`](../../plugins/mjolnir/config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)
is now that mechanism, including why a tracked file carrying those values would invert the payoff.

### Three shapes, and why the one that shipped is neither of the first two

**Declaring the whole configuration private** un-reviews the procedure to protect the values, the
opposite of what the migration was for.

**An overlay file merged over the tracked one** fails on a *missing* overlay. With no list of what
the overlay supplies, an absent layer is indistinguishable from an empty one: a day log then quietly
measures no chats, under-reports the day and reports success. And an overlay free to supply any key
is the first shape arriving one key at a time — nothing stops `host.checks` or a readiness list
moving out of review.

**A pointer per private facet**, as
[the role-to-person map](32-the-role-to-person-map-and-why-it-is-a.md#the-role-to-person-map-and-why-it-is-a-pointer) has, fails the other way: several
keys carry the class in § 9 alone, so each would need its own carrier, its own path and its own
absent case — one fact stated once per key, and a project moving a further value out would be a
surface change rather than a line in a list.

What shipped is the overlay with both of the pointer form's disciplines — the project names the
keys, and the surface marks which keys may be named
([`schema.md § 28`](../../plugins/mjolnir/config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)).
Without the list a missing layer is silent; without the marks the list is the first shape again.

### What was measured while the facet was built

Three ordering and shape rules of
[`schema.md § 28`](../../plugins/mjolnir/config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)
rest on these measurements:

- **Requiredness against the list.** Enforcing requiredness before reading the list refused the
  migrated example outright, on the archive address it had legitimately moved out.
- **Presence against value.** A gate that asked whether the private file *carried* a listed key
  passed a layer holding it with null under it, and the day log then counted every committer as the
  log's owner. The two halves now read one test, on the value.
- **A block read.** `day_log.evidence` answered with the tracked file's shape — six keys resolved to
  nothing, no stop — while the leaf reads every consumer makes were correct; the report path had
  been defended by hand and the accessor path was not looked at.

The direction not closed
([`schema.md § 28`](../../plugins/mjolnir/config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)):
a reader older than a mark reads the tracked file alone, and that splits by requiredness. A reader
one commit behind **refused** the migrated example — *is empty*, against the conditional marker on
`day_log.evidence.chat.path` — the archive address being a key it requires and the list being
something it cannot see. So a listed key carrying a requiredness marker fails loudly there (§ 1's
obligation from the other side), and only a key carrying neither resolves absent and measures a day
from nothing. What closes that half is the plugin and the surface travelling together; the day-log
role holds the part that lands in a day, refusing a `chat` stream whose patterns resolve to nothing.
