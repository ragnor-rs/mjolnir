## 38. The documents a project holds to a checkable property

```yaml
documents:
  carrier: list | none             # required; absent_reason
  files: ["*.md", "docs/**/*.md"]  # required_when: documents.carrier = list
  entry_points: ["README.md"]      # required_when: documents.carrier = list
  graph:                           # required_when: documents.carrier = list; `[]` restricts none
    - document: "docs/architecture.md"
      named_as: "architecture"               # how prose names it, where that is not its path
      may_name: ["docs/requirements.md"]     # the enforced row; `[]` may name nothing, `null` unenforced
      derived_from: ["docs/requirements.md"] # optional; held acyclic, never read against the text
  forbidden: []                    # required_when: documents.carrier = list
  quoted: []                       # required_when: documents.carrier = list
  exempt_targets: ["site/**"]      # link targets the build writes and no index holds; omitted, none
  copied_words: 12                 # optional: fewest shared words a copy is named at; absent, off
  box_diagrams:                    # optional: absent holds no diagram, as today
    held: true                     # a boolean; `false` holds no diagram
    exempt: []                     # `[]` where no block is exempt
  budget:                          # optional: absent refuses no size, and the run prints the footprint
    chars_per_token: 4             # the characters one estimated token stands for
    classes: []                    # one entry per class of file held to a target; refused under none
    baseline: []                   # each file and unit over its target, a recommended ceiling at its size; refused under none
    reseed: "…"                    # retired: accepted and read by nothing
    always_loaded:                 # required where no class is stated
      frontmatter: []              # globs whose leading frontmatter every session is handed
      rules: ["CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md", ".claude/rules/**/*.md"]  # handed whole
      commands: []                 # commands whose output every session is handed
      tokens: 6000                 # the ceiling, recommended and never refused
      target: 3000                 # recommended and never refused
  rules_files:                     # read whatever the carrier; a start over the ceiling is refused
    ceiling: 150000                # default; characters one rules file holds, its imports counted
    on_demand: 40000               # default; characters one rules file loaded on demand holds
  absent_reason: "…"               # required where the carrier is none
```

