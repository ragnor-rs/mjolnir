# Working on the toolkit: what registering it writes, and what a session serves

The commands that register this tree as its own marketplace are on the front page, under
[*Working on the toolkit itself*](../README.md#working-on-the-toolkit-itself): two for the core
plugin, and a third for the optional `mjolnir-orchestration` plugin, which only a project whose
orchestration setting starts one of its workflows needs
([§ 50](../plugins/mjolnir/config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#where-the-workflow-ships-and-what-runs-it)). This document covers what they write, which copy of the
plugin a session resolves, how a self-test here shows a criterion, and which changes merge here
without a question. What the toolkit installs into an adopting repository is
[`schema.md`'s own section](../plugins/mjolnir/config/schema/62-what-the-toolkit-installs-into-a-project.md#what-the-toolkit-installs-into-a-project-and-what-takes-it-out)
instead. Every rule and flow is stated in
[`../plugins/mjolnir/config/schema.md`](../plugins/mjolnir/config/schema.md).

## The scope is `user`, and `local` is not a narrower one

`user` rather than `local`, because whoever works on the toolkit is also the person adopting it in
every other project on the same machine, and one registration serves both: self-hosting here, and
every other project — whose adoption then costs one file to write, `.claude/mjolnir.yaml`, and no
second registration of its own.

`local` does not confine a registration the way its name suggests. Only the *declaration* lands
in one project's `.claude/settings.local.json`; the registry entry that resolution actually reads is
machine-wide and keyed by marketplace name. The harness behaves so: a project declaring nothing of
its own resolves the plugin from an entry a different project's `local` add wrote, a second `local`
add of the same name re-points that entry for every project instead of coexisting with the first,
and a `remove` from one project empties it for all of them — leaving the first project's own
declaration pointing at nothing. So `local` is not a narrower `user`; it is the same machine-wide
entry with its declaration filed somewhere that does not govern it.

## What those commands write

Paths are inside the harness's own user configuration directory, wherever `CLAUDE_CONFIG_DIR`
puts it:

| | |
|---|---|
| `settings.json` | `extraKnownMarketplaces.mjolnir` — `source: directory` with the path — and `enabledPlugins["mjolnir@mjolnir"]`, with `enabledPlugins["mjolnir-orchestration@mjolnir"]` beside it where the third command ran |
| `plugins/known_marketplaces.json` | `installLocation`, which for a directory source **is the working tree** |
| `plugins/installed_plugins.json` | `scope`, a `version`, a `gitCommitSha`, and an `installPath` under `plugins/cache/` |

That `installPath` is a snapshot copy, and it is vestigial. It is written once, at install, and
pinned to the recorded `gitCommitSha`. Nothing refreshes it: `plugin marketplace update` leaves it
alone, and `plugin update` is version-gated, so it reports the plugin already at its latest version
while the snapshot stays where it was. Measured in this repository: the snapshot was byte-identical
to its pinned commit, three commits behind the branch tip, and differed from the tree in six of its
seven files.

## What a session actually serves

Edits are live anyway, because a session resolves a directory-source plugin through the
marketplace's `installLocation` — the working tree — and never through `installPath`.
`$CLAUDE_PLUGIN_ROOT` resolves there too, so plugin-provided scripts and hooks also run from the
tree. Reading `installPath` and concluding the install is frozen is reading the copy nothing serves.

Two consequences:

- A session started **afterwards** serves an edited skill or `hooks/hooks.json` with no reinstall,
  no `plugin update` and no version bump. A session already running keeps the configuration it
  started with.
- Only the registered tree is served, so a branch in a git worktree is served **nowhere** until it
  reaches that tree. A change to the procedure cannot be dogfooded from the worktree it was written
  in.

## Showing a criterion with a self-test

A QA reading of a criterion needs a command that prints how many cases it ran (schema § 48), and
the self-tests here print one line for each case and no count. This command runs one of them and
prints the count last:

```bash
python3 tools/affected_tests.py --one plugins/mjolnir/scripts/_merge_policy_suite.py
```

It takes any script whose self-test `host.checks` in `.claude/mjolnir.yaml` runs, and refuses any
other. A red self-test, and one that printed no case, both read as failing.

## Which changes merge here without a question

This repository states `merge.mode: auto_when_proven` and `contract.scope: item`. A ledger of an
issue's criteria is opened when its design begins, and a change merges without a question where the
merge policy reads all of its evidence as passing at the change's commit (schema § 49). The policy
never admits these:

- a change with no issue behind it, or one that does not close its issue;
- a change of an issue whose design began before this setting, which keeps no ledger;
- a change with a criterion that only a person can read, or that no run showed;
- a change that moves a setting the policy judges by, one that adds a workflow to `host.checks`
  included;
- a change to a file `levels.radius.guarded` names: the scripts that decide a merge and hold it.

A change the policy does not admit is put to the person with each reason, unless they approved this
session's merges in advance. One it does admit is still put to them where its description carries a
design decision for them to make.

To see what the policy would do with an open change, with nothing written:

```bash
python3 plugins/mjolnir/scripts/merge_policy.py --skills-root <worktree> decide \
  --change <owner>/<repo>#<number> --item <the issue> --root <worktree>
```
