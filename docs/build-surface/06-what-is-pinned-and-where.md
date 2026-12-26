## What is pinned, and where

A project pins its tools in many places: a build tool in its wrapper's properties file or nowhere, a
language runtime in a toolchain declaration, a runtime-version file, a host workflow's setup step or
an image, a linter in a manifest, a lockfile or the workflow that installs it, and its dependencies
in a lockfile or not at all.

What each choice costs is the project's to weigh. A build whose dependencies are not locked is
reproducible to the versions its manifests name and no further. An unpinned linter reddens the build
on a day nobody changed any code, which teaches people that red means "try again". The host's own
actions can be pinned by digest rather than by tag, because a tag is mutable and an action can be
compromised.

One runtime can also be stated **twice with two different values**, by two workflows in one
repository. That case does not defeat
[the non-goal ruling](08-the-toolchain-version-is-a-non-goal-and.md#the-toolchain-version-is-a-non-goal-and-the-boundary-is-where-that-is-stated). Nothing
reads either value to decide what to do next, so the disagreement is invisible to every role and is
the project's own to settle inside the commands it already runs; a key would record the
disagreement without resolving it.

**Where a version string lives is a different question, and the answers have two ends.** A project
may carry a declared list of release files — some of them patterns, one a kind the release step
knows how to write, one marked optional — which is
[#36](https://github.com/ragnor-rs/mjolnir/issues/36)'s subject. Or the code is the
artifact, an image is a build product, and a deployment is identified by the commit it was built
from. The two are not in conflict — they are the two ends of #36's axis.
