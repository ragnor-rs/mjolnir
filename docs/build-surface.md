# Why the build half of the surface says so little

Every rule and flow is stated in
[`../plugins/mjolnir/config/schema.md`](../plugins/mjolnir/config/schema.md). This document is the
build-half counterpart of [`configuration-surface.md`](configuration-surface.md), which gives the
reasons for the process axes: this one gives the reasons for what the surface says, and does not
say, about how a project **builds, checks and deploys**. Each decision names the schema section or
the work item it bears on, and none names or describes another project. A preference, where two
options are honest, is labelled where it stands.

Three facets touch this axis: the local verdict and its conditions, the command root, and the tiers
a host cannot run.

## The parts

- [A verdict is a command, a root, and a condition](build-surface/01-a-verdict-is-a-command-a-root-and-a.md)
- [What a pass does not prove: six shapes](build-surface/02-what-a-pass-does-not-prove-six-shapes.md)
- [Preconditions a command does not check itself](build-surface/03-preconditions-a-command-does-not-check.md)
- [Whether the host's verdict covers this code](build-surface/04-whether-the-hosts-verdict-covers-this-code.md)
- [The tiers, what each needs, and which are asked for](build-surface/05-the-tiers-what-each-needs-and-which-are.md)
  - The first difference: `host_runnable` was never a property of a tier
  - The second difference: the four names are a cross-product, not a taxonomy
  - The third difference: where a tier's verdict comes from
  - The fourth difference: what is asked for, and what is refused outright
- [What is pinned, and where](build-surface/06-what-is-pinned-and-where.md)
- [Where a deploy lives](build-surface/07-where-a-deploy-lives.md)
- [The toolchain version is a non-goal, and the boundary is where that is stated](build-surface/08-the-toolchain-version-is-a-non-goal-and.md)
- [What this does not add](build-surface/09-what-this-does-not-add.md)
