## What a role is keyed on, and what a status needs

### A role's carrier is an axis beside its name

A role can be carried as a skill or as a slash command. An inventory that sweeps the skill
directories alone misses every role carried as a command, so a project is declared migrated with
those roles still local. That is what
[`schema.md § 7`](../../plugins/mjolnir/config/schema/10-s7-carrier.md#7-carrier) is for.

This also bites inside a skill. A command expands into a transcript record carrying its own title; a
skill injects a preamble naming its directory. Anything matching on those strings breaks silently
when a role's carrier changes, which is why the day log's test file asserts both directions.

### A carrier of the project's own, reached by route rather than carried

A project can have a design skill of its own that its design items go to, rather than through the
loop's implementing leg. Three designs are possible:

- a map from a label or type to a carrier the project names;
- an exemption through [`schema.md § 30`](../../plugins/mjolnir/config/schema/33-s30-the-changes-that-do-not-go-through-the.md#30-the-changes-that-do-not-go-through-the-loop);
- leaving the hand-over to the person.

The map is the one the surface carries. § 30 classifies a change by the paths it touches, so it has
no reading of an item before any path exists. Leaving it to the person makes every such item start
the wrong leg first.

The map does not contradict [`schema.md § 36`](../../plugins/mjolnir/config/schema/39-s36-a-skill-that-is-no-leg-of-the-loop-and.md#36-a-skill-that-is-no-leg-of-the-loop-and-why-none-is-carried-here),
because what it configures is which carrier a leg the loop already has is entered through, and
the toolkit still ships no such carrier.

### Name and role diverge in both directions

One role under several names is the expected direction: a bookkeeping, deployment or filing role is
named differently from one project to the next.

The reverse also happens, and a name-keyed merge produces nonsense on it:

- **One name, unrelated roles.** A name such as `deliverables` can carry a prose session summary for
  a non-technical reader, an invoice line-item file with an hourly rate conversion, or a monthly
  report that distributes a total of hours it is *given* across the changes shipped that month. Same
  directory name, different output, different trigger, different reader, no shared procedure. Each
  can also be carried as a command or as a skill, so reconciling against one carrier alone leaves
  the other local in a project declared migrated. A name-keyed merge of this entry is wrong however
  many copies there are. The roles are named apart in
  [`schema.md § The loop`](../../plugins/mjolnir/config/schema/03-the-loop.md#the-loop), and what the
  one basename does to the readiness check — which cannot answer for it and says so — is the
  `ambiguous:` entry in that check's own vocabulary.
- **One name, a subset role.** A bookkeeping carrier can be the *commit part* of the role with the
  board and memory parts absent. Counting such a copy as a full one overstates adoption; counting it
  as unrelated loses that project's commit behaviour. [The section on that
  role](28-the-bookkeeping-role-and-the-two-keys-it.md#the-bookkeeping-role-and-the-two-keys-it-needs) names the parts.

So the inventory key is *(role, carrier)*, established by reading the body, and a merge must be able
to say "this copy implements part of that role".

### A status needs a writer, not only a role

The obvious design proposes a roles map — indirecting the procedure away from a project's status
words. A role is not enough: a bookkeeping procedure also has to know **which states it may not set,
and who does set them.**

The writers a status can have: an automation off a merge; a deploy only; the person who ordered the
work; a mechanical path-based sweep where no judgement is needed; and the procedure itself, which
owns only the initial state and the in-flight one.

Hence `(name, role, writer)` and the refusal in
[`schema.md § 4.2`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer).
That design turns what reads as contradictory bookkeeping rules into correct configurations of one
mechanism. The strictest is a tracker credential that is a person's own account, where every write
reads as that person speaking, which is where `writer: never` comes from.

Vocabularies differ in **length and meaning**, not merely wording: one has three states, another has
eight, with a state between review and completion that the shorter one does not have.