The vocabulary an entry of `graph` and of `forbidden` draws on, stated under the key it belongs to —
the device [§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes) and
[§ 34](37-s34-the-files-that-carry-a-version-and-what.md#34-the-files-that-carry-a-version-and-what-cutting-a-release-writes) already use, because a
member of a list sits at no path a marker can reach:

```yaml
documents:
  graph:
    document:     "<the document, relative to the code root>"
    named_as:     "<an expression a mention of it matches, where prose does not use its path>"
    may_name:     ["<each document this one's text may name>"]
    derived_from: ["<each document this one's content flowed in from>"]  # may be left out
  forbidden:
    pattern:        "<the name or pattern that may not appear in a governed document>"
    reason:         "<what its appearance would mean>"
    stable_because: "<what keeps the forbidden thing from being reworded into something else>"
    covers:         ["<a glob of governed documents the entry holds>"]  # omitted where it holds every one
    exempt:                                                             # omitted where none is exempt
      glob:   "<a glob of governed documents the entry does not hold>"
      reason: "<why a document it matches may carry the forbidden thing>"
  quoted:
    sentence: "<the sentence quoted back at the document it came from>"
    document: "<the document it is quoted against>"
  box_diagrams:
    exempt:
      document: "<the document the block is in>"
      block:    "<an expression the fenced block's own text matches>"
      reason:   "<why this block is not held to the alignment rule>"
  budget:
    classes:
      name:        "<what the class is called, unique among the classes>"
      files:       ["<a glob of tracked files the class holds>"]
      lines:       "<a file's target in lines; omitted, no file target>"
      tokens:      "<a file's target in estimated tokens; omitted, no file target>"
      unit_lines:  "<any one unit's target in lines; omitted, no unit target>"
      unit_tokens: "<any one unit's target in estimated tokens; omitted, no unit target>"
    baseline:
      file:   "<the file, relative to the code root>"
      unit:   "<the anchor of a `##` or `###` unit of it; omitted where the entry is the file>"
      lines:  "<the ceiling in lines>"
      tokens: "<the ceiling in estimated tokens>"
    always_loaded:
      commands:
        command: "<the command, run from the code root>"
        input:   "<what it reads on standard input; omitted, nothing>"
```

This states what a project's prose documents are held to. It declares no document's content, no
heading, no wording and no style, each being
[the boundary](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)'s middle column read
against prose: what varies between projects is a graph, a file set and a list of names, which is the
shape [§ 34](37-s34-the-files-that-carry-a-version-and-what.md#34-the-files-that-carry-a-version-and-what-cutting-a-release-writes) is carried on —
each of the three is data.

This is a facet and no further leg of [§ The loop](03-the-loop.md#the-loop). Nothing is added to that list, no
`carriers` key answers for it and no role enters it: what is carried is a block of configuration and
the check that consumes it, which is the shape [§ 15](18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded),
[§ 16](19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran) and
[§ 20](23-s20-the-sections-a-pull-request-body-must.md#20-the-sections-a-pull-request-body-must-carry) already have. A role would have to be on the
closed list, and [§ 36](39-s36-a-skill-that-is-no-leg-of-the-loop-and.md#36-a-skill-that-is-no-leg-of-the-loop-and-why-none-is-carried-here) would
refuse it.

### The three kinds of check, and the one that is admitted with a warning

Two kinds work and one does not. A project states which of its own rules are forbidding and which
sentences it quotes, and the kind each check is decides what its green is worth.

| the kind | what it holds | when it is sound | what it fails on |
|---|---|---|---|
| **computed** | the property is **derived** — a table's cells counted, a link resolved, a codepoint looked for | always, the derivation being independent of how the document is worded | nothing a reword reaches; this is the kind the facet's own checks are |
| **forbidding** | a name or a pattern **must not appear** | where the forbidden thing is stable — a deleted module's name, a word a rule bans | a forbidden thing that was renamed rather than removed, which is what `stable_because` is asked for |
| **quoting** | a sentence is **quoted back** at the file it came from | ⛔ **never** | it goes red on an innocent reword, and green when the claim is reworded into its opposite |

A quoted sentence is compared with the whitespace flattened on both sides, because a document is
wrapped: a sentence that is there spans a line break, and a raw comparison reports it gone — which
this kind then reads as the claim having been reworded away.

⛔ **A `quoted` entry is admitted and warned about, rather than refused.** Both failure modes are
named in the warning, because the one that matters is invisible: a project that has written one is
told that its green says nothing about the claim, not that its configuration is malformed. Refused
outright, a project already carrying such a check could not state what holds its documents at all,
and the check would move back out of the facet into a script nobody compares against it.

The kind is stated and never derived from what the entry looks like. A pattern and a quoted sentence
are the same string to a reader.

### Which documents a forbidding entry holds

A forbidding entry holds every governed document unless it states otherwise, in one of two ways.
`covers` narrows it to the governed documents its globs match; `exempt` lists globs the entry
does not hold, each with the `reason` a document it matches may carry the forbidden thing. A
document that defines a ban names the banned thing, so an entry with no scope fails the very
document that states it.

An entry stating neither key holds every governed document, and that is the whole of the default.
The globs are the governed set's own (`*` stops at a separator, `**` crosses one), and a document an
entry holds is one `covers` matches, or any governed document where `covers` is omitted, and no
`exempt` glob matches.

⛔ **A scope matching nothing is a red, not a scope that holds nothing.** A `covers` glob that
matches no governed document, an `exempt` glob that matches no document the entry would otherwise
hold, and exemptions that together take out every document the entry covers are each reported by the
check. An exemption carries its reason, and `covers: []` and `exempt: []` are refused at load: an
empty `covers` would hold no document while reading as holding some, and the absent key is how an
entry says it holds every one or exempts none.

### The two edges, and which of them is enforced

A governed document needs no row. The links of one that has none are read from its own text, so a
new document, or a new link between two, is no edit of the configuration. ⛔ **A row exists to
restrict what one document may name.** What is given up is stated here because no run can report
it: a link nobody intended is reported only where the document carrying it keeps a row.

`derived_from` records where content flowed in, and is never checked against the text. A document
that does not name what it was built from is correct, so the edge obliges no citation, and a row
may leave the key out. Where it is stated it is a list, never `null`, each entry is a governed file
that is there, and the edges stated stay acyclic.

⛔ **`may_name` is what is enforced, and it is enforced in both directions**: a document may name
only what its row allows, and it must name all of it — without the second,
a row stating an edge the text dropped stays green for ever.

An empty `may_name` row may name nothing at all: a filename appearing in such a document is an edge
running the wrong way.

`may_name: null` is a third state: the row states something else about the document, its spelling
for one, and restricts nothing. `[]` is a decision that this document may name nothing; `null` is
the absence of a decision, and the run reports how many rows carry it. Where some governed document
has no row, the links of a `null` row are read from its text as a rowless document's are, and where
no row is enforced a document with a `null` row that nothing reaches is not reported, which the run
says. Where every governed document has a row and every row is `null`, no link is read and the run
says that the two edge checks and reachability hold nothing.

How a mention is recognised is `named_as`, and a path is only the default. A project may refer to
its role carriers by slug and never by filename, and every row of its graph would otherwise read as
an edge the text dropped. A row stating `named_as` is matched by that expression instead; a row
stating none is matched by its path, at a path boundary, and a link to it resolves either way.

The default form requires a path boundary. Where a root `CLAUDE.md` stands beside a `tech/CLAUDE.md`
and an `a_site-CLAUDE.md`, a plain substring test reports an edge to the root file from every
document that names either of the others. The boundary tells all three apart, so no key is declared
for them.

The links a machine walks are read from the documents, and a restriction a person decides is read
from the configuration, so neither is written twice.

⛔ **A row is about a governed file.** A row whose document moved or was deleted is a stop, since
every assertion over it would otherwise report green, and so is a governed file that cannot be read.
An edge, a quoted sentence or a diagram exemption names a governed document, with a row or without.

Every governed document is an entry point or reachable from one, by the edges a row lists or, where
a document has no row, by what a reader of its text can follow: each link
[the link check reads](#a-link-resolves-to-something-the-repository-holds), and a document named in
prose, its path in a code span included. A link or a name inside a comment or a fenced block reaches
nothing. A document nothing names and nothing addresses is a document no reader arrives at, and a
new store of prose nothing links to is a stop by this rule. The one exception is the `null` row
above.

`entry_points` is a list and not one root. Reachability from a single document is false of a set
whose members are addressed by name from outside the prose: this repository's role carriers are each
named by the harness that loads them and by no document. Every document declared an entry point is
one nothing has to name, so a project that declares them all has turned the check off and can read
that off its own configuration.

A role carrier's reference file is that carrier's own procedure, not an entry point: it sits
directly under the carrier's `references/` directory, and the carrier names it with the condition a
run reads it on, which is the edge that reaches it.

### The property a renderer reads differently from its author

A document's own block structure is held, as a computed check. The defect is the absence of a
delimiter row under a line that begins a table, so there is no name and no pattern to ban.

| what is held | what the defect renders as |
|---|---|
| a table's rows agree about how many cells they carry | a row short of a cell silently takes the next column's value |
| an escaped `\|` is a cell's own character, and the closing `\|` is optional | ⚠️ neither is a defect: both were measured reported as ragged rows that render exactly as written |
| a line of pipes has a table above it, or a delimiter row under it | a row separated from its own table by a blank line renders as a paragraph with its pipes showing |
| no document leaves a fence open | everything after the opening is read as code, and every check over that text stops seeing prose |

On this repository, a ruling appended after the blank line that ends a table was answered
`<p>| 32 | … |</p>` by the host's own renderer while every check over that document was green.

### A link resolves to something the repository holds

Every relative link in a governed document resolves, as a computed check: the target against the
index, and a fragment against the headings of the document it lands in. A link to a file that is
gone and a link into a heading that was renamed each render as a working link, and no other check
here reads either.

| what a link carries | what it is held to |
|---|---|
| a relative path, or one opening with `/` for the repository's root | a file, or a directory above one, that the index holds — ⚠️ the index and not the disk, since a file nobody added is a target the host does not serve |
| a fragment, on a markdown target or on none | a heading of that document, slugged the way the host slugs it with its `-1` suffix on a repeat, or an anchor the document writes |
| an address with a scheme, or one opening with `//` | ⛔ nothing: it is **not fetched**, since a network read would make the verdict a fact about the day the run happened |
| a line range, or a fragment on a file that is not markdown | nothing: the host answers both and no heading carries either |

A destination a renderer shows rather than follows is not a link — one inside a fence, a code span
or a comment — since prose that documents a link's own syntax would otherwise be refused.

`exempt_targets` names the targets a link may reach that no index holds, as globs: a file the build
writes is the case it exists for. It may be omitted, which defaults to *nothing exempt*, the
strictest reading available. A project that states nothing is held on every link.

### A box diagram's edges, held where a project turns the check on

A diagram drawn in box characters is held to its own alignment, as a computed check. The defect is a
corner or a junction whose arm meets nothing — a box's right edge one column off from the corner
above it, a horizontal run that stops short of the corner it was drawn to — and it is no name and no
pattern, so no forbidding entry can express it.

| what is held | what is not read |
|---|---|
| every **junction** — a character carrying both a horizontal and a vertical arm: a corner, a tee, a cross — is red where an arm lands on a space, past the block's edge, on either column of a wide character, or on a line that does not reach back | a straight run (`─`, `│` and their dashed and heavy forms) and a half line, either of which may end where the drawing does; and an arm landing on text, which is a line drawn to a label — `tree`'s own output puts each nested `└` under the first letter of its parent's name |
| inside a fenced block that carries a box-drawing character at all | a block drawn only in ASCII (`+`, `-`, `\|`), and a box character written in running prose |
| columns measured by **display width**: a wide character counts two, a combining mark or a format character counts none, and a tab advances to the next multiple of eight | a character's code point count, which is what a misaligned box is usually drawn against; and an ambiguous-width character's East Asian rendering — `→`, `▶` and the box characters themselves count one, as a terminal outside an East Asian locale draws them |

The red names the line and the column of the junction, and what its arm met. It may be a vertical
line one column to the side of the tee or corner it hangs from, or a bracket's end pointing at the
gap between two words. A `tree`-shaped listing whose lines meet is not red.

Which character is a junction is read off the character's own Unicode name and never listed: the
box-drawing block names each character by its arms — `UP`, `DOWN`, `LEFT`, `RIGHT`, and `VERTICAL`
and `HORIZONTAL` for the pairs — so a light, heavy, double, arc or mixed form is read by the same
rule.

The check is the project's to turn on, by `box_diagrams.held: true`, and a project that states no
`box_diagrams` block holds no diagram — a key directly under `documents` that is not required, as
`exempt_targets` is, since a required key would refuse every existing configuration for a check none
of them asked for. `held: false` and the block absent are the same answer, and the run says no
diagram is held rather than reporting the diagrams as aligned.

A block is exempted by a row of `exempt`, and the row names the block by its own text — an
expression searched in the fenced block's content, inside the document the row names — never by a
line number, which every edit above the block moves. `reason` is required, for `forbidden`'s reason:
an exemption whose reason nobody wrote down is one nobody can tell from a misaligned diagram
somebody silenced.

⛔ **An exemption that matches no block is a red, and so is one whose expression does not compile.**
The first would silently cover whatever is drawn there next; the second can never be evaluated,
which is never *matches nothing*.

### A document's size, held against a budget the configuration states

A file that grows is read against a budget, as a computed check, where a project states `budget`,
and the run prints every size above it as recommended. A footprint printed on every run with no
target beside it said nothing about which file had grown past what the project wants.
⛔ **Every size is the configuration's, and the check carries none.** A number written in the check
would be a judgement copied out of the place a project states it.

The budget is on **files**, read from the tree, where every value is readable. The window a session
spends is held to its own threshold, which [§ 11](14-s11-session-context.md#the-window-a-session-spends-read-while-it-fills)
states and a hook reads as it fills.

| what is measured | how |
|---|---|
| a file | its text after a leading frontmatter block, in lines and in estimated tokens |
| a unit | a `##` or `###` heading's own text, down to the next `#`, `##` or `###` heading, named by the anchor the host gives the heading, its `-1` suffix on a repeat included |
| an estimated token | the characters divided by `chars_per_token`, rounded down |
| the always-loaded total | the frontmatter of every tracked file `always_loaded.frontmatter` matches, the whole of every [rules file](#the-rules-files-every-session-is-handed-whole) `always_loaded.rules` matches, and what each `always_loaded.commands` entry prints, run from the code root with its `input` on standard input, summed and estimated in tokens |

A **class** names the tracked files it holds and a target for each: `lines` and `tokens` for a whole
file, `unit_lines` and `unit_tokens` for any one unit in it. A target omitted holds nothing of that
kind, and a class states at least one. A file two classes match is a red, since which target holds
it would otherwise be the order the classes are written in.

The **baseline** names each file and each unit over its target, with a ceiling at its recorded size.
Everything the baseline does not name is read against the target itself, a new file included, so the
configuration names the files over it rather than every file. A unit is read where its file is read
against a unit target, whether or not the file as a whole shrank.

⛔ **A size is recommended and never refused, one class excepted.** A target and a ceiling are the
project's recommendation, and no change is refused for a size above either, so a target can never
force an instruction out of a document. The exception is
[a rules file over `rules_files.ceiling`](#a-rules-file-over-its-ceiling-and-the-split-that-brings-it-back),
which refuses no change for its size either: it stops the next start until the text has moved, and
the split is held to losing none of it. Measured: under a refusing budget, one change trimmed eleven
skill bodies to their target, and two critic readings found 29 instructions the trim had dropped or
put behind a condition that missed a case, while the check that compared marker sentences passed
throughout. A size and an instruction are not traded: where a document cannot reach its target
without losing a rule, a stop, a condition or a qualifier, it stays above the target. The person's
ruling is recorded at [ruling
92](../../../../docs/divergences-and-rulings/09-4-the-rulings-part-6.md#92-whether-a-size-budget-refuses-a-change).

**A document over its file target is split, never trimmed.** Its text moves unchanged into a
directory of its own name, one file for a `##` section, and the document stays at its path as the
list of them, so a reader opens the list and one part. A section too long for one file becomes
several, cut between its subsections or its table's rows, each under the section's heading and what
tells it from the others. A link into a section moves to the part that holds it, a reference by
position to text that is now in another part becomes a link, and a setting that named the document
to have its text read names the parts too. The step that reads a project's documents against a
change reads
[an index and its parts](69-s62-the-documents-that-describe-what-a-project-does.md#a-document-split-into-parts)
that way too.

The run prints each of these as recommended, after the size report, and none of them is a problem
or changes the run's status:

| the reading | printed as |
|---|---|
| a file or a unit above its ceiling | its size, its ceiling and its target |
| a file or a unit the baseline does not name above its target | its size and the class's target |
| a baselined file or unit at or under its target | its entry, which can come off the baseline |
| an entry naming nothing a class holds | an entry for a file that is gone, a unit whose heading is gone, or a unit of a class with no unit target, which can be removed |
| the always-loaded total above its ceiling | the total, the ceiling and every file and command making it up |
| a ceiling, a target or `chars_per_token` raised, an entry added, or a glob, a command or a class dropped, against the base | the key, its value at the base and its value now |
| a first budget naming a file or a unit the change adds or edits | the entry, whose size could be the change's |

⛔ **The run is red only where the budget cannot be read or cannot place a document**, none of which
is a size:

| the change | read as |
|---|---|
| leaves a file two classes match | the file, since which target holds it would otherwise be the order the classes are written in |
| leaves a governed document no class holds | the document, which would otherwise have no target at all |
| could not be read | a file, a command, a base that could not be found, or a configuration at the base that could not be read — ⛔ never read as within budget |

**The base is read as [§ 54's baseline](57-s54-the-static-type-check-the-code-mjolnir.md#the-baseline-and-the-ratchet-that-holds-it) reads its own**:
the configuration at the ref the change merges into, the merge base with the branch the run's event
names (`GITHUB_BASE_REF`), else with the base the claim recorded for the branch, else with the
integration branch the claim carrier derives, so the host's run fetches the whole history. What the
change does to the budget against that base is recommended, so a reviewer reads a raised value in
the run beside the diff. A base that is the change's own head compares the budget with itself, which
is a run on the integration branch after a merge rather than a change.

**A baseline entry's ceiling is recommended, never a limit.** An entry names a file or a unit over
its target with a ceiling at the size it was recorded at; the run prints how far each still is from
its target, and the lower ceiling to write where the size fell, so a change that shrinks a file
shows its progress in the build log. `reseed` is retired: nothing refuses a size, so nothing is
re-seeded, and a stated value is accepted and read by nothing.

What the check deliberately does not hold is stated once, with the carrier's other limits, in
[`single-source-of-truth.md`](../../../../docs/single-source-of-truth/53-the-documents-against-the-graph-the.md#the-documents-against-the-graph-the-forbidden-list-and-their-own-blocks).

A project stating no `budget` gets the footprint — each governed document's lines and characters —
and nothing is refused, so the run never reads as holding a size nobody stated.

### The rules files every session is handed whole

A rules file is one the harness loads whole into every session before any work: a `CLAUDE.md` at
the code root, an `AGENTS.md` for a harness reading that name, a `.claude/rules/` file with no path
condition. A long `CLAUDE.md` raises the first request of every session by its whole size, and every
request after it carries the file again as a cache read. A total counting frontmatter alone reads 0
for it.

- **Counted whole**, frontmatter or not. A file whose frontmatter states `paths` is not counted:
  the harness loads it only once a file it matches is read.
- **A file an `@` import pulls in counts toward the file importing it**, once, resolved relative to
  that file, outside fences and code spans. An import naming no tracked file is not counted. An
  HTML comment the harness strips and an import past its last hop are, so the count errs high.
- **A `CLAUDE.md` in a directory above the code root is reported, never held.** The host's run
  checks out the repository alone, so setup and the adoption check, which run on the machine,
  read it and add it to the total they report beside the one held.
- **A total above its target names what to move.** The report names each rules file, its size and
  the fewest of its largest `##` units that would bring the total back, and proposes moving them
  into files read on demand, each with a line in the rules file saying when to read it. A total
  above its ceiling names the same in its recommendation. ⛔ The total and its target refuse
  nothing: `always_loaded.tokens` stays a recommendation, a total that also counts frontmatter and
  hook output, which no split of one file answers for.
- **One file has a ceiling of its own, and that one stops a start**: `rules_files.ceiling`, in
  characters, the file and what it imports by `@` counted together, by
  [the next subsection](#a-rules-file-over-its-ceiling-and-the-split-that-brings-it-back).

⛔ **The ceiling is stated by every configuration setup writes**, the person's ruling recorded at
[ruling 91](../../../../docs/divergences-and-rulings/09-4-the-rulings-part-6.md#91-a-rules-file-every-session-is-handed-counted-against-a-ceiling-every-project-states).
setup proposes the block from a measurement — the ceiling at the total held, the target at the size
once every `##` unit of a rules file has moved out — and refuses to write a configuration stating no
`always_loaded.tokens`, naming the key. The adoption check reports a project stating none as not
ready. The shared reader does not refuse it, so a configuration already written keeps running every
role until it is written again.

### A rules file over its ceiling, and the split that brings it back

⛔ **While a rules file is over `rules_files.ceiling`, no item is started but the one that splits
it, and that split lands only with every unit of its text carried over.** The harness puts the whole
file into every request of every session and warns past a limit of its own; a longer file is
followed less, and nothing in a project's loop said so. The person's ruling, and why it is held to
rules files alone, is
[ruling 95](../../../../docs/divergences-and-rulings/10-4-the-rulings-part-7.md#95-a-rules-file-over-its-ceiling-and-the-start-it-stops).

| key | what it holds | what counts toward it |
|---|---|---|
| `ceiling` | one rules file a session is handed whole | its characters, frontmatter included, and those of every file it reaches by `@` import |
| `on_demand` | one file the harness loads itself once a matching file is read: a `.claude/rules/` file with `paths`, or a `CLAUDE.md` below the code root | its own characters |

Both are read whatever the `carrier`, `none` included, and both are defaulted: a project that wrote
its configuration before the keys existed is held to them all the same. The harness's limit follows
the model's context window, so ⚠️ **a project whose sessions run on the smaller window states the
lower ceiling itself**. No reading here knows a session's window; where the ceiling is defaulted and
a rules file is over the `on_demand` figure and within the ceiling, the session start says so and
names the key. A document a session opens in parts because a line told it to is held to neither
figure.

**Where the size is read.** At a session's start, off the checkout: a file over the ceiling is
named to the session and to the person with its size, the ceiling, and the fewest `##` sections
whose move brings it back. At a start of an item, off the base's tip on the remote, before the
claim is published, by
[§ 10](13-s10-branch-model.md#a-rules-file-over-its-ceiling-and-the-start-it-stops). ⛔ A file that
could not be read is said as unread at both, by name, and never as within the ceiling. It stops no
start, since no split would cure it. A rules file the index does not carry, or one in a directory
above the code root, is named at the session's start and stops nothing either: no change to this
repository can split it. An item claimed before the file passed its ceiling goes on through its own
legs.

**The route is an ordinary item**, found or filed for the split and taken with `--rules-split`. It
has its own review and its own merge ask, as any item has, and no exemption from either: whether a
line says when to read a document is a reading a person or a reviewer makes. ⛔ The refusal names
one remedy, the split. Raising the ceiling is the person's own edit of the configuration, never a
way out this procedure offers.

⛔ **Text moves and is never rewritten.** What the rules files held at the base's tip, and what each
file they imported held, is compared with the change's head unit by unit, wherever the change edits
or removes such a file:

| unit | compared by |
|---|---|
| a sentence of prose | its words, runs of whitespace flattened, so a re-wrapped line is the same sentence |
| a list item | its words, continuation lines included, its marker and indentation dropped |
| a table row | its cells with the header row of its table, so a row moved without its header is missing |
| a fenced or an indented code block | its lines exactly, a common indentation removed |
| an HTML comment | its words, apart from the text around it: the harness strips it, so a rule moved into one is missing, and a line naming a document inside one reaches nobody |
| a heading | its words, at any level, so a section may become a document's title |
| a relative link inside any of these | its label and the file and the heading or hand-written anchor it resolves to, so its target may be rewritten for the new directory and nothing else |

Units are counted: one that stood twice and stands once is missing once, and a copy another document
already held, renamed or moved by the change included, is no moved text. Text the change adds never
fails. A changed word is a missing unit, which is how a dropped qualifier is caught, and each
missing unit is printed whole with the file and the section it stood in. The base's tip and not the
commit the change was cut from, since text the base gained meanwhile would otherwise be dropped
unseen: the remedy there is the base merged in and the new text moved too.

**A unit counts where a session is handed it or told to read it**: in the rules file it stood in,
in an import that was there at the base, or in a file reached by one of three mechanisms:

| the file | what reaches it | reported where |
|---|---|---|
| a document, the preferred one | a line of a rules file naming it | no line names it |
| a `.claude/rules/` file with `paths` | its globs | they match no tracked file, or it is over `on_demand` |
| a `CLAUDE.md` in a subdirectory | a read of a file beside it | its directory holds no other tracked file, or it is over `on_demand` |

A rules file with no `paths` and a new `@` import are neither: every session still carries both
whole.

**Two things make a change a split, and the content is read first.** A change that takes a rules
file from over the ceiling to within it is one however its item was claimed. The file was over
where the change was cut as well as at the base's tip, so a change cut before the base passed the
ceiling is none. A change claimed with
`--rules-split` is one whatever it did, and also ends with no rules file over. Either is held
before the merge ask and at every route to the merge, by
[§ 7](10-s7-carrier.md#a-rules-files-split-that-lost-text-holds-the-merge). Every other change is
asked nothing, so a deliberate removal of a rule is an ordinary change to a file within its ceiling.

**What the check leaves to a reader.** It prints, and fails on none of them, every line naming a
moved document, since whether the line says *when* to read it is meaning; every link into a heading
that moved; and every tracked file that names the rules file, since a script reading a section out
of it cannot be told from a mention. A list item moved without the sentence that introduced it is
the reviewer's to see as well.

### A run of words two documents share, reported and never held

A sentence copied from one governed document into another reads as a rule where it lands, cites
nothing, and goes stale the first time its source is edited. No check above sees it: the copy is
not a link, not a name and not a block. So the run reports the copies, and holds none of them.

| what the report reads | what it leaves out |
|---|---|
| every governed document's prose, a word being what whitespace separates, compared exactly | the frontmatter, a fenced block, a fence's own delimiter and a heading — an underlined one on every line it wraps over — each of which also ends the run, so no copy spans one |
| a run of at least `copied_words` consecutive words that two governed documents both carry, extended for as long as the next word still agrees against the first place the other document carries its opening words, so one copy is one run however long it is | a run inside one document, a stretch of one document already inside a reported run, and a run whose words lie inside a sentence a `quoted` entry declares word for word, since that copy is one the project already stated |

Each copy is printed with both documents, both line numbers and its length in words, grouped by the
pair of documents, the pair carrying the most words first.

⛔ **The report refuses nothing and sets no status.** A copy may be a stock phrase, a citation's
own wording or a sentence two roles both have to say, and only a reader can tell which of them is a
rule copied away from where it is stated. That is the quoting kind's reading, which no check here
performs. A run whose documents are otherwise green exits as it would without the report.

`copied_words` is the project's, with no default, as a duplicate detector's minimum length is a
required option: the length decides how many stock phrases the report carries, and that depends
on how a project writes. A project that states no `copied_words` gets no report, and the run says
the report is off rather than that nothing is copied. Stated, it is a whole number of words, at
least two, since a run of one word is every word two documents share.

### Every check carries a violation it reddens on

⛔ **A check ships with a recorded violation, and the suite asserts the red rather than claiming
it.** The violation is written first: an assertion written before its break tends to match only the
break its author imagined.

One plant per branch that does real work, not one per check: one violation per check let two checks
ship with almost no teeth — one testing a citation's fragment while discarding its path, the other
testing for a bare substring where the rule is about naming a section — and both passed their
plants.

A plant that reddens the check by another route certifies nothing, so the plant's own text is read
against the mechanism it is meant to reach rather than against the colour of the run.

### What a red says, and what stays in a project's own script

⛔ **When a check goes red, the assertion is as likely to be wrong as the document.** A check
force-fixed in the direction of the document rewrites correct prose to satisfy a wrong assertion,
and nothing afterwards records that this is what happened.

A project's own domain-specific computed checks stay in that project's own script, and this facet
neither carries them nor names them. What a shared mechanism can hold is the graph, the file set,
the links, the forbidden names, a document's block structure and its box diagrams' alignment;
whether a project's five request shapes each have a home in its layout is a property of that
project's subject matter, and a key pointing at a command that answers it would satisfy
[§ 36](39-s36-a-skill-that-is-no-leg-of-the-loop-and.md#why-a-utility-has-no-home-on-this-surface-from-either-direction)'s letter and deliver
nothing. A project's document rules are expressible here to the extent that they are the things
above.

How the shared check reaches a project's host is the install step's, which writes it as a gate
wherever this facet is carried
([§ What the toolkit installs](62-what-the-toolkit-installs-into-a-project.md#what-the-toolkit-installs-into-a-project-and-what-takes-it-out)).

### `carrier: none`, and the configurations this key refuses

A project whose prose nothing holds states `carrier: none` with its reason, and gets no check of
its documents. ⛔ **Its `budget` is still read**, stating no class and no baseline, since no file
is governed for one to hold: the run reads the always-loaded total and recommends against its
ceiling exactly as under `list`, and the install step writes its gate. Under `list` a budget may
state no class either, holding that total alone: its governed documents are then held to no size,
as with no budget, and the run prints their footprint beside the total. `rules_files` is read under
`none` too, and where neither key is stated its defaults hold.
The reader names it among what is unavailable, with the consequence rather than the key alone. A
reader asked what holds a document then answers *nothing is stated* rather than *the documents
are consistent*. ⚠️ **`graph: []` is another answer**: the documents are governed, reached and held
to their links, and none of them is restricted in what it may name.

Stated as a list, the block states every key and none is defaulted, `exempt_targets`,
`box_diagrams`, `budget`, `rules_files` and `copied_words` excepted, each for the reason its own
subsection states —
[the link check's](#a-link-resolves-to-something-the-repository-holds),
[the diagram check's](#a-box-diagrams-edges-held-where-a-project-turns-the-check-on),
[the budget's](#a-documents-size-held-against-a-budget-the-configuration-states),
[the rules files'](#a-rules-file-over-its-ceiling-and-the-split-that-brings-it-back) and
[the copy report's](#a-run-of-words-two-documents-share-reported-and-never-held).
`forbidden: []`, `quoted: []` and `graph: []` are a project forbidding, quoting and restricting
nothing, written; `files` and `entry_points` carry no empty form, a governed set with nothing in it
being a check that never fires while reading as one that does.

⛔ **This key is required of every project, so a configuration that does not state it is refused** —
[§ 1](04-s1-roots.md#the-surface-is-resolved-beside-the-configuration)'s own case: the absent form is stated here
and in every shipped example, and configurations outside this repository are refused until each
writes the key.
