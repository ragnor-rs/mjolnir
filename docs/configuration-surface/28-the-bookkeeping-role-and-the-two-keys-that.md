## The bookkeeping role, and the two keys that came out of it

This role has three parts — the commit, the board and the memory — and a carrier can hold all of
them or the commit part alone, under another name and as a skill or a command. That is the *one
name, a subset role* case [above](02-what-a-role-is-keyed-on-and-what-a-status.md#name-and-role-diverge-in-both-directions) and the reason the
inventory key is *(role, carrier)* read out of the body rather than the directory name.

That forced a key naming which parts a project runs, at
[`schema.md § 23`](../../plugins/mjolnir/config/schema/26-s23-session-bookkeeping--which-thirds-a.md#23-session-bookkeeping--which-thirds-a-project-runs).
The question is not derivable from the tracker axis, the carrier axis, or anything else on the
surface: a project with a board and a backlog can have a bookkeeping carrier that commits and does
nothing else, and that is a configuration, not an adoption that stopped halfway.

The order the parts run in is procedure, not part of the key, because nothing shows two projects
needing a different one: the rule is at [`schema.md §
23`](../../plugins/mjolnir/config/schema/26-s23-session-bookkeeping--which-thirds-a.md#23-session-bookkeeping--which-thirds-a-project-runs).

### Staging is per role

`staging` is not a project-level value, because one project can rightly hold both positions **in two
of its own carriers**:

| the carrier | what it states | why it is right there |
|---|---|---|
| the bookkeeping role | stage everything, no exceptions, and do not edit, format, reorder or fix any file | the person asked for the tree as it stands, and an unstaged file is simply missing next session |
| the finishing role | never stage everything; name the paths you intend, and watch for credentials and build output | that commit rides an item's branch into a pull request, where a swept-in artifact lands with it |

Neither is a mistake, so a single value cannot express such a project without making one of its two
roles wrong. The key is
[`schema.md § 6 → What staging is per`](../../plugins/mjolnir/config/schema/09-s6-commit-behaviour.md#what-staging-is-per-and-the-two-rules-that-hold-regardless),
with one entry per role that commits.

The split does not touch the pair of rules that hold regardless: a credential file is watched for
under `all` too. So `all` is *no path filtering*, never *no scanning*.

### A save is owed at a compaction boundary, and a script leaves one

A window is summarised without being asked, long before a session ends, and what the summary dropped
is unrecoverable from inside the session — the measurements are
[above](18-the-window-is-a-resource-the-loop-spends.md#the-window-is-a-resource-the-loop-spends). That makes a compaction a save point like any
other:
[`schema.md § 23 → When a save is owed`](../../plugins/mjolnir/config/schema/26-s23-session-bookkeeping--which-thirds-a.md#when-a-save-is-owed-and-the-boundary-it-names).

The event that fires before a window is compacted, `PreCompact`, did not fire in the undated
measurement that built
[`schema.md § 7`'s table](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-hook-can-establish-about-the-role-it-is-running-under).
It was measured again on 2026-12-20 under Claude Code 2.1.326 (#809), headless, in this
repository, with a recorder registered for the run through `--settings` on `PreCompact` and on the
session's start with matcher `compact`:

| Compaction | Driven by | `PreCompact` | Transcript boundary | Summary |
|---|---|---|---|---|
| manual, 23:29:52 UTC | `claude -p "/compact" --resume <session>` | fired, `trigger: manual` | `compact_boundary`, `trigger: manual`, 37597 → 13372 tokens | carried the hook's stdout sentinel |
| auto, 23:33:21 UTC | the same session resumed with `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=3` | fired, `trigger: auto` | `compact_boundary`, `trigger: auto`, 40800 → 13884 tokens | carried the sentinel |
| auto attempt, 4 times | `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=1`, a threshold below the size after compacting | fired, `trigger: auto` | none written | no compaction happened |

The payload carries `session_id`, `transcript_path`, `cwd`, `hook_event_name`, `trigger` and
`custom_instructions`. The last row is why a payload is read as an attempt: an arm that writes on
it has to be safe to run again with nothing compacted.

So the boundary is met by a script as well as by the role. The role still takes it when it notices
one. Where it did not, the arm on `PreCompact` writes a snapshot in the artifact's own form, marked
`writer: script`, only where the item has no fresh artifact, and never over a file; it prints the
fields a resume needs as instructions for the summary, and it never blocks, by the person's ruling
of 2026-12-21. The rule is
[`schema.md § 23`](../../plugins/mjolnir/config/schema/26-s23-session-bookkeeping--which-thirds-a.md#when-a-save-is-owed-and-the-boundary-it-names)'s.

What the carrier can decide here stops at the artifact's fields; that reach is recorded with every
other check's —
[`docs/single-source-of-truth.md`](../single-source-of-truth/48-the-bookkeeping-roles-derivations-and-the.md#the-bookkeeping-roles-derivations-and-the-round-trip-that-is-the-resumability-arm).
