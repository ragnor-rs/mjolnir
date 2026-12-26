## What a run did, read from its log

`plugins/mjolnir/scripts/_run_log_suite.py --self-test`, mirrored by the `Run log` run that
[`.claude/mjolnir.yaml`](../../.claude/mjolnir.yaml) states and
[`.github/workflows/run-log.yml`](../../.github/workflows/run-log.yml) defines. The rule it serves is
in
[`schema.md § 11 → The store, and when an in-tree store is safe`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe).
The suite plants hooks, scripts and repositories of its own and runs them as the harness does. It
holds:

- a failure, a refusal, a slow step and a killed call to being found in the timeline;
- two sessions on one item to one timeline, and two items at once to two;
- a marker planted in a prompt, a command, its output, a path and an error to being in no byte of
  the store and no printed line;
- a call's output, error stream and exit to what they are with no log, where the log is unwritable
  or damaged, and to the same answer within the stated wait where it is locked;
- each record or file lost to being named;
- every shipped script, a test file run as a command included, each harness event the log is taken
  from and every shipped agent to leaving a record. A script that does not end in `run_log.run`
  reddens it, and so does an agent whose stated name is not its file's.

### What this check deliberately does not hold

- **Whether a refusal was right.** The log says which rule refused, and never whether it should
  have.
- **A call that ends while its imports load.** The wrapper runs after them, so a script that cannot
  load its configuration reader leaves nothing.
- **A call with no session**, a person's own shell among them, and a call in another clone or on
  another machine.
- **A permission prompt's wait.** It is inside no call the log sees, so it reads as a silence.
- **Where a skill ends.** The harness states no such event, so the timeline infers it and says so.
- **What the harness really sends.** The payloads are planted in the form its hook reference gives.
