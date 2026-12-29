# Cut a release: a version kept on a branch of its own

What each step does and what refuses it is
[§ 34 → A version kept on a branch of its own](../../../config/schema/37-s34-the-files-that-carry-a-version-and-what.md#a-version-kept-on-a-branch-of-its-own-and-its-fixes-brought-back),
cited and not restated. The branch is composed by the carrier and never here; every command below
is run from the code root, and each prints its report as it came back for the reply.

⛔ A change that writes a version, and one that brings fixes back, has no item behind it: the
finishing role is told so. It passes `--no-item` to `open_change.py`, `merge_offer.py compose`,
`qa.py render` and `qa.py ask`, and runs no scenario, since none is planned, by [§
7](../../../config/schema/10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened). It owes the unit tests as any other change does.

## Branching a version

Run only when the person names a version to branch. The version's open items are read through the
port's `grouping_items` and handed over, so their claims are named:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/release_branch.py" branch --version <the version> \
  --skills-root <the skills root> [--item <each open item of the version>]...
```

- **It exits 1** ⇒ nothing was pushed, and the reply names the refusal: the branch exists, or the
  grouping states no `ref_prefix`.
- **It exits 0** ⇒ the branch is on the remote. Each claim it names is put to the person: under the
  targeting rule its finishing role stops, naming the default and the new branch.

Then, on a branch cut from the default and claimed by
[`§ 10`](../../../config/schema/13-s10-branch-model.md#a-change-with-no-issue-and-the-claim-it-takes), the default moves to the next version's development
version, and the change lands through the finishing role:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/release.py" develop --branched <the version> \
  --skills-root <the skills root> [--next <the next version>]
```

`--next` is passed only where the person handed it in, by step 9's rule.

## Cutting from the branch

Steps 4 and 5 run in a tree at the branch's remote tip: a tree cut from it, as a claim on an item of
that version is. Anywhere else the plan refuses naming the branch, and that refusal is a stop with
nothing written. Step 3's full test suite is run in that same tree, at that commit: a run on the
default is of other code. That tree is claimed with the version's branch as its base, by
[`§ 10`](../../../config/schema/13-s10-branch-model.md#a-change-with-no-issue-and-the-claim-it-takes).
The write lands on the branch as a change through the finishing role. Once
it has landed, the commit the tag belongs on is read off the remote:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/release_branch.py" tag-commit --version <the version> \
  --skills-root <the skills root>
```

The reply names that commit. ⛔ Step 7's reading of the suite is made at it, under `--at`, before
anything is published or tagged: a fix can have landed on the branch after the runs. The tag is
still step 8's, the project's own act. Step 9's
development step then runs in a tree at the branch's remote tip as well: there it moves the branch
by a patch, and anywhere else it refuses naming the branch.

## Bringing fixes back

After the cut, and whenever the person asks, on a branch cut from the default's tip, its worktree
claimed first and released once the change has landed, by
[`§ 10`](../../../config/schema/13-s10-branch-model.md#a-change-with-no-issue-and-the-claim-it-takes):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/release_branch.py" bring-back --version <the version> \
  --skills-root <the skills root> --repo-root <that branch's tree> [--list]
```

- `--list` names what would be carried and carries nothing.
- **It exits 0** ⇒ every commit is carried, each as a `cherry-pick -x` commit, and the version
  writes left out are named. The change is opened through the finishing role against the default.
- **It exits 1 naming a conflict** ⇒ resolve it in that tree, stage it, and run again with
  `--continue`; the commit is kept with its `-x` line and the rest are carried after it.
- **It exits 1 otherwise** ⇒ a stop as it printed it: a merge commit on the version's branch, a
  tree on the default or on the version's branch, a branch not cut from the default's tip.

⛔ No step deletes the version's branch, after the cut or after a bring-back.
