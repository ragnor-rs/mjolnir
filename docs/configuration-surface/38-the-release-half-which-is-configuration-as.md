## The release half, which is configuration as data

Turning landed work into a released version is a role of its own, not the deploying role's terminal
third; the facet is
[`schema.md § 34`](../../plugins/mjolnir/config/schema/37-s34-the-files-that-carry-a-version-and-what.md#34-the-files-that-carry-a-version-and-what-cutting-a-release-writes).

A deploy names a target environment and is refused without an explicit go for a live one; a release
names a version and is refused without landed work to carry it. Different preconditions alone do not
make two roles; what each carries decides it.

| | what it carries | what it invokes |
|---|---|---|
| the deploy | a **target**, as procedure | the project's own command, a dispatch, or an act handed to a person |
| the release half | a **version**, as **data** rather than as procedure | an ordered file list, a changelog insert, a tag and a publish |

The deciding fact is the second row's middle cell. Most process facts are prose a role performs;
this one is an ordered list of `(path, kind, pattern, replace, optional)`, so what varies between
projects is a file list, which
[`schema.md § What the procedure models`](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)
makes configuration.

`development` and `announce` each close a gap a cut leaves on its own
([the first](#the-development-version-and-the-gap-it-closes),
[the second](#the-announcement-and-the-gap-it-closes)).

### The three switches, and the one of them that is not a key

Three switches sit beside the file list: whether the release has a user-facing audience, whether it
publishes packages, and whether CI owns the changelog. The audience is not a key: the audience and
register of an artifact a role writes are
[`schema.md § 8`](../../plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#8-language-register-audience--per-artifact-not-per-project)'s,
per artifact.

`changelog_ci_owned` changes what the procedure does: a role that wrote a file CI also writes
produces a conflict on every release. It is a project's statement about ownership, not a reading of
the file, because a changelog CI writes and one nobody writes look identical in a tree:
[`schema.md § 34 → The changelog CI owns`](../../plugins/mjolnir/config/schema/37-s34-the-files-that-carry-a-version-and-what.md#the-changelog-ci-owns-which-inverts-the-role).

`publishes_packages` decides whether the release is the person's act, the only test
[`schema.md § The loop`](../../plugins/mjolnir/config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)
admits for an ask — the reasoning behind handing a deploy's act to a person where it spends a
version for ever. The tag is not what the ask is about, since a tag can be moved and a published
artifact cannot:
[`schema.md § 34 → What a release publishes`](../../plugins/mjolnir/config/schema/37-s34-the-files-that-carry-a-version-and-what.md#what-a-release-publishes-and-what-this-section-does-not-carry).

### The optional flag, and the default that inverts § 33's

`optional` is there because a listed file may not exist in a given project, and a release that
errors on it cannot be cut.

Its absent reading is the strict one, the opposite of `not_live`'s. There, a key read as absent
would make a live target not live, silently; here, a file a project does not have and did not mark
stops the release with the file named, which is loud. See
[`schema.md § 34 → The files a version is written in`](../../plugins/mjolnir/config/schema/37-s34-the-files-that-carry-a-version-and-what.md#the-files-a-version-is-written-in-and-the-two-kinds-of-edit),
and for the deploy side
[`schema.md § 33 → Which target`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#which-target-and-what-makes-one-live).

A project's own tool may spell a named capture in another dialect, and the expression here is the
carrier's engine's — the rule
[`schema.md § 8`](../../plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#8-language-register-audience--per-artifact-not-per-project)
states for a branch slug. The expression is compiled at the load, so a dialect mismatch is refused
where it is written.

### What the ordering buys, and the one guarantee the carrier does not make

The edit is all of it or none of it: a release with half its files bumped is worse than a release
not cut, because the half that moved is what every later reader believes. Edits that run in sequence
give no such guarantee, since a failure part way leaves the tree mixed:
[`schema.md § 34 → The files a version is written in`](../../plugins/mjolnir/config/schema/37-s34-the-files-that-carry-a-version-and-what.md#the-files-a-version-is-written-in-and-the-two-kinds-of-edit).

The carrier does not promise atomicity against a crash, and its report says so: the write loop can
be interrupted between two files. What is closed is a release that was never going to work being
carried out part of the way.

Which work a release carries is read by
[`schema.md § 33 → The batch`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#the-batch-and-the-two-ways-of-assembling-one-that-are-wrong)'s
rule, not a second command ([the reading
above](36-what-a-deploy-role-has-to-do-and-what-its.md#the-batch-and-the-two-assemblies-that-lose-an-item)); closing whatever the release
corresponds to is the grouping axis's question.

### The development version, and the gap it closes

An adopting project resolves the plugin from the marketplace's working tree rather than from a tag.
So where the files still carry the version cut, code developed after the release reports itself as
the release, and nothing tells the two apart.

`development` is optional and absent by default, so a configuration that omits it has the version
cut written and nothing after it. The suffix goes inside the capture because only a capture is what
a cut reads the current version out of:
[`schema.md § 34 → The development version a cut is followed by`](../../plugins/mjolnir/config/schema/37-s34-the-files-that-carry-a-version-and-what.md#the-development-version-a-cut-is-followed-by).

### The announcement, and the gap it closes

A release can have a reader outside the build, and a changelog is written for one inside it. Without
`announce`, a version is tagged with a changelog section of its own, and neither the readme nor the
host shows a visitor that anything has been released.

Each key is one a step has to be told. The readme, the images' directory and the changelog are paths
of the project's; the command that draws the images is its own, since what a screen of its product
is, no carrier knows; the tag's format is the project's too, and it is the only place this surface
reads one. Whether the host has pages is not a key:
[`schema.md § 2 → A release page on the host`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#a-release-page-on-the-host)
reads it off `host.kind`. The three parts are
optional apart, so a project whose front page is elsewhere states the page alone:
[`schema.md § 34 → A release announced to a visitor`](../../plugins/mjolnir/config/schema/37-s34-the-files-that-carry-a-version-and-what.md#a-release-announced-to-a-visitor).
