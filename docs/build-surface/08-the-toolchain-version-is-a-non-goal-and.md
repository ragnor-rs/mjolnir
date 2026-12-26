## The toolchain version is a non-goal, and the boundary is where that is stated

Does a runtime or toolchain version belong on the surface? Run the boundary's own test — does any
role read it to decide what to do next — against everything a project pins:

- a build-tool version is read by the wrapper the project ships;
- a language runtime is read by the build's toolchain declaration, the host workflow's setup step,
  or the image;
- a linter version is read by the command that installs it, inside the mirrored command;
- a release file's version string is read by the project's own release step, which is #36's.

No role reads any of them, and the preconditions a command does not check for itself are
presences, states and credentials rather than versions — so a version is not a `requires:` entry
either. It is a non-goal, stated at
[`schema § What the procedure models`](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)
with the other facts a project's own command reads, and no key is owed for it.

The argument for the opposite answer is a triple. Three parts of the surface separately know which
tools a project builds and tests with —
the capacity probe at
[`schema § 10 → Exclusive resources`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#exclusive-resources), the
spend guard's argument shape at
[`schema § 19`](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without)
and the deploy script (#13) — which reads like three copies of
one fact and therefore like a reason to declare the toolchain once. None of the three is derivable
from a toolchain name:

- the capacity rule is not *the build tool* but **busy daemons plus leases too young to have
  registered one, held to a cap** — a sum rather than a maximum, because a build started outside the
  loop holds a daemon with no lease while one just launched holds a lease with no daemon yet, and
  reading it as a maximum lets one more through than the cap allows;
- the spend rule is one **argument shape** of a runner that may also run cheap suites,
  so the tool name does not separate the paid call from the free one;
- the deploy script is hosts, services and secrets, none of which a toolchain states.

A declared toolchain would therefore be a fourth statement beside three irreducible ones — a copy to
keep in sync. So each of the three stays where it is, and nothing in the toolkit branches on what a
probe is probing:
[`schema § 7 → A lease on an exclusive resource`](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it)
is where that is stated for the one of the three this surface carries a key for.
