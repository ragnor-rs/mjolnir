## The surface a tree is held to, and the guards that went quiet in a configured project

Within a day of the body-sections key landing on the integration branch, a session working a
different item in its own tree could run no guarded command: every call came back with three of
the four guards reporting that the project's configuration could not be read and holding the
command to nothing, and any role that read the configuration exited naming
`body_sections` as a required key. The project had written the key — on the integration branch.

**Two copies of this surface can answer the question.** Measured 2026-10-24:

| | Where it came from | Which commit |
|---|---|---|
| The reader and this surface | the installed plugin's path, which a user-scope install points at the primary checkout | the integration branch |
| The configuration it resolved | the skills root, which § 1 rules is the directory the role ran in | the tree's own branch |

So the newer surface was holding an older configuration to a key the older branch had never heard
of. Through the reader the skew is one-directional: a key a branch *adds* loads against the
installed surface — tested, with an invented top-level key accepted by the reader and reddened only
by the single-source gate on the host — while a key the installed surface newly *requires* refuses
every tree cut before the marker.

**Why the tree's surface wins.** Three rules would each have cleared the measured failure, and they
are not equivalent. The third is the rule —
[`schema.md § 1 → The surface is resolved beside the configuration`](../../plugins/mjolnir/config/schema/04-s1-roots.md#the-surface-is-resolved-beside-the-configuration).

| Candidate | What it does to the measurement | Why not |
|---|---|---|
| Fall back to the primary checkout's configuration where the skills root has none | nothing — the configuration is tracked, so every tree has a copy and the fallback never fires | It also answers a question already ruled: a carrier searching outward acts on another project's facts in a directory that states none |
| Resolve the configuration from the primary checkout always | clears it, the integration branch carrying the key | A branch changing this surface could then never be tested in its own tree, which is how every item that changed it was built. The configuration under work is the tree's |
| Resolve the **surface** from the skills root where it ships one | clears it, and keeps the configuration where § 1 puts it | — |

The configuration is the statement a branch is making, so it stays in the tree; the surface is
what that statement is held to, so the half under work has to be in the tree as well. Resolving
both from the primary checkout and resolving neither are the two symmetric answers, and each
reproduces one direction of the failure.

### The direction the bound above does not state: a new surface read by an old reader

With the surface resolved from the tree, a key a branch adds is held by the **tree's** surface and
read by the **installed** reader — a third combination, and it reproduces the same failure.

Measured in the change that added § 23. The new key's value is a list, and its membership was
written as an alternation beside the key. An alternation marks what a *value* may be; the value of
that key is the whole list — so the installed reader compared the list against the members and
refused the configuration. Four guards then reported the configuration as unreadable and held the
command to nothing — the spend one, the live one, the context one on both of its events, and the
enforcement one — on every call, for as long as the branch stood. The outward guard answers only on
a write leaving the project, so a session making none hears nothing from it: the same silence from
a different cause.

The fix is the surface writing a list's membership as the list, the shape
[`schema.md § 9`](../../plugins/mjolnir/config/schema/12-s9-day-log.md#9-day-log)'s streams and exclusions already
had and which [`schema.md § 23`](../../plugins/mjolnir/config/schema/26-s23-session-bookkeeping--which-thirds-a.md#23-session-bookkeeping--which-thirds-a-project-runs)
states as a rule: a membership written that way is **unread** by a reader older than the key
instead of misread by it, and unread is the direction that fails safe. The reader derives the two
facts apart, and a refusal names which of them is missing.

This does not fix the class. Any rule a new surface states and an older reader performs differently
reproduces it, and nothing compares the two copies: the installed reader's version is not a fact
this repository's gates can see. The remedy that generalises is a habit — a new surface statement
that an older reader will *not* read beats one it will read wrongly.

An adopter carries no second copy of the surface. A project that consumes the plugin has nothing
for the resolution to find, so the installed copy is read — at whatever commit the checkout serving
it stands on, the one state the rule at
[`schema.md § 1 → The surface is resolved beside the configuration`](../../plugins/mjolnir/config/schema/04-s1-roots.md#the-surface-is-resolved-beside-the-configuration)
cannot reach; the last subsection of this section measures that case. For the shipping project's
own primary checkout the two answers coincide, that root and the installed path being one
directory, so the suite's assertion about this repository holds the resolution's *report*.

**Ten shape rules answering a question that was not theirs.** With the surface resolved from the
tree, the measured configuration still would not load: the reader's own type rule for the key
refused its absence, independently of any marker. The division is:

| Question | Whose | Where |
|---|---|---|
| Is the key written at all | the surface's `# required` marker | checked in `validate` before any shape rule runs |
| What a stated value has to be | the shape rule | the reader, per section |

A rule that refuses absence states the marker's fact a second time, and the second statement
outlives the first in one place: a tree whose surface does not mark the key. Ten rules did it —
every list-valued and block-valued required key on this surface. The assertion that found them is
over the marked set, so a key that grows a shape rule is covered the day the surface marks it.

A guard that cannot read a configuration fails closed and says so. But *held to nothing* and *this
project configured nothing* read the same, and three of the four guards produced the first while
the project had written every one of their keys; nothing reported the version skew as a skew. The
rule removes the state **for a tree**, and naming the resolved surface among what a role reports
makes the remaining case visible when it happens —
[`schema.md § 1 → The surface is resolved beside the configuration`](../../plugins/mjolnir/config/schema/04-s1-roots.md#the-surface-is-resolved-beside-the-configuration).
For an adopter the state stands (the subsection below), and the answer a guard sends is where it is
made visible.

### The same failure in an adopter, which no resolution rule reaches

An adopting project carries no surface of its own, so the reader finds nothing in its skills root
and reads the installed copy — at whatever commit the primary checkout serving it stands on. The
change that marked `people.carrier` as `# required` (`e1430aa`) shows the shape:

| | |
|---|---|
| What it updated | every configuration this repository tracks, which is every one its gates can reach |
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

What the guards did with a configuration that does not resolve, before the rule:

| | |
|---|---|
| guards that answered on one `Bash` call | four — the spend one, the live one, the context one, the enforcement one |
| arms that answered again on the same call's completion | one — the context guard's result arm |
| deduplication of any kind | none, in any of them |
| distinct facts those five messages carried | one |

The cost is linear in the guarded calls a session makes, so it charged most the session doing the
most work — against a state the surface creates every time a key is newly marked `# required`, and
calls one line to answer rather than a migration
([`schema § 29`](../../plugins/mjolnir/config/schema/32-s29-the-hosts-run-operations.md#29-the-hosts-run-operations)).
Until that line was written, every project the install reaches heard four messages per shell
command.

The defect was the cadence, not the direction. Failing open is right, and so is carrying the
reader's stop; neither licenses saying it again on the next call. The second defect was four
sentences for one fact: they differed in a prefix and a section citation, the enforcement guard's
carried none, and four messages leave the reader to work out that they add up to every guard
installed. The cadence and the consolidation are therefore one rule — a per-guard claim would have
kept the four sentences and only thinned them
([`schema § 19 → How often a configuration that does not resolve is reported`](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#how-often-a-configuration-that-does-not-resolve-is-reported)).

The rule does not change the state: a project whose configuration the installed surface has just
invalidated still has every call held to nothing until somebody writes the key, and is now told
once instead of four times per command.
