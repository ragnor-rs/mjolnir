## 3. Harness and connector facts, shareable verbatim

True for every project:

- A sleep of two seconds or more is blocked at the start of a command.
- A skill's injected preamble differs from a command's injected title, so a rename silently breaks
  any matcher keyed on either. There is a third entry path and it is named differently again; what
  each path and each hook event carries about a role was measured across both carriers and is
  stated at
  [schema § 7 → What a hook can establish about the role it is running under](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-hook-can-establish-about-the-role-it-is-running-under).
- Entering a worktree accepts an arbitrary path only on a session's first entry.
- The working directory resets between calls, so an absolute root on every git invocation is
  mandatory.
- Those two are what
  [schema § 10 → Where a tree is created](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it)
  reads: the second is why addressing a tree by path is not working in it, and the first is why
  the entering has to happen at the start of the role rather than whenever a write comes up.
- A worktree serves the skills **committed on its own branch** — for skills the project carries at
  `.claude/skills/`, so a tree cut before one existed does not have it. It does **not** hold for a
  skill shipped in a plugin: every session serves the single registered marketplace path, whichever
  worktree it runs in — measured 2026-10-17, see
  [*What a session actually serves*](../working-on-the-toolkit.md#what-a-session-actually-serves).
- A plugin's `skills/` directory is **discovered**, so the manifest's own inventory of it is read
  by nothing. Measured 2026-10-19 against a plugin installed under a config directory of its own:
  the list complete, one entry missing, the key absent altogether, and the key naming a directory
  that does not exist all served the same set. The key is therefore not carried here — a list
  allowed to disagree with what is built is the defect
  [schema § 3](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#the-trackerless-adapter-and-a-kind-with-no-implementation)
  refuses for adapters, one manifest over.
- Resolve today's date from the harness context, never from the shell.

---
