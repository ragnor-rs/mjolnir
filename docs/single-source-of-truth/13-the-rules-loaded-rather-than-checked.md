## The rules loaded rather than checked

`plugins/mjolnir/scripts/load_the_rules.py`, on three `SessionStart` hooks, one for the rules on how
a session replies and reads, one for where a stated preference is kept and one for the tree rule,
and on a `PostToolUse` hook matched on the tool that enters a tree. It reads a table out of the
surface under each of these subsections' anchors and hands them to the session as context: the
property table of
[schema § 8](../../plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role), the lines
every reply opens with,
[schema § 8](../../plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#where-the-item-stands-said-before-anything-else),
the parts a reply is made of below them,
[schema § 8](../../plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#what-a-reply-says-below-the-opening-and-where-the-rest-goes),
how a citation of the surface is read,
[schema § 11](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-citation-of-this-surface-is-read-through-its-reader),
how independent reads are issued,
[schema § 11](../../plugins/mjolnir/config/schema/14-s11-session-context.md#reads-that-do-not-depend-on-each-other-go-in-one-request),
where a preference the person states is kept,
[schema § 59](../../plugins/mjolnir/config/schema/65-s59-the-practices-a-projects-software-is.md#a-preference-the-person-states-up-front-and-where-it-goes),
and what a shell command may be once the session is standing in its own tree,
[schema § 10](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#what-a-session-standing-in-a-tree-can-run). No
copy of any table lives in the script, and neither do their column names: a row edited on the
surface is a row the next session is handed, and the heading row is read out of the document like
every other row.

The same run holds that every role's own file cites the opening lines, the parts below them and
[what a pass does where it needs a go or meets a held resource](../../plugins/mjolnir/config/schema/03-the-loop.md#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out),
so a rule stated once on the surface is one no role's file has stopped pointing at.

It is also the carrier for the one message a project that states no configuration ever gets, by
[schema § 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-hook-in-a-project-that-states-no-configuration):
where the reader finds no configuration for the event, resolved by that section's rule, no rule is
loaded and the person is invited to write one, with the file to write and the document its keys are
stated in both named. The two answers are exclusive, and the run asserts each against the other.
This script carries that message only because it answers the event the exception is scoped to.

One loader serves every rule, unlike the gates here, which are one script per question: each is a
table in a subsection, read at an event that reaches a writer before it writes, with the same
failure mode. What is held per rule is the assertion — the self-test runs its plants once per
anchor, and asserts that a rule it cannot read leaves the others loaded.

**A context past the harness's limit does not arrive.** The harness puts one hook's context into the
window whole up to 10,000 characters; past that it saves the text to a file and shows a preview of
about 2,000. It was measured on 2026-12-22 on Claude Code 2.1.355 with a probe plugin: 10,000
arrived and 10,001 did not, the count is of characters and not bytes, and two hooks of 6,000 on one
event both arrived, so the limit is each registration's own. One registration for every rule printed
about 12,000. In [the range measured](../configuration-surface/18-the-window-is-a-resource-the-loop-spends.md#how-many-calls-a-request-carries),
every one of this repository's sessions that made a request, those begun earlier and resumed in it
included, read the register table and none of the rules after it, while the self-test, asserting
what the script prints, was green. So the opening event registers the script once per scope, and the
run asserts that each registered call is under the limit with a long tree path in it, that each
prints its own scope's rules from the command line on, that the scopes together carry each rule
once, and that a carrier missing any registration is red. The limit asserts delivery and is no size
budget: a scope that outgrows it takes another registration, and no rule is shortened to fit.

One script runs on two events, and the second carries the tree-scoped rule alone: re-handing the
register on every entry would re-send a rule the session has had since it opened. The matcher is
as load-bearing as the event, the carrier being where a hook is registered
([schema § 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#7-carrier)): this same script under the `Bash`
matcher would fire on every shell call in the session and still satisfy a check that asked only
whether the event named this script, so the suite finds the entry **by its matcher** and requires
that one to call it.

The events were chosen by three probes, each with a random token no session could otherwise know.
A `Stop` answer's `systemMessage` was written to the transcript, rendered to the person, and
**absent from the next request** — so a register reported after a reply changes no text. A
`SessionStart` answer's `additionalContext` was **named back exactly** by the session it opened. A
`PostToolUse` answer's `additionalContext`, on the tool that enters a tree, was named back by the
session that had just entered one, with the tree the harness reported in it. Only the channel that
reaches a writer before the writing can carry a rule.

The rows are rendered as a table because the cells have to be delimited: rendered as
`- Property — required. Not: forbidden`, a session read the last row's third cell as running into
the paragraph after it and quoted the splice back as the rule.

The tree rule — [schema § 10 → What a session standing in a tree can
run](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#what-a-session-standing-in-a-tree-can-run) — is handed over
again when the session enters a tree. Entering is a **tool call**, so `PostToolUse` matched on it
fires then, and the payload carries the tree in `cwd` and in `tool_response.worktreePath`. The
opening event alone does not reach the moment the rule is live: across 25 sessions in this
project's session store handed the tree rule by it, **not one was standing in a tree when it
arrived**; 19 of the 24 that were not the probe session had a call refused as unverifiable in their
tree, 52 refusals in all, each session's first one 134 to 1,030 transcript entries after the rule
and after the session had entered a tree. So the closing sentence is a function of where the
session is standing, not a constant.

`WorktreeCreate` is not the carrier. It fires on the same operation, but `additionalContext` is not
a valid shape in its output, and the invalid answer **fails the worktree creation outright**,
leaving the session in the checkout. A hook that loads a rule must not be able to stop the work;
and that event's payload predates the tree, naming the checkout as `cwd` and the new tree by name
alone. `CwdChanged` did not fire on entering one at all.

Every rule reaches every session, including the ones the tree rule is not live for yet; where the
session is standing decides the sentence, never whether the table arrives. It is read off the
repository, not off a path: a linked worktree's `.git` is a **file** naming a `worktrees` segment,
where the main checkout's is a directory and a submodule's names `modules/`. A tree that reading
cannot recognise — a project whose trees the harness delegates to a hook instead of cutting as git
worktrees has no pointer to read — is told what would make the rule live, rather than nothing.

### What it deliberately does not do

- **It fails open and silently**, which is this script's choice rather than a rule of the
  procedure: failing loudly would interrupt a person over a file they may be mid-edit on. Nothing
  in a session says a rule went unloaded; the gate covers that — the `Rules loaded` run asserts each
  table is found and every row reaches the context, with a planted surface it cannot read.
- **It does not check that any rule was followed.** Nothing reads the reply afterwards for any
  property in § 8's tables, and nothing reads a command before it runs for anything in § 10's — the
  refusal that holds the latter is the harness's own and is not this project's to configure.
- **It cannot tell which role is running**, so every session of a project that states a
  configuration is handed every rule — the safe direction, per
  [#87](https://github.com/ragnor-rs/mjolnir/issues/87)'s ruling.
- **Nothing is handed over when a session *leaves* a tree.** After an exit the live sentence names
  a tree the session has left, so the rule reads as live where it no longer is. That is the safe
  direction: the cost is one plain command per call where a chain was possible, against a refused
  call and a lost round trip in the other direction. The same event is available, matched on the
  tool that leaves.
- **The invitation is repeated once per session rather than once per project.** Nothing is
  recorded about having said it, so a person who is never going to adopt the toolkit in a given
  project reads one line at every session opened there. The alternative is a marker per project,
  which trades that line for a state nobody can see and a message that stops arriving for reasons
  nobody can read.
