## 17. The local verdict, and the conditions under which it counts

```yaml
checks_local:                # the verdicts no host run produces; required
  - command: "<the command whose exit status is the verdict, and which changes nothing>"
    command_root: "<name>"     # § 1's root it runs in; omitted where that is the code root
    proves: "<what a pass establishes>"
    invalidate: "<the command that defeats a cached, incremental or stale pass>"
    requires: ["<a precondition the command does not check itself>"]
    counts_when: "<pattern>"   # the changes this verdict is read for; § 2's trigger form
```

**This is [§ 2](05-s2-code-host.md#2-code-host)'s `checks` read from the other end**, and the two together are every
verdict there is: that facet states which verdicts the host owns, and `checks: []` there **means
every verdict is local**. **So `checks_local` is the single statement of every verdict-producing
command the host does not run, and no consumer carries one itself.** Its readers are the `local`
check of [§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check) and, on a
project whose host runs nothing, that list's `gate_green`.

**`[]` is the stated absence and means no verdict is produced outside the host's own runs**: a
project that has decided it runs nothing locally and a project that has not thought about it
read identically otherwise. It does not mean *every verdict is the host's*, which § 2's absence says
in the other direction: the host owning every verdict there *is*, and there being none, are
different facts. A reader reports it as unavailable, so a role that would have read a local verdict
says what the project decided instead. The pairing with `checks: []` is not refused, for the reason
§ 13 gives: a project whose host runs nothing today may carry workflows tomorrow, and a check with
no source is reported unanswered, not read as passing. Where both are empty the project has stated
no verdict anywhere, which a reader reports as the two decisions it is.

**The keys, and what each is for.** `command` and `proves` are written on every entry and the other
three are legitimately absent — stated in prose rather than by the `# required` marker, since a
member of a list sits at no path a marker or a condition can reach.

- **`command` is one command, and a list of them is refused** — § 2's reason beside `mirrors`: a
  list cannot say which `proves`, which `invalidate` and which precondition belong to which command,
  and several verdicts are several entries. It is stated whole, and the procedure supplies no part
  of it — the general rule at
  [§ What the procedure models](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls): a
  command is never a path a role prefixes with an interpreter.
- **`command_root` is where it runs, and it is [§ 1](04-s1-roots.md#a-command-root-is-not-a-code-root)'s key** —
  that section states what a root is, what a reference resolves against and what an omitted one
  means. One key for the entry, not one per command: `invalidate` below defeats *this* command's
  stale pass, so it runs in the same root. The reference is resolved across every code root, not
  against the one a view carries, this list being the project's: § 1 makes a command root's name
  unique across the project for exactly this read. This list is the one held to
  `code_root_runs_nothing` where it is written, § 2's facet being exempt for the reason that
  section's own subsection states: every entry here is a command a role runs, and nothing the
  toolkit installs is registered here.
- **And it changes nothing.** A command that repairs what it judges is not a local verdict, and this
  is stated at the key, not refused by the reader: one measured command name is a verdict under one
  root and a rewrite under another, and nothing tells the two apart mechanically
  ([the measurement](../../../../docs/build-surface.md#a-verdict-is-a-command-a-root-and-a-condition)).
- **`proves` is what a pass establishes, and it is stated, not inferred from the command.** A
  verdict with no claim beside it is read as proving whatever the reader needed it to prove. It is
  what a report names beside the verdict.
- **`requires` is the preconditions the command does not check itself**, and it is
  [§ 16](19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)'s list: that
  section declares the key and states its form once. What this section adds is the **evaluation**: ⛔
  **a precondition is checked, never assumed — an unmet one blocks the verdict and the report names
  it, and one the procedure cannot evaluate is reported *undeterminable* and the run is not called
  green.** A credential is the measured case of the second, answerable as presence and never as
  validity. An unmet precondition is not downgraded to a warning, for the reason § 13's
  `answered_by: human` check blocks rather than being optimistically assumed. Two of the six
  measured stacks already exit one, or decline to call a run clean, where a check could not run
  ([the measurement](../../../../docs/build-surface.md#preconditions-a-command-does-not-check-itself)).

**What runs an entry.** Where the project's `done:` list carries a `local` check — or a `gate_green`
on a project whose host runs nothing — the entries are the **finishing** role's, run and never
handed over (§ 13). Where it carries neither, they are the **reviewing** role's local run, whose own
rule is that a check no `host.checks` entry mirrors is the one that must run locally. Which of the
two it is, is read from the configuration and never from what a role finds: a verdict nobody has
produced yet and a verdict the other role owns are the same silence.

An entry carries no path filter. § 2's filter answers whether a host run covers a change; a local
check has no run to be filtered out of, so an entry relevant to one subtree is run for a change that
touches another. That spends time and can never report a green that is not this change's; a project
needing the discrimination states it in `counts_when` below, not in a flag inside the command, where
no role could read it.

### What a pass does not prove, and the command that defeats a stale one

**A local verdict can exit zero having proved nothing, and the ways it does are not the host's
ways.** The host's are absence of signal — no run, a run that executed no step, a run for another
commit — and § 2 carries all of them. Here the command **succeeds**. Six shapes were measured across
five of six stacks, and
[the measurement](../../../../docs/build-surface.md#what-a-pass-does-not-prove-six-shapes-in-five-projects)
is where they live.

**`invalidate` is the command that defeats a cached, incremental or stale pass, and it is a command,
not a form of the one it guards.** Two of the measured defeats are states to destroy — a volume that
has to be emptied, a generated tree that has to be rebuilt before the check that reads it is
believable — and a string naming a flag expresses neither. It is absent where nothing can go stale,
which is a real configuration and not an unset key.

**A pass produced without a stated `invalidate` having run is not reported as proof, and the
report names what did not run**: the verdict is a replay of an older one against code that has since
changed, and a replay reads exactly like a pass. The invalidation's own failure is not the verdict's
— a defeat that could not run leaves the pass unproved rather than red, by § 2's precondition rule.

### Whether the host's verdict covers this change

**`counts_when` is the condition under which this verdict is the one to read, and it is the change's
property, not the command's.** Four of the six stacks carry a probe answering *does the host's
verdict cover this code* before a local check runs, and
[the measurement](../../../../docs/build-surface.md#whether-the-hosts-verdict-covers-this-code) counts
what they agree on: six conditions, only one in all four, and every one of them already stated — § 2
carries the four preconditions, the absence rule, the workflow-name key and the path filter. This
key states the one condition none of those reaches: three of one project's four code checks run only
on a change whose base is a release branch, so for an ordinary change the host runs almost nothing
and the local verdict is the only verdict there is.

**It takes § 2's `triggers` form** — [the event, the types of it and the
ref](05-s2-code-host.md#what-a-trigger-states-the-event-the-types-of-it-and-the-ref), one pattern or a list of them —
the same vocabulary, since two statements of one mapping must not disagree about form. A type clause
is admitted here and asks a narrower question than it does there: on a `host.checks` entry it
describes a workflow's event block, and here it is a property of the change, so what it matches is
the event that produced the state this verdict is being read against. A pattern this surface's own
reader does not parse is no answer about the change, which the next rule turns into an act.

**A `counts_when` that cannot be established reads as *run it here*, never as covered, and the
report says which half was unestablished.** The two halves are the change's own event and base, read
from the change, and whether a mirroring host run covers it, read under § 2's four preconditions.
The four measured projects disagree about this remedy — two run the checks anyway, one stands aside,
one fails open — so the facet carries the condition and the fail-closed arm is procedure: a needless
local run costs minutes, and *covered* returned for a question nobody could answer ships unchecked
code. ⛔ **`fail_open` is therefore a key this surface will never declare**, refused wherever a
configuration states it, because it is the one switch that would turn this arm off:

```yaml
# procedure: fail_open
```

### A local check the host already runs is a misconfiguration

**A `command` some `host.checks` entry already mirrors is refused, naming both the entry and
the workflow.** § 2 makes `checks` the single statement of which verdicts the host owns, the guards
that refuse a local run of a command the host has already run read it there, and so does the pass
that runs a push's checks on the session's machine before it
([§ 18](21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it)). A local check colliding with an entry would
state one check in two places, free to disagree about what it runs and when.

The complement is what this facet is for: a command **no** entry mirrors is the one that must run
locally, because nothing else will ever answer it — the acceptance suite mirrored by
no workflow at all, measured in two projects
([the measurement](../../../../docs/configuration-surface.md#a-green-gate-is-not-a-definition-of-done)).

*Already mirrors* is not a comparison against one string: a command colliding with the second of a
workflow's commands is as duplicated as one colliding with the first, so the refusal reads whatever
an entry mirrors — a command, or the commands of its jobs
([§ 2](05-s2-code-host.md#a-workflow-whose-jobs-mirror-more-than-one-command)). The comparison is the command as both
sides wrote it, with only its runs of whitespace normalised — the same command to any shell.
Anything beyond that is two commands as far as this refusal can tell, which errs towards accepting a
duplicate rather than towards refusing a legitimate check.
