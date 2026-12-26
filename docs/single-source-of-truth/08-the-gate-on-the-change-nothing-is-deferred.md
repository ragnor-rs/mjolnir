## The gate on the change: nothing is deferred

The surface rules that a work item is delivered whole — a role that cannot answer a question asks
rather than noting it, and no change merges with an open item against it:
[schema § *Nothing is deferred*](../../plugins/mjolnir/config/schema/03-the-loop.md#nothing-is-deferred). The
completeness statement is **read back, never asserted**: a pull request that says in prose that
everything is resolved is making the same claim the defect makes.

So `tools/check_nothing_deferred.py` counts the items where they were raised — the body, and the
threads the host records a resolution for — and names each one it finds.

| # | Check | Scope | Kind |
|---|---|---|---|
| 0 | The pull request has a body | the change | computed |
| 1 | The body states its open items, once, and the answer is that there are none | the body | forbidding |
| 2 | No thread on the change is unresolved | every thread, following the cursor | computed |
| 3 | No unticked item in the body | the body | forbidding |
| 4 | Every changed file was read, and no deferral marker is on a line this change adds | the diff's added lines | forbidding |
| 5 | No line this change adds names work with no owner | the diff's added lines | forbidding |

Check 1 is *forbidding*, not computed. The heading `Open items` and the answer `None.` are a
grammar the gate publishes, so the check reddens on a reword — `Open questions` is not that
heading and `Nothing outstanding.` is not that answer. That is sound because the gate itself fixes
the grammar; nothing is compared against the text it came from. Making both strings
configuration, in the repository's own language, is
[#51](https://github.com/ragnor-rs/mjolnir/issues/51)'s, and this script is the implementation
that item would call.

The grammar check 1 enforces, in full, since the refusal names the items and not the shape:
an ATX heading whose text is `Open items` at any level, appearing **once**; the section running to
the next heading of any level; and, inside it, nothing but the answer — `None.` or `None`, in any
case, optionally as a list item or emphasised. Blank lines, horizontal rules and single-line HTML
comments are not content. Anything else in that section is an open item and is named as one.

Check 5 reads prose. It holds the same section's statement that the rule binds every artifact a
role produces, a file the change adds a line to among them
([§ *Nothing is deferred*](../../plugins/mjolnir/config/schema/03-the-loop.md#nothing-is-deferred)): a change
whose `Open items` section read exactly `None.`, with no unresolved thread and no marker, can still
ship a deferral as a clause in a document. The body, the threads and the markers are where a
writer defers *knowingly*; prose is where it reads as diligence.

Check 5 reads the unowned half, not the unfinished half: the commonest ways this repository states
a limit honestly appear across nine lines of tracked text, so sweeping those hands a change back
for the candid form of a sentence. What reddens is a line that names no owner for a cure. The forms
themselves are not written down here: the run prints what it found, and this arm would redden on
its own list. The remedy for a hit is usually **deletion** rather than filing: a cure nobody
measured is not a measured gap. The whole-change fixture carries three honest limit lines taken
from lines this repository ships, and widening the arm to the unfinished half reddens it.

Check 2 follows the cursor rather than reading a first page, because a review that ran long is the
change this gate is for. Check 1 reddens a body that lists what it knows is unfinished under a
heading reading as diligence: it carries no statement at all, and the absence is what fails.

This gate holds a token scope, unlike its siblings: they read files in the tree; this one reads a
resolution the host records and an author cannot describe, and the surface's rule that a finding
goes where its resolution can be read back
([§ *Nothing is deferred*](../../plugins/mjolnir/config/schema/03-the-loop.md#nothing-is-deferred)) is only worth
stating if something reads it. The scope is `pull-requests: read`, the narrowest the host offers;
nothing writes; the checkout persists no credential, and the token is handed to the one step that
needs it rather than left in the git config.

On a push the run takes the planted cases alone and says so, there being no pull request to read.

Check 2 is **prospective**. `reviewThreads.totalCount` was zero on every pull request this
repository had before the gate, every earlier review finding being an issue comment, which the
query does not return. A finding now goes in a thread; the scope is not evidence that earlier
threads existed.

Where the host supplies no patch for a file — a binary, a diff over its per-file size limit — that
file is reported unread, per
[schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#2-code-host)'s rule that absence of signal is not
an answer: a marker in a file nothing read is not an absence of markers. Where the host reports
that file *added*, it is read whole from the checkout instead: every line of an added file is a
line the change writes, so the answer is the one the patch would have given. A *modified* file is
never read whole — that would hand somebody else's marker to this change, which is what
[schema § *Nothing is deferred*](../../plugins/mjolnir/config/schema/03-the-loop.md#nothing-is-deferred)'s scope
over the lines a change **adds** exists to prevent. Both directions are asserted, with a third arm
for an added file that is not in the tree, which stays unread rather than reading as empty.

A modified file with no patch gets a second answer before it is reported: the same two commits the
host compared, asked of git in the runner. What comes back is the `+` side of a real diff, so the
scope
[schema § *Nothing is deferred*](../../plugins/mjolnir/config/schema/03-the-loop.md#nothing-is-deferred)
states over the lines a change **adds** is untouched — this is the patch the host declined to send.

Three arms are asserted, over a repository the suite builds so that they hold wherever it runs:
the added lines of a modified file, and *unread* both where the two commits are not known and
where git cannot reach them — an empty answer there would read as a file with nothing added,
against [schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#2-code-host)'s rule. The workflow checks
out the whole history, a one-commit clone carrying neither commit; a run in a tree that cannot
reach them still reports the file rather than passing it.

### What this gate deliberately does not check

- **The closing half of the rule.** No item closes carrying an unresolved item either, and that is
  a tracker write this gate neither performs nor reads. Only the merge half is held here.
- **Whether the answer is true.** `None.` is a claim, and the gate holds that the claim was made
  and that nothing it can read contradicts it. A known cost written into the summary as a feature
  reads as green — the *fidelity* limit.
- **A thread resolved to clear the gate.** Resolution is the host's record of somebody's
  judgement, and the gate reads the record rather than the judgement. Where the author and the
  reviewer are the same person, check 2 is a ratchet against *forgetting* and not a guard against
  *intent*, as check 1's `None.` is: a finding cannot be silently absent, and clearing one is an
  act with a name and a timestamp on it. What closes the rest is a second person, which is the
  `revisit_when` written against `estimate` in this project's own configuration.
- **A finding one pass raised and fixed itself, which is an item in form only.** A thread is how an
  item needing somebody's action is made readable, so a defect found and closed inside a single
  pass has no such item: posting it as a thread *manufactures* one, and where the author and the
  reviewer are one credential the gate is held red on finished work until the writer clears it.
  Such a defect belongs in the commit that fixed it and in the change's own body, which check 1
  reads. A thread is for what a reader has to answer, and the gate cannot tell the two apart.
- **A finding raised as a plain comment.** A comment carries no resolution state anywhere on the
  host, so nothing can report it unresolved — which is why the rule puts a finding in a thread.
  A finding posted where it cannot be read back is a reviewer's catch, and the one real hole in
  check 2.
- **A marker with no colon and no argument list.** A bare `TODO` in a sentence is prose, and it
  sits innocently in this tree — in a comment quoting a status vocabulary, and in this document.
  Sweeping prose for the word is the *quoting* failure. `FIXME` and `XXX` occur nowhere here and
  are carried for the projects that arrive with them.
- **A marker this change did not write.** Only added lines are read: somebody else's marker is
  somebody else's item.
- **A marker in a file that necessarily writes one down.** A closed list of two, not all of
  `tools/` and not every script — a check that forbids a form has to spell that form out, and has
  to plant it to prove the arm fires. The sweep itself is one; the other is the hook holding a
  reply to naming no work the turn does not do, where the marker is one of the forms it forbids and
  its **casing** is the grammar, so the plant has to be written in that casing. Every other file is
  swept, which matters because `tools/` is where further scripts land. Both halves are asserted:
  the whole-change fixture carries a marker in an exempt file and stays green, and a plant puts one
  in a sibling tool and reddens.
- **A setext heading.** `Open items` underlined with hyphens is an `h2` to the host and is not a
  heading to this gate. The residue is narrow and the alternative is a second heading grammar.
- **A pull request that does not exist yet.** Run by hand before one is opened, the gate has no
  answer and says so, and no answer is not green — the surface's rule for an absent run
  ([§ 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#2-code-host)) holds here for the same reason.
- **A thread resolved after the last run.** `pull_request_review_thread` is a webhook the host
  sends and **not** a workflow trigger — a workflow file naming it is rejected whole, as a
  push-event failure with no jobs. So the gate re-runs when a review is *submitted*, which is when
  findings arrive, but not when the last one is *resolved*: that verdict stands until the next
  push, body edit, review or manual re-run. The direction left open costs a re-run rather than a
  false green.
- **A merge between the last run and the button.** The verdict is about the change as the last
  triggering event left it.
