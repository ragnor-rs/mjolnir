## What the toolkit installs into a project, and what takes it out

Adoption costs one file a project writes, and a short list of files the toolkit writes; the second
half is this section. A project holding values it may not commit also writes those into a file it
does not track, by [§ 28](31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold). A project that already
states its loop somewhere of its own owes a pass over that as well, which is
[§ What a project already holds](66-what-a-project-already-holds-that-states.md#what-a-project-already-holds-that-states-the-loop-and-what-adopting-it-does-to-that)'s
and is nothing this step performs.

What the procedure needs and cannot express anywhere else is a file in the adopting repository: a
host gate is a workflow file or the host never runs it, and a rail that has to fire on a git
operation is a git hook or git never calls it. So something is written, and nothing written is a
project's to maintain, by the four properties below. Which mechanism a given rail is carried by is
not stated here.

This is procedure and declares no key. Which artifacts a project gets is decided by facets it has
already stated, so there is nothing further to configure. No key turns it off, by the device [§ An
artifact states what is true now](03-the-loop.md#an-artifact-states-what-is-true-now) and
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#whether-the-hosts-verdict-covers-this-change) each use — a project that could switch this
off would be choosing to keep a file the toolkit wrote and no longer knows about:

```yaml
# procedure: install
```

⛔ **The install asks nothing.** The step that interrogates a tracker and a host to *write* a
project's configuration is a different step, and this one waits on no answer from it: every artifact
is wanted or not wanted by facts already stated. The question set grows with this surface, and an
artifact that had to wait for it would wait on every facet added after it.

**The four properties, each held of every artifact:**

| | |
|---|---|
| **Marked** | A generated-by marker at the artifact's head names it and says what takes it out. ⚠️ **At the head and nowhere else is the rule a reader is held to**: a project's own file that merely mentions the marker is still the project's. ⛔ **Nothing in the marker moves between runs** — a date, a version or a commit there would be the record of a pass [§ An artifact states what is true now](03-the-loop.md#an-artifact-states-what-is-true-now) forbids an artifact outright, *and* would defeat the third property below |
| **Removable** | An artifact the toolkit wrote is one the toolkit takes back out, and a project that stops asking for a gate gets the file **removed** rather than orphaned. ⛔ **Both of the things installing wrote come out** — the file and the entry it registered, since an entry naming a run the repository no longer makes misdirects every consumer of the facet. ⛔ **A file carrying no marker is never removed and never written over**, whichever direction the step is running in |
| **Idempotent** | A second run leaves the tree byte-identical — asserted on the bytes and not on what the step reports. ⚠️ **The mode is part of that**, where the artifact's kind has one: a file whose bytes match and whose mode does not is not unchanged |
| **Refusing rather than improvising** | A value absent, a path occupied, a `host.checks` entry the surface cannot state, a host whose definitions are not files, a place that cannot be resolved at all: each is an answer with the thing named, and none leaves a partial install behind. ⛔ **A place that could not be resolved is reported as that** — never as nothing being there, which is [§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)'s rule arriving where a green run would otherwise mean a file left installed in a tree the step could not look at |

⛔ **An artifact whose content needs a value the configuration does not state is not written, and the
step names the value.** It is not written with a default, and it is not written half-rendered. A
value stated empty is not a missing one — an empty list and an explicit absence are a project's
stated facts, so an artifact whose presence turns on such a facet is simply not wanted.

**A project with several code roots is answered root by root, each under its name**, installing and
removing alike, since each is a repository of its own. A root's files go into that root, and its
gates are registered in its own `roots.code.<name>.host.checks`.
⛔ **Nothing of one root is written into another, and no root's answer is lost to another's
refusal:**

| What is met | The answer |
|---|---|
| a root that is no git repository, or a directory inside another one | the root is not looked at, its `path` key is named, and the exit is not a success |
| a root whose `core.hooksPath` is a directory of another root | the hook has no place, and both roots are named |
| a root that states no `checks` list of its own | its gates are not written and that key is named: an entry in the shared list would be read as a run of every root |
| a remove that finds a root's entry in the shared list | the file is taken out, the entry is left and named, and the exit is not a success |
| a file or a place of one root that cannot be read or written | that artifact is named with the reason, and every other answer of the root is kept |
| an end-to-end register whose suite one root holds | the gate goes to that root alone |

Where a generated gate goes, and whether it may join a file that already exists, is
[§ 2](05-s2-code-host.md#a-workflow-whose-jobs-mirror-more-than-one-command)'s. Where its jobs run is
[§ 2 → Where the host's jobs run](05-s2-code-host.md#where-the-hosts-jobs-run): the block is written where the project
states one, and nothing about it is chosen here. A value that block states and the project does not
is the `needs` rule above.

A facet whose check this toolkit ships gets that check as a gate wherever the facet is carried. The
checks are [§ 38](41-s38-the-documents-a-project-holds-to-a.md#38-the-documents-a-project-holds-to-a-checkable-property)'s over the governed
documents and [§ 15](18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded)'s over the register and the change, beside
[§ 20](23-s20-the-sections-a-pull-request-body-must.md#20-the-sections-a-pull-request-body-must-carry)'s over a body. Each is written as three
things: a copy of its carrier with the project's facet rendered into it, the workflow that runs the
copy, and the `host.checks` entry that registers the run. ⛔ **The copy runs with what a checkout
holds and nothing else** — no toolkit, no configuration, no credential — which is why the facet is
rendered in rather than read. The base of the change is read from the event first, which a
pull-request event states. Where none is stated, as on a session's machine, the copy finds it by the
claim carrier's derivation, written into the copy when it is rendered: the base the claim recorded
for the branch, else the remote's default, else, with no remote, the checkout's own branch. The
register's copy refuses where that leaves the change's own head as its base, as it does with no
remote, because no change can be read against itself. § 38's documents are read from the skills
root, so a root above the gate's code root is one no checkout holds, refused as the next paragraph
refuses one. A facet stated absent gets no gate, § 38's stating a `budget` excepted, and a project
that stops carrying one has the gate taken out, file and entry.

⛔ **A facet the repository does not commit is not committed by this step on the project's behalf.**
The gate of § 38 or § 15 is refused, with the reason named and nothing written, where the facet it
would render is withheld: a key under it [§ 28](31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)
routes to the untracked layer, or a configuration file the repository ignores. Written anyway, such
a gate either commits what the project withheld or holds nothing on every run. Ignored and not
untracked: a configuration written and not yet added is one the project can commit. A gate already
standing is left and reported. The body gate of § 20 and the title gate of [§ 2](05-s2-code-host.md#2-code-host) are
not held to this: a project stating nothing new keeps what those two write for it.

An artifact a mechanism will not act on unless it carries a mode is written with it. Git treats a
non-executable hook as absent, so a rail installed without the bit is not installed while the step
reports it written. Where the mechanism is told to look somewhere outside the repository there is
nowhere to write — a hooks path stated for the whole machine is a stop naming it, not a directory to
install into, because the artifact would land outside the project and a copy inside it would never
be called.

Registration is part of installing, not a step after it. A generated gate is a run the host makes,
so it is an entry in [§ 2](05-s2-code-host.md#2-code-host)'s `checks` like every other — written beside the artifact,
and ⛔ **an entry this surface cannot state is refused with the entry named, before anything is
written**. That covers a workflow name the facet already states, which [§ 2](05-s2-code-host.md#2-code-host) refuses
as a key stated twice; this step adds only that an artifact's own standing entry is not a collision
with itself, since a later run writes different content under the same name. The pre-check asks
whether the facet can be stated *as the write would leave it* — the standing entry replaced, not
sitting beside the new one. A `not_locally` the project wrote on the standing entry is carried onto
the new one, and an entry differing in nothing else is not rewritten.

⛔ **The configuration file is edited and never re-rendered**: a project's own comments about its own
facts are part of that file, as is the terminator its lines are written with, and a round trip
through a parser takes every one of them out with nothing reporting the loss.

The edit is read back on two conditions: a file that stops loading is put back, and so is a file
that loads and does not carry the change. A configuration can state a key twice, where the text an
edit went into is not the text the reader resolves; without the second condition the step reports a
clean install while writing another copy of the same entry on every run.

**A project that states no configuration gets nothing written and is told so.** Not the silence
[§ 7](10-s7-carrier.md#a-hook-in-a-project-that-states-no-configuration) rules for a carrier addressed by an event:
this step is invoked by name, and that subsection already makes the answer owed to whoever invokes a
role in a project configuring nothing.
