## The tests a change affects, run on a session's own machine

**The guard on a mirrored command refuses a local run of a whole suite, and a refusal of every local
run would close the few tests a change touches with it.** A change would then be opened with none of
its tests run. So a suite states a smaller command of its own. The rule is [`schema.md §
31`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-tests-a-session-runs-on-its-own-machine).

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
- This repository states an affected command of its own.
