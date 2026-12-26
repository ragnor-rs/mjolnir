## A verdict is a command, a root, and a condition

A verdict is an entry point's exit status, together with the directory it ran in and what had to
hold for it to count. The root is a value of its own because each of these can be true of a project:

- every command runs at the code root and takes paths as arguments;
- a build runs at the code root while one package root holds a suite of its own, reached by setting
  a working directory;
- the code root carries no manifest at all, so no command is valid there and each package root has
  its own;
- the code is in several repositories nested under a checkout that holds none of it, each with its
  own host, checks and verdict set;
- the root is a directory **inside a running container**.

**A command root is not a code root**, which is
[`schema § 1 → A command root is not a code root`](../../plugins/mjolnir/config/schema/04-s1-roots.md#a-command-root-is-not-a-code-root).
With two package roots, the same command name can be **present in both and mean different things** —
a fixer in one root and a pure check in the other — and the test runner can be in one root with the
type checker and the style linter in the other.

**"The code root" is a question the repository collection answers before a command root can.** Where
a project carries more than one code repository, the whole loop runs against several hosts, disjoint
check sets and several branch models. The collection sits below the branch-model and `host.checks`
axes rather than above them. Nested repositories with no outer repository at all are the shape a
single path cannot state even once. What answers all of it on the surface is
[`schema § 1 → A project's code is not always one repository`](../../plugins/mjolnir/config/schema/04-s1-roots.md#a-projects-code-is-not-always-one-repository),
whose named roots carry the path, the host with its checks, and the branch model per repository.

**A root can be no directory of any checkout.** Where lint targets and a local runner reach their
tools through a container exec, the directory they pass is a path inside the image, and the
container is identified by a name read out of an environment file rather than written down. A
command root stated as a `path` relative to the code root cannot state this one. What answers it on
the surface is the same section's second field — the form a command in that root is run through,
with the command's place inside it stated — and `path` being absent where the form reaches the root.

**The root can decide the verdict rather than merely locate it.** A linter run from a subdirectory
may not reproduce the pull request's finding, where the host's own invocation — from the repository
root, with the configuration passed explicitly — does. A local pass obtained the other way is not
the same claim, so the root an entry states is the one that produces the verdict anybody reads, not
merely a root the command will run in — a rule addressed to whoever writes the configuration,
nothing here telling the two roots apart mechanically.

**One command name can be a verdict in one root and work in the other.** `npm run lint` may be
`eslint --fix` in one package root and a pure check in the other, and telling the two apart needs a
path heuristic more fragile than the duplicate run it would prevent. A facet that
states a command per root without stating whether that command *judges* or *changes* the tree
cannot express this, and
[`schema § 13`](../../plugins/mjolnir/config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)
is where the distinction matters, because a `done:` check reads a verdict.
