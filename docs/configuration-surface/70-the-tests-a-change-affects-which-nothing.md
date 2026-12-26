## The tests a change affects, which nothing let a session run

**The guard on a mirrored command refused every local run of a suite, and no key named a smaller
one.** Issue 654 closed it to a session that ran 68 mirrored commands before each push, and it
closed the few tests a change touches with them, so a change was opened with none of its tests run
(issue 869). The rule is
[`schema.md § 31`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-tests-a-session-runs-on-its-own-machine).

- **The command is told the change in its environment, not by arguments.** The command is the
  project's own text and the toolkit cannot know its flags; a project whose runner takes a flag
  writes it with the variable. The files are a file and not a value, since a long list exceeds what
  a process may be handed.
- **The guard admits an equality, not its prefix.** Under the prefix the refusal reads, a runner's
  short form would admit the whole suite written after it.
- **The guard admits per command, not per call.** Admitted per call, one affected command joined to
  a lint would carry the lint through.
- **A base that cannot be read runs nothing for an affected command**, rather than the whole suite:
  widening would run what the setting is off for.
- **Measured** on the carrier's, the guard's and the reader's own suites, over repositories they
  build. This repository states an affected command of its own.
