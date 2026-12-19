# Review: a check this pass may run locally, step 8

⛔ **A mirrored check is answered by the host's run on the pushed commit, and is not run again
locally** — before the push as much as after it: an edit, a fix or an unpushed commit is committed,
pushed and read through the runs port's `settle`, and a local run of the same command spends a
shared machine for an answer one push away.
[`§ 18`](../../../config/schema/21-s18-the-guard-on-a-command-the-host-has.md#18-the-guard-on-a-command-the-host-has-already-run) refuses it in
both states, and its escape admits only the reasons that section's table lists.

**The static type check is read the same way**, where the project states one
([`§ 54`](../../../config/schema/57-s54-the-static-type-check-the-code-mjolnir.md#54-the-static-type-check-the-code-mjolnir-runs-is-held-to)):
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/type_check.py" decide` names which entries a host run
answers. Those are among the runs this step reads, and a red one is a finding of this pass. An
entry no host run answers belongs to the `done:` list, and so to the finishing role, by the
carve-out below. Under a baseline no host run mirrors an entry, since the reader refuses one, and
the [ratchet](../../../config/schema/57-s54-the-static-type-check-the-code-mjolnir.md#the-baseline-and-the-ratchet-that-holds-it) is the finishing
role's.

Which of the two a given command is, is read, not judged, and the same consumer answers both halves
— the mapping, and whether the mirroring run reaches this change:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/host_checks.py" mirrors --command <the command> \
  --command-root <the root it runs in>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/host_checks.py" covers --command <the command> \
  --command-root <the root it runs in> \
  --event <this change's event> --ref <the ref it is against> \
  --type <that event's type> --path <each path it touches>
```

Which directory a command runs in is configuration and never this role's to supply
([`§ 1`](../../../config/schema/04-s1-roots.md#a-command-root-is-not-a-code-root)), and the name passed above is
read off the entry the command came from, which is that entry's own `command_root`: § 2's on a
`host.checks` entry or a job of one, and
[`§ 17`](../../../config/schema/20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s on
a local check. An entry stating none runs at the code root and the flag is omitted. No step of this
role changes directory or adds a directory flag of its own, and the command is run through whatever
that root's own form states. The resolution is one call, which prints what to run, where,
and whether that directory is there:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --command <the command> \
  --command-root <the root it runs in>
```

- **A command that could not be run in its root is reported against that root and never retried
  at the code root** — the project may have said no command is valid there, and a failure obtained
  that way reads as the change's rather than as the environment's.
- **A root reached through a form rather than a directory comes back *unestablished*** rather
  than absent: there is no directory for the reader to test, and the role says so.
- **A project whose commands run at its code root states none of this and is asked for no root** —
  the flag is omitted and both readings above answer exactly as they did.

Three of the four answers read as *run it here* and none of them as covered, so a command this role
declines to run locally is one the first call reported mirrored *and* the second reported
`reached`. ⛔ **`reached` is still not green** — how the run concluded is § 2's four preconditions',
cited at the head of this step and never folded into this answer. Which commands those are is
[`§ 17`](../../../config/schema/20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s to
state, along with what each pass proves, what defeats a cached one, what it needs first and when its
verdict is the one to read; whether they are this role's to run at all is read from the
configuration — that section states the division, and a `done:` list carrying a `local` check hands
them to the finishing role instead. A command configured in the project's done list is not this
role's to run
([`§ 13`](../../../config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)):
that list belongs to the finishing role, and running it here spends an expensive suite twice or
leaves each role thinking the other had it. Two exceptions: a local run that covers *strictly more*
than the host's — a check whose input the host's runner does not have — is not a duplicate; and a
decline this role has reason to overrule is overruled **with the reason in the report**, never by
editing the thing that declined it. What counts as done is the project's, stated at
[`§ 13`](../../../config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)
and walked by the finishing role, so this role reports the verdicts it has and the answers it was
given, and never what they add up to.

⛔ **A local check needing an exclusive resource does not take a place it cannot have**
([`§ 10`](../../../config/schema/13-s10-branch-model.md#exclusive-resources)) — it starts no second instance, reads no
verdict off whatever already holds the place, and takes nothing down: what holds it may be another
session's live work, or the shared checkout's own long-running work, which is a person's to release
and not a session's. What happens on contention is the enforcing hook's to say —
[`§ 7`](../../../config/schema/10-s7-carrier.md#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it)
states it, along with what the count is read as and what gives a place back, so where nothing
enforces it the role waits and says so. A check that could not have the place is reported blocked
rather than skipped, naming the holder. Waiting looks exactly like hanging, and over the cap a run
slows what was already running and surfaces as a red nobody can attribute to a diff.
A role that takes such a place names where it is released, including on the paths that reach
no merge, and the reply says whether the place is free; asking the holder to release one is allowed
and taking it is not. A teardown that stops every holder on the machine belongs between items, never
inside one.
