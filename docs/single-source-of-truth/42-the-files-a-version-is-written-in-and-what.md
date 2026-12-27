## The files a version is written in, and what a release carrier cannot promise

`plugins/mjolnir/scripts/_release_suite.py --self-test` holds `release.py` to
[schema § 34](../../plugins/mjolnir/config/schema/37-s34-the-files-that-carry-a-version-and-what.md#34-the-files-that-carry-a-version-and-what-cutting-a-release-writes)
and runs in the `Release carrier` workflow, with no credential and no network.

**The module performs the edit.** A role that knew a build file's syntax would be a role per stack,
so the version patterns, the replacements and the file list are a project's and the editing is this
module's — which lets the skill beside it carry no version pattern, no version-carrying path and no
build-file syntax at all. That property is held by a grep over the carrier roots.

**What this repository is a subject of, and what it is not.** `release.carrier` here is `list`:
pointed at this project the carrier reads the current version out of each file the list names.
That reading is all this project exercises — no edit is planted in it — so the suite's behavioural
arms are asserted against trees it builds itself, the position
[the title-form module](41-what-a-pull-request-title-opens-with.md#what-a-pull-request-title-opens-with-derived-once) occupies for a facet
this project does not state at all.

What it holds: the current version read out of each file's own capture; a plan that writes nothing;
an apply that writes every file or none, asserted with the blocked file first *and* second, since a
loop that wrote as it went would get one of those orders right; a file marked optional and missing
skipped rather than erroring, and the same file unmarked stopping the plan with its name; a pattern
matching nothing, and a file carrying two different versions, each a stop naming what it found; one
version written twice moving in both places; a replacement carrying a brace and a backslash written
literally, each of which has a mechanism that would otherwise eat it; the changelog's entry
inserted above the entries, after a preamble, into an empty file and above a file's very first
line; a changelog already carrying the version being cut stopping rather than merging; the
changelog refused with its reason where the project states CI owns it; and the facet's stated
absence coming back as no plan rather than as an empty one.

Two further arms: the report reads each file's current version in a reading mode, so a changelog
already holding the stand-in version a plan is taken against does not read back as unreadable, with
an arm per direction so the mode cannot become a blanket exemption; and the changelog insert keeps
the new heading on a line of its own on a file with no final newline (not `# Changelog## 1.0.0`)
and after a preamble that ends in a single newline.

What the module does not promise it names, by
[schema § 11 → A report names what it could not establish](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish):
atomicity against a crash. The write loop can be interrupted between two files, so what is closed is
a plan that was never going to work being carried out part of the way. No project in this tree
states the facet, so a release cut against one that does is the first exercise of that half.
