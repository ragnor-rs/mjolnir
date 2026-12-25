# Finish: a command run locally, steps 6 and 7

The checks a push starts are run before it by one command, which
[`open-the-change.md`](open-the-change.md) places between the commit and the push. What it runs and
what it leaves out, with the reason, is
[`§ 18`](../../../config/schema/21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it)'s. What follows is
for any other command.

Which runs should exist, which local command each one mirrors, and which paths each covers are
`host.checks`'s to state ([`§ 2`](../../../config/schema/05-s2-code-host.md#2-code-host)) — never derived from what
the host happens to report; a run's name does not say which command it duplicates. The facet is
read through the one consumer:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/host_checks.py" covers --command <the command> \
  --command-root <the root it runs in> \
  --event <this change's event> --ref <the ref it is against> \
  --type <that event's type> --path <each path it touches>
```

The question is a command and the directory it runs in
([`§ 1`](../../../config/schema/04-s1-roots.md#a-command-root-is-not-a-code-root)): one command name is a verdict
in one package root and work in another. The name is read off the entry the command came from —
that entry's own `command_root`, § 2's on a `host.checks` entry or a job of one and § 17's on a
local check — and an entry stating none runs at the code root, the flag omitted. No step of this
role changes directory or adds a directory flag of its own; what to run and where comes back from
the reader:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --command <the command> \
  --command-root <the root it runs in>
```

A command that could not be run in its root is reported against that root and never retried at
the code root, where the project may have said no command is valid at all.

Its answer is one of § 2's four and `reached` is not green — it names the run whose conclusion is
worth reading, under step 6's four preconditions. The other three each read as *run it here*, and
none of them as covered.

One reading stands apart: the tests step 3 of [`open-the-change.md`](open-the-change.md) runs are
[`§ 31`](../../../config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-tests-a-session-runs-on-its-own-machine)'s,
taken before the push, and the mirroring run is still read here.

Step 7's `local` check:

- **A `local` check is run here and never handed over**, with the command and the tree it ran in —
  [`§ 10`](../../../config/schema/13-s10-branch-model.md#which-tree-a-verdict-belongs-to), the same
  rule the change's own plan is held to in step 5. Its command, what a pass of it proves, what
  defeats a cached pass, what it needs before it can run and when its verdict is the one to read are
  [`§ 17`](../../../config/schema/20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s,
  and this file states none of them. Three bite here: a pass produced without the stated
  invalidation having run is not proof and the report names what did not run, an unmet precondition
  blocks the verdict and is named, and a counting condition nothing could establish means *run it
  here* rather than covered. A check the host already runs is a misconfiguration: the reader refuses
  it, naming the entry and the workflow, so meeting one here is a stop with the configuration named.
