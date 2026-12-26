## What it deliberately does not check

An unstated limit reads later as coverage, so every section of this document states its own.

- **Fidelity.** Whether a document's paraphrase still matches the section it cites is the
  *quoting* kind. No check here attempts it; it stays a reviewer's job, which is why a document
  paraphrases as little as it can and cites instead.
- **A document's audience and register, and a role value the document gives nothing to hold.**
  Check 0 gives every document a *role* — explains, records or carries procedure — and a role bounds
  what a document may **state**, never who it is written for or in what register. The front page's
  own reader is stated in
  [README § Who this page is written for](../../README.md#who-this-page-is-written-for), as a
  convention of this repository, and held by nobody; nothing configures it, the README not being
  one of the artifacts
  [schema § 8](../../plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#8-language-register-audience--per-artifact-not-per-project)'s
  map names. By
  [schema § What the procedure models](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)'s
  test this is the boundary, not a missing facet: no role reads a document's audience to decide
  what to do next. What a file's prose **is** held to is
  [§ The file-prose floor, retired](18-the-file-prose-floor-retired.md#the-file-prose-floor-retired), and a floor is not a register.
  Measured on `docs/working-on-the-toolkit.md`: setting its role to `procedure` leaves every check
  green, because the checks that discriminate on a role read a binding statement or a citation of
  the surface and that document carries neither. The entry itself is held by check 0 either way.
- **Issue state.** Check 3 resolves the *form* of a work-item cell, not whether that issue is
  still open. Reading the tracker needs a token scope, and per
  [#50](https://github.com/ragnor-rs/mjolnir/issues/50) this workflow is granted none: its
  `permissions` are empty and the checkout is told to persist no credential. A ruling whose work
  item landed without its outcome moving into the schema is caught by a reader, not by the gate.
- **A binding marker that does not open a line.** Check 4 reads a statement as one that **opens** a
  line, optionally as a list item: mid-sentence the marker is prose *about* a rule. So a rule
  written mid-line in a document that may not state one passes. A marker-anywhere grammar reddens
  on every sentence that merely *mentions* the marker, the *quoting* failure, which makes the
  line-start form the sound one. A table cell is excluded by a separate condition, so the residue
  there is a reviewer's.
- **A link with no anchor on it.** No check of this script reaches a link that names no heading,
  such as a README row pointing at a carrier directory. [The documents run](53-the-documents-against-the-graph-the.md#the-documents-against-the-graph-the-forbidden-list-and-their-own-blocks) holds it,
  resolving every relative link in a governed document against the index ([`schema.md § 38 → A
  link
  resolves`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#a-link-resolves-to-something-the-repository-holds)).
- **A markdown file no role claims, on either end of check 8.** That check holds a link whose
  target is already in the role map, so a citation into an untracked document, or out of one, is
  skipped in silence. It reddens when its own set empties, so a tree whose documents stopped
  citing each other is reported. Two fragments are accepted without being resolved, by both
  citation readers: `#L12`, a fragment the host answers and no heading carries; and an absolute
  address, which names a **ref** this tree has not got.
- **What the remaining cells of
  [the table of checks](02-the-three-kinds-and-why-one-of-them-is.md#the-three-kinds-and-why-one-of-them-is-absent) say.** Check 9 holds each row's number and its name
  against the script's list. A row whose scope or kind has gone stale reads correctly to it. A row
  carrying no name cell is refused rather than compared.
- **What the front page *says* about a carrier.** Check 11 holds membership of its two lists in
  both directions and nothing else: the sentence beside a carrier is held by nobody. The order of
  either list is not held, the page being an advertisement rather than an inventory in a fixed
  sequence. Its subject is this repository's own carriers; an adopting project's page is outside
  every glob this gate walks. The carrier reading is keyed on the skills directory, every carrier
  this plugin ships being a skill there.
- **The schema's own section numbers, and whether a `(44)` in prose names the ruling it means.**
  Check 12 holds the rulings table and no other numbered sequence: the surface's `## N.` headings
  sit in the same position and were scoped out when the item was filed. The order of the rows is
  not held, only the set, since a reference resolves by number rather than by position. A reference
  to a ruling that exists but is the wrong one reads correctly to it — that half is a reader's.
- **A heading inside a region the citation scan skips and the heading scan does not.** The two
  scans share one fence walker, so a fenced block is the same bytes to both, under either
  delimiter and at any delimiter length. What remains is the rest of what *shows* markdown —
  an HTML comment, a code span — which the citation readers skip and the heading reader does not, so
  an anchor that is not a heading is citable there and no check refuses a citation of it.
- **A citation inside a four-space code block, which both checks read as live.** Four spaces is a
  code block only where it is not a list continuation, and without a list parser such an arm
  drops live citations written as continuation lines of nested list items. A fenced example is
  the form to use in these documents; an indented one is read as a citation.
- **Every script in the tree, this gate's own included.** The globs reach markdown, so a module's
  comments are not held to citing the surface, measured in the footprint, or read for an outcome.
  A carrier's own text is strict and the `scripts/` beside it is implementation, as in the names
  sweep. A rule a module's comment states is a rule no mechanism holds to one authority.
- **Whatever is not committed.** Every check here reads the working tree, which is not what a
  commit takes: edits verified green and then left out of the commit give a verdict about a tree
  that never landed. The host's own run closes it afterwards; nothing here closes it before.
- **Key subtrees.** Check 5 holds the top level only, so a key inside a block is this check's blind
  spot whether or not the surface declares it. What holds one instead is the reader, which reports
  a configured key the surface declares nowhere at any depth
  ([schema](../../plugins/mjolnir/config/schema/02-the-file-itself.md#a-key-the-surface-declares-nowhere)), and its own
  suite asserts this project's configuration and every example carry none — a line in
  `unavailable` rather than a red build. A deeper comparison here needs one exception per tracker
  kind, since every configuration
  lacks every other kind's block by design
  ([§ 3](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#what-each-kinds-block-carries)). The reader refuses
  a block that omits a key its own kind requires, at configuration time, which answers nothing
  about an undeclared key.
- **Every `yaml` fence on the surface is a declaration to it**, and it cannot tell one that states
  the key set from one showing what *not* to write. A counter-example block would make every
  configuration refuse for lacking the key it warns about. There is no such block; the surface
  carries a marker convention for a fence's own reader, which is where a fix would go.
- **Issues and pull requests.** Not from *this* workflow, for the reason under *Issue state*
  ([#50](https://github.com/ragnor-rs/mjolnir/issues/50)); [the gate on the change](08-the-gate-on-the-change-nothing-is-deferred.md#the-gate-on-the-change-nothing-is-deferred) reads that
  store with a scope of its own. Why the documentation names no other project is
  [#19](https://github.com/ragnor-rs/mjolnir/issues/19)'s, and why it describes none is [ruling
  104](../divergences-and-rulings/10-4-the-rulings-part-7.md#104-a-fault-of-mjolnirs-met-in-another-project)'s.
- **Configurations outside the globs.** A configuration added where `CONFIG_GLOBS` does not look
  is skipped. The guard asserts only that each glob matched something, which catches a moved
  directory but not a new one somewhere else.
