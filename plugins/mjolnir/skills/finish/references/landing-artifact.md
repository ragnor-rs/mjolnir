# Finish: the landing's artifact, step 10

Read when step 8 read the merge back, once step 10's release and the batch reading are in and
before the reply. A landing is an occasion a save is owed at, and the save is this role's rather
than the bookkeeping role's
([`§ 23`](../../../config/schema/26-s23-session-bookkeeping--which-thirds-a.md#when-a-save-is-owed-and-the-boundary-it-names)):
a session that stops after the landing leaves the next one this artifact to resume from, and no
separate save is owed for it.

## Where it goes

The store is the context facet's:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --facets context
```

- **`context.artifacts.carrier: none`** ⇒ there is nowhere to write one. Write nothing, invent no
  path, and the reply says no store is carried
  ([`§ 23`](../../../config/schema/26-s23-session-bookkeeping--which-thirds-a.md#the-artifacts-form-is-the-carriers-not-the-roles)).
- **Any other carrier** ⇒ the store is its `dir`, which this role expands, by
  [`§ 11`](../../../config/schema/14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe).
  The file is the one the store keeps for this item: an earlier save's artifact for it is replaced,
  so the item has one artifact and it says what is true now. A file another item's save wrote is
  never touched.

Under `committed: true` the artifact is left uncommitted and the reply says so: the change has
landed, and a commit made now is a second change nobody reviewed.

## What it carries

The fields are the form's, never a list written here:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/save.py" form
```

Every value is one this pass read, never one it composed:

| field | what it is read from |
|---|---|
| `boundary` | the value the form's set names for a landing |
| `branch` | the branch, the change it landed as and the merge as step 8 read it back |
| `tree` | step 10's release as it came back: released, or reported and why, by [`release-refused.md`](release-refused.md) |
| `acceptance` | the item's condition and the readings the done list took at the merged head |
| `committed` | what landed, and anything left outside the repository |
| `asked` | every question this pass put and its answer — the merge ask among them — or that none is open |

⛔ Nothing is decided in it. It records the landing and the step it licenses, and names no next
item: choosing one is the starting role's, from the ordering.

## Reading it back

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/save.py" check --file <the artifact>
```

What each answer means is the bookkeeping role's step 7, cited and not restated:
[`skills/save/` → step 7](../../save/SKILL.md#7-the-artifact-and-the-boundary-it-names). An
artifact that does not hold is fixed and read back again before the reply, never reported as
written.

The reply carries where the artifact was written, the boundary it names and that the check held,
or that no store is carried and nothing was written.
