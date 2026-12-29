## An artifact states what is true now: held on the lines a change adds

`tools/check_no_audit_trail.py --self-test` runs in the `No audit trail` workflow with no
credential, but not with no network: the base derivation reads the remote's advertised default
where the checkout records none, so a run whose base branch the host did not state can reach
`ls-remote`. The rule is
[schema § The loop → An artifact states what is true now](../../plugins/mjolnir/config/schema/03-the-loop.md#an-artifact-states-what-is-true-now)
— the check is narrower than the rule on the lines a change adds, in the directions the list below
names, and wider than it under `docs/`.

What it holds: the lines this change **adds** to tracked markdown, read off a diff against the merge
base with the branch the change is **against** — the base the run states where it states one, and
otherwise `_git_refs.integration_branch`, the one derivation this repository has for which branch
that is. A base that resolves to this change's own head is refused rather than read as nothing
added, which is the state a checkout with no remote lands in. Table rows are in scope: the habit
lives in an ordering document's argument column. A document's fenced blocks and frontmatter are
out, and so is
any marker **shown** rather than used — an inline-code span or a quoted run — because the section of
the surface that states this rule has to spell out every form it forbids, and so does the check.

**Every document under `docs/` is read whole, old lines included, whoever wrote them.** What is set
aside is what the reading of an added line sets aside: fenced blocks, frontmatter, code spans and
quoted runs, except that a commit is refused inside a code span too. A paragraph is read as one
text, so a form broken over two lines is refused like one on a single line. No history of any kind
is admitted there: a date, a commit, an issue or a pull request, the version a test ran on, a
measurement told as an event, an account of who ruled what, and a former state are each refused.
What was tested, and what it showed, goes on the pull request. A limit or a reason learned from a
measurement stays, stated as a present-tense fact, and a sentence saying what something is measured
in or used to do passes. The target of a link inside the tree is not read, since an anchor carries
its section's number. The target of a link outside it is, in both of markdown's forms. A tree
holding no document is refused rather than read as clean.

On a push the run takes the planted cases and the documents, and says so, a push carrying no added
lines.

The kind is **forbidding**, not computed, and the run says so in its own output. On the lines a
change adds, three shapes are matched: a dated record of a pass, a figure stated beside a former
value, and a clause whose subject is the pass before this one. The fourth shape the rule names — a
per-pass paragraph appended where a line should have been overwritten — is held only insofar as it
carries one of those three markers.

It plants both sides, and the run prints what it planted. The green plants are of two kinds. An
**exclusion** is something the check sets aside — the lines a change did not write, a marker shown
in a code span or a quotation, a document's frontmatter, a fence shown inside a longer fence — and
each is verified by **disabling that exclusion** and watching its plant redden. An **omission** is a
shape the grammar simply does not carry — a landed record, a dated measurement, today's figures
beside today's date, a release heading, a role's instruction about the pass before it, all of them
outside `docs/` — and there is nothing to disable: what those plants assert is that the grammar
stays narrow, and each of them reddens the moment the vocabulary grows.

### What this check deliberately does not hold

- **A project's ordering document.** It lives outside every
  tree — § 12's carrier resolves it, as § 26's destination port resolves the day log — so no diff
  reaches either, and a check on the gate cannot read a file the gate never sees. What holds the
  rule there is the close-out role, whose own text carries the forbidden forms for that reason.
  The day log is not a second gap: its content **is** an account of work, which the rule's own
  carve-out for an artifact the procedure exists to produce covers.
- **A work item body, a pull request body or a review comment.** Those surfaces are not files, as
  for the width check. The nothing-deferred gate does read a body, but this grammar is lexical, and
  a body is where an author's own account of a pass is most likely to be what was asked for.
- **A record phrased without any of the markers.** The shapes are lexical, so a paragraph narrating
  a pass in words the grammar does not carry passes. Two words the shapes are commonly phrased with
  are held only in compound forms: `was` and `corrected` occur constantly in honest prose — `the
  divergence was 71 lines`, `the finding was corrected under the same item` — and a sweep for the
  bare words hands a change back for the honest form of a sentence. What is read instead is `(was
  …)`, a `Was:` label, `down from`, `formerly` and `previously` before a figure, and a pass as the
  subject of a clause. `pass` and `audit` are out of the dated-pass vocabulary for the same reason:
  a sentence saying that the gate passes on every document as of a date, and one saying that an item
  landed on a date as the audit-trail rule, would both redden, the second turning this rule's own
  name against the landed-record carve-out.
- **Anything that is not markdown.** A Python docstring narrating a pass is prose a reader reads,
  and nothing here holds it: a comment is annotation on code rather than a document somebody opens.
- **Whether an ask happened.** The rule's exception is the person running the role asking for
  history, and no gate can see the asking. A dated record somebody asked for and one nobody asked
  for are the same lines, so the check reddens on both and the remedy for the first is the person
  saying so.
