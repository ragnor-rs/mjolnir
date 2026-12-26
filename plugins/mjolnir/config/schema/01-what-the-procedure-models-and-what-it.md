## What the procedure models, and what it only names and calls

**This surface states every fact a role reads to decide what to do next, and stops there.** A fact
only a project's own command or script reads is not on it, and a configured command or a configured
path is how a role reaches such a fact without learning it. This section states where the surface
ends and is not a facet of it: it declares no key, refuses no configuration, and makes no file
invalid or incomplete.

**The test for a candidate key: does any role read it to decide what to do next?** A value a role
reads is surface and is declared in one of the numbered sections below. A value only the project's
own script reads is not — however load-bearing it is to that project, and however many projects
have one of their own.

A fact a role reads and this surface does not state is a **gap**, and a gap is written down here by
name. None is open: a workflow running more than one mirrored command is
[§ 2](05-s2-code-host.md#a-workflow-whose-jobs-mirror-more-than-one-command)'s `jobs` form, and the conditions under
which a local verdict counts are
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts). A fact nothing but the
project's own command reads is **not** a gap and no key is owed for it: filing one item per local
command grows the surface in the one direction this boundary exists to prevent.

**What configuration carries is a command the procedure runs or a path it names, and the procedure
learns nothing about either.** It detects no manifest, infers no package manager, owns no build,
and knows nothing of what produced a verdict. What it reads back is an exit status and whatever
output form the section asking for the command states — a form a project writes *to*, so that
nothing here has to read a runner's own report. Each such form is stated at the key that asks for
it and never generally,
[§ 16](19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran) and
[§ 12](15-s12-ordering.md#12-ordering) each stating one.

**A command is stated whole, and the procedure supplies no part of it.** An interpreter a role
prefixes is a guess about the language a configured script is written in, wrong the first time a
project writes one in another language. `day_log.script` ([§ 9](12-s9-day-log.md#9-day-log)), once a path a role
prefixed, is retired and refused there. What remains path-shaped on this surface is
`branch_model.mechanics` ([§ 10](13-s10-branch-model.md#10-branch-model)), whose own form that section states.

A fact that is only ever one project's reaches a role through that project's own command, script or
hook, never through a key: a host, a service, a port, a credential, a container name, a resource
limit. What this surface holds about such a thing is the shape a role needs and nothing of what the
thing is — `exclusive_resources` ([§ 10](13-s10-branch-model.md#10-branch-model)) names what is held, how many may be held, what holds a
place and which command says whether there is room for one more, while what happens on contention is
the enforcing hook's by that section's own rule.

The toolkit's own text names none of it either, and that is held by a search. **A tool name and a
manifest name may not appear in a carrier's text**, nor may any other value or stack token. Which
classes those are is not enumerated here: the list lives in #19's sweep,
`tools/check_no_project_names.py`, with its own limits recorded beside it. The two exemptions —
`docs/`, which holds the reasons behind this surface, and `examples/`, which is data — are stated
with the values rule in [§ The file itself](02-the-file-itself.md#the-file-itself).

A directory is a key, not a token to forbid. The directory a command runs in is read by the
procedure, which makes it surface and is #61's command root; a flag carrying that directory inside
a command string states the same fact a second time, where no role can read it. **The procedure
matches nothing inside a command string** — it runs the string and reads what the asking key says
to read — so what the rule above reaches is the fact being readable *only* there, and not the
token. A search holding a file may still forbid a spelling wherever it occurs, within its own
stated scope.

A toolchain or runtime version is one of those facts too. It is read by the wrapper a project
ships, by its build's own toolchain declaration, by the setup step of a host run, or by an image —
and by no role. Nor is it a `requires:` entry
([§ 16](19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran), which declares that
key and states its form once): that key holds a precondition the run does not check itself, which is
a presence, a state or a credential — so no key is owed for a version ([the reasons](../../../../docs/build-surface/08-the-toolchain-version-is-a-non-goal-and.md#the-toolchain-version-is-a-non-goal-and-the-boundary-is-where-that-is-stated)).

**The test, run on four absences.** All four are commands a project genuinely has and none of them
is on this surface:

| the candidate | does a role read it to decide what to do next | where that leaves it |
|---|---|---|
| a command that brings a working tree up | no — nothing reads a verdict out of it, and the steps are the project's | `branch_model.mechanics` (§ 10): a pointer the procedure names and calls |
| an acceptance suite no host run mirrors | yes — a `done:` check is answered out of its verdict | surface, and the key exists: a `checks_local` entry and its `command` (§ 17) |
| a procedure that restores an environment | no | not surface: a project's own script, named by whichever role needs it |
| a build whose tool reports a cached pass as work done | yes — whether a pass counts at all | surface, and the key exists: that entry's `invalidate` (§ 17) |

The four do not sort by whether the command is local: every one is local, two carry a fact a role
reads and two do not, and the two that do are answered by one facet with a key each.
