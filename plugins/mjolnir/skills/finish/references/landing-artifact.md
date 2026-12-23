# Finish: the landing's artifact, step 10

Read when step 8 read the merge back, once step 10's release and the batch reading are in and
before the reply. A landing is an occasion a save is owed at, and the save is this role's rather
than the bookkeeping role's
([`§ 23`](../../../config/schema/26-s23-session-bookkeeping--which-thirds-a.md#when-a-save-is-owed-and-the-boundary-it-names)):
a session that stops after the landing leaves the next one this artifact to resume from, and no
separate save is owed for it. It is the one save an item owes on its own route, none being owed
while its change was unmerged.

⛔ A release that was refused, or could not be made, does not hold the artifact back: it is written
all the same and says how the release came back. Once the tree is gone, a stop with no such artifact
is handed back once, where the project states an age
([`§ 11`](../../../config/schema/14-s11-session-context.md#a-stop-that-leaves-work-no-save-covers)).

## Where it goes

The store is the context facet's:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --facets context
```

- **`context.artifacts.carrier: none`** ⇒ there is nowhere to write one. Write nothing, invent no
  path, and the reply says no store is carried
  ([`§ 23`](../../../config/schema/26-s23-session-bookkeeping--which-thirds-a.md#the-artifacts-form-is-the-carriers-not-the-roles)).
- **Any other carrier** ⇒ the store is the directory the report's `artifact_store.path` names —
  the stated `dir` expanded, or the default under the clone's common git directory where none is
  stated — and this role never expands `dir` itself, by
  [`§ 11`](../../../config/schema/14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe).
  ⛔ It is written through `save.py keep --skills-root <skills-root> --file <the draft> --name
  <the file name>`, the draft written outside the tree, never by a direct write into the store:
  from an item tree the default store is outside the tree, which the harness may refuse. Each of
  `keep`'s exits is read as the save role's step 7 reads it, and an earlier artifact of this
  item's under another name is handed as `--drop`.
  The file is the one the store keeps for this item: an earlier save's artifact for it is replaced,
  so the item has one artifact and it says what is true now. A file another item's save wrote is
  never touched.
- **`artifact_store.path` null** ⇒ the store did not resolve, and the report's `unavailable` entry
  beginning *No save store resolves* says why. Write nothing, never `dir` expanded in its place,
  and the reply quotes that entry.

Under `committed: true` the artifact is left uncommitted: the change has landed, and a commit made
now is a second change nobody reviewed.

## What it carries

The fields, what each carries and the boundary values are the form's, never a list written here:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/save.py" form
```

The boundary is the value whose occasion, as `form` prints it, is a landing. Every other value is
one this pass read, never one it composed: the merge as step 8 read it back, step 10's release as
it came back — released, or reported and why, by [`release-refused.md`](release-refused.md), with
what the tree's stack left and what became of it, by [`teardown.md`](teardown.md) — the
done list's readings at the merged head, and every question this pass put with its answer. A
question the item's earlier artifact left open, and that nothing in this pass answered, is carried
into the new one as still open: the replacement drops the older file, never what it left open.

⛔ Nothing is decided in it. It records the landing and the step it licenses, and names no next
item: choosing one is the starting role's, from the ordering.

## Reading it back

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/save.py" check --file <the path `keep` printed as kept>
```

What each answer means is the bookkeeping role's step 7, cited and not restated:
[`skills/save/` → step 7](../../save/SKILL.md#7-the-artifact-and-the-boundary-it-names). An
artifact that does not hold has its draft fixed and handed to `keep` again, then read back again
before the reply, never reported as written. What the reply says of it is [`reply.md`](reply.md)'s.
