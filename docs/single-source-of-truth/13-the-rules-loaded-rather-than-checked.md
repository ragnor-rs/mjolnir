## The rules loaded rather than checked

`plugins/mjolnir/scripts/load_the_rules.py`, on three `SessionStart` hooks, one for the rules on how
a session replies and reads, one for where a stated preference is kept and one for the tree rule,
and on a `PostToolUse` hook matched on the tool that enters a tree. Two more hooks run it as
[the reminder below](#the-lines-said-again-before-a-reply). It reads a table out of the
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
window whole up to 10,000 characters, counted in characters and not bytes; past that it saves the
text to a file and shows a preview of about 2,000. The limit is each registration's own, so two
hooks of 6,000 on one event both arrive. One registration for every rule would pass it: a session
would read the register table and none of the rules after it, while the self-test, asserting what
the script prints, stayed green. So the opening event registers the script once per scope, and the
run asserts that each registered call is under the limit with a long tree path in it, that each
prints its own scope's rules from the command line on, that the scopes together carry each rule
once, and that a carrier missing any registration is red. The limit asserts delivery and is no size
budget: a scope that outgrows it takes another registration, and no rule is shortened to fit.

Of the two events that hand a table over, the second carries the tree-scoped rule alone:
re-handing the register on every entry would re-send a rule the session has had since it opened.
The matcher is as load-bearing as the event, the carrier being where a hook is registered
([schema § 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#7-carrier)): this same script under the `Bash`
matcher would fire on every shell call in the session and still satisfy a check that asked only
whether the event named this script, so the suite finds the entry **by its matcher** and requires
that one to call it.

Only the channel that reaches a writer before the writing can carry a rule. A `Stop` answer's
`systemMessage` is written to the transcript and rendered to the person, and is **absent from the
next request**, so a register reported after a reply changes no text. A `SessionStart` answer's
`additionalContext` reaches the session it opens. A `PostToolUse` answer's `additionalContext`, on the
tool that enters a tree, reaches the session that has just entered one, with the tree the harness
reported in it.

The rows are rendered as a table because the cells have to be delimited: rendered as
`- Property — required. Not: forbidden`, a session reads the last row's third cell as running into
the paragraph after it and quotes the splice back as the rule.

The tree rule — [schema § 10 → What a session standing in a tree can
run](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#what-a-session-standing-in-a-tree-can-run) — is handed over
again when the session enters a tree. Entering is a **tool call**, so `PostToolUse` matched on it
fires then, and the payload carries the tree in `cwd` and in `tool_response.worktreePath`. The
opening event alone does not reach the moment the rule is live: a session opens in the shared
checkout and enters its tree later, by when the rule is far behind it. So the closing sentence is a
function of where the session is standing, not a constant.

`WorktreeCreate` is not the carrier. It fires on the same operation, but `additionalContext` is not
a valid shape in its output, and the invalid answer **fails the worktree creation outright**,
leaving the session in the checkout. A hook that loads a rule must not be able to stop the work;
and that event's payload predates the tree, naming the checkout as `cwd` and the new tree by name
alone. `CwdChanged` does not fire on entering one at all.

Every rule reaches every session, including the ones the tree rule is not live for yet; where the
session is standing decides the sentence, never whether the table arrives. It is read off the
repository, not off a path: a linked worktree's `.git` is a **file** naming a `worktrees` segment,
where the main checkout's is a directory and a submodule's names `modules/`. A tree that reading
cannot recognise — a project whose trees the harness delegates to a hook instead of cutting as git
worktrees has no pointer to read — is told what would make the rule live, rather than nothing.

### The lines said again before a reply

`load_the_rules.py --remind`, on a `UserPromptSubmit` hook and on a `SessionStart` hook with the
matcher `compact`. While the session holds an item it says the names of the lines a reply opens with,
in the order of [schema § 8](../../plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#where-the-item-stands-said-before-anything-else)'s
table, and that a side question is exempt. The names, and the sentence on what a side question is,
are read from that subsection at each call. What each line carries is not repeated,
the whole table being handed over at every start and compaction.

The first event fires for a typed message and for a background task's notification, and the second
for a compaction, inside a turn or between two. It is silent where the session holds no item, where
the project states no configuration, for a subagent, and on anything it cannot read. It always ends
with exit 0: exit 2 on `UserPromptSubmit` rejects what the person typed.

The text stands before the reply in each case: beside a typed message, between a background task's
notification and the reply it starts, and after a compaction inside a turn, where the session goes
on with no prompt. That is shown for headless sessions; for an interactive one it is not
established.

It costs one process for each prompt and each compaction, and none for a tool call. On
`UserPromptSubmit` it runs in parallel with the run log's hook. It parses no configuration and loads
no configuration reader, which the run asserts.

The run holds four properties, each by one function that passes on the real reminder and reddens on
a planted one: every moment gets it, none is given where none is due, no line is copied, and no
failure of it blocks.

### What it deliberately does not do

- **It fails open and silently**, which is this script's choice rather than a rule of the
  procedure: failing loudly would interrupt a person over a file they may be mid-edit on. Nothing
  in a session says a rule went unloaded; the gate covers that — the `Rules loaded` run asserts each
  table is found and every row reaches the context, with a planted surface it cannot read.
- **It does not check that any rule was followed.** Nothing reads the reply afterwards for any
  property in § 8's tables, and nothing reads a command before it runs for anything in § 10's — the
  refusal that holds the latter is the harness's own and is not this project's to configure.
- **It cannot tell which role is running**, so every session of a project that states a
  configuration is handed every rule — the safe direction.
- **The reminder judges no reply.** Whether a message was a side question is the session's to say.
  How often replies open with the header is read by `session_figures.py openings`, over a range.
- **A session keeps the hooks it started with**, so an edit to them reaches the sessions started
  after it. One whose hooks pass `--remind`, over a checkout moved to a loader that does not know
  it, has its prompts rejected, that loader ending with exit 2 on an argument it does not know.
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
