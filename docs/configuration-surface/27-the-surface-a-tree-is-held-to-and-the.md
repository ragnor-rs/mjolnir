## The surface a tree is held to, and the guards that go quiet in a configured project

A key newly marked as required on the integration branch can silence every guard in a tree cut
before it. The tree's own configuration does not carry the key, so each guard that reads a
configuration reports that it could not be read and holds the command to nothing, and any role that
reads it exits naming the required key. The project has written the key — on the integration branch.

**Two copies of this surface can answer the question:**

| | Where it came from | Which commit |
|---|---|---|
| The reader and this surface | the installed plugin's path, which a user-scope install points at the primary checkout | the integration branch |
| The configuration it resolved | the skills root, which § 1 rules is the directory the role ran in | the tree's own branch |

Read that way, the newer surface holds an older configuration to a key the older branch does not
know. Through the reader the skew is one-directional: a key a branch *adds* loads against the
installed surface, an unknown top-level key being accepted by the reader and refused only by the
single-source gate on the host, while a key the installed surface newly *requires* refuses every
tree cut before the marker.

**Why the tree's surface wins.** Three rules look like answers to that failure, and they are not
equivalent. The third is the rule —
[`schema.md § 1 → The surface is resolved beside the configuration`](../../plugins/mjolnir/config/schema/04-s1-roots.md#the-surface-is-resolved-beside-the-configuration).

| Candidate | What it does to the failure | Why not |
|---|---|---|
| Fall back to the primary checkout's configuration where the skills root has none | nothing — the configuration is tracked, so every tree has a copy and the fallback never fires | It also contradicts a rule of the surface: a carrier searching outward acts on another project's facts in a directory that states none |
| Resolve the configuration from the primary checkout always | clears it, the integration branch carrying the key | A branch changing this surface could then never be tested in its own tree. The configuration under work is the tree's |
| Resolve the **surface** from the skills root where it ships one | clears it, and keeps the configuration where § 1 puts it | — |

The configuration is the statement a branch is making, so it stays in the tree; the surface is
what that statement is held to, so the half under work has to be in the tree as well. Resolving
both from the primary checkout and resolving neither are the two symmetric answers, and each
reproduces one direction of the failure.

### The direction the bound above does not state: a new surface read by an old reader

With the surface resolved from the tree, a key a branch adds is held by the **tree's** surface and
read by the **installed** reader — a third combination, and it reproduces the same failure.

A key whose value is a list shows it. An alternation written beside a key marks what a *value* may
be, and the value of such a key is the whole list — so where the list's membership is written as an
alternation, the installed reader compares the list against the members and refuses the
configuration. Every guard that reads one then reports it as unreadable and holds the command to
nothing, on every call, for as long as the branch stands. The outward guard answers only on a write
leaving the project, so a session making none hears nothing from it: the same silence from a
different cause.

The remedy is the surface writing a list's membership as the list, the shape
[`schema.md § 9`](../../plugins/mjolnir/config/schema/12-s9-day-log.md#9-day-log)'s streams and
exclusions have and which
[`schema.md § 23`](../../plugins/mjolnir/config/schema/26-s23-session-bookkeeping--which-thirds-a.md#23-session-bookkeeping--which-thirds-a-project-runs)
states as a rule: a membership written that way is **unread** by a reader older than the key instead
of misread by it, and unread is the direction that fails safe. The reader derives the two facts
apart, and a refusal names which of them is missing.

This does not remove the class. Any rule a new surface states and an older reader performs
differently reproduces it, and nothing compares the two copies: the installed reader's version is
not a fact this repository's gates can see. The remedy that generalises is a habit — a new surface
statement that an older reader will *not* read beats one it will read wrongly.

An adopter carries no second copy of the surface. A project that consumes the plugin has nothing for
the resolution to find, so the installed copy is read — at whatever commit the checkout serving it
stands on, the one state the rule at
[`schema.md § 1 → The surface is resolved beside the configuration`](../../plugins/mjolnir/config/schema/04-s1-roots.md#the-surface-is-resolved-beside-the-configuration)
cannot reach; the subsection on an adopter below states that case. For the shipping project's own
primary checkout the two answers coincide, that root and the installed path being one directory, so
the suite's assertion about this repository holds the resolution's *report*.

**A shape rule does not answer whether a key is written.** With the surface resolved from the tree,
a configuration without the key would still not load if the reader's own type rule for the key
refused its absence, independently of any marker. The division is:

| Question | Whose | Where |
|---|---|---|
| Is the key written at all | the surface's `# required` marker | checked in `validate` before any shape rule runs |
| What a stated value has to be | the shape rule | the reader, per section |

A rule that refuses absence states the marker's fact a second time, and the second statement
outlives the first in one place: a tree whose surface does not mark the key. Every list-valued and
block-valued required key is open to that mistake. The assertion against it is over the marked set,
so a key that grows a shape rule is covered the day the surface marks it.

A guard that cannot read a configuration holds the command to nothing and says so. But *held to
nothing* and *this project configured nothing* read the same, so a guard can produce the first while
the project has written every one of its keys, and nothing reports the version skew as a skew. The
rule removes the state **for a tree**, and naming the resolved surface among what a role reports
makes the remaining case visible when it happens —
[`schema.md § 1 → The surface is resolved beside the configuration`](../../plugins/mjolnir/config/schema/04-s1-roots.md#the-surface-is-resolved-beside-the-configuration).
For an adopter the state stands (the subsection below), and the answer a guard sends is where it is
made visible.

### The same failure in an adopter, which no resolution rule reaches

An adopting project carries no surface of its own, so the reader finds nothing in its skills root
and reads the installed copy — at whatever commit the primary checkout serving it stands on. A
change that marks a key such as `people.carrier` as `# required` has this shape:

| | |
|---|---|
| What it updates | every configuration this repository tracks, which is every one its gates can reach |
| What it invalidates | a configuration outside this repository that does not state the key yet |
| What each one needs | one key: `people.carrier`, which is `none` with its `absent_reason` where the project keeps no map |
| What the window costs | the enforcement gate, `context_guard.reread`, the approval arm, and every role that routes through the reader; where a deny list is empty, that arm holds nothing either way |

No install step runs and no session is restarted: the surface those files are held to moves under
them. There is no second copy to prefer, so a project that consumes the surface is always held to
the commit the install serves
([`schema.md § 1 → The surface is resolved beside the configuration`](../../plugins/mjolnir/config/schema/04-s1-roots.md#the-surface-is-resolved-beside-the-configuration)).
A session can edit such a file and never be told that it no longer resolves.

A guard's answer that names no key hides what the reader it called knows. A guard's answer therefore
carries the reader's own stop
([`schema.md § 19`](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without)),
the only half a check here can hold: the configurations are files no check in this repository can
open.

The stop is the reader's first refusal, not a diagnosis. A configuration with more than one fault
answers with whichever `validate` reached first — a stub stating `roots` as a list answers about a
required key nobody wrote — so the answer carries it as the reader's stop, not as the repair. It is
also cut, because the reader's refusals interpolate the project's own stated value, and one long
mistyped scalar would answer with the whole of itself.

### How loud an unresolved configuration is, and the two defects it hides

Without a rule on cadence, a configuration that does not resolve is reported this often:

| | |
|---|---|
| guards that answer on one `Bash` call | every one that reads the configuration — the spend one, the live one, the context one and the enforcement one among them |
| arms that answer again on the same call's completion | the context guard's result arm |
| deduplication of any kind | none, in any of them |
| distinct facts those messages carry | one |

The cost is linear in the guarded calls a session makes, so it charges most the session doing the
most work — against a state the surface creates every time a key is newly marked `# required`, and
whose answer is one line rather than a migration
([`schema § 29`](../../plugins/mjolnir/config/schema/32-s29-the-hosts-run-operations.md#29-the-hosts-run-operations)).
Until that line is written, every project the install reaches would hear a message from each guard
on every shell command.

The first defect is the cadence, not the direction. Failing open is right, and so is carrying the
reader's stop; neither licenses saying it again on the next call. The second defect is a sentence
per guard for one fact: messages that differ in a prefix or a section citation leave the reader to
work out that they add up to every guard installed. The cadence and the consolidation are therefore
one rule — a claim per guard would keep every sentence and only thin them
([`schema § 19 → How often a configuration that does not resolve is reported`](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#how-often-a-configuration-that-does-not-resolve-is-reported)).

The rule does not change the state: a project whose configuration the installed surface has just
invalidated still has every call held to nothing until somebody writes the key, and is told so once
rather than on every command.
