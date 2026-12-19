## 38. The documents a project holds to a checkable property

```yaml
documents:
  carrier: list | none             # required; absent_reason
  files: ["*.md", "docs/**/*.md"]  # required_when: documents.carrier = list
  entry_points: ["README.md"]      # required_when: documents.carrier = list
  graph:                           # required_when: documents.carrier = list
    - document: "docs/architecture.md"
      named_as: "architecture"               # how prose names it, where that is not its path
      may_name: ["docs/requirements.md"]     # the enforced row; `[]` may name nothing, `null` unenforced
      derived_from: ["docs/requirements.md"] # recorded and held acyclic, never read against the text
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
    baseline: []                   # each file and unit over its target today; refused under none
    reseed: "…"                    # optional: where the person's ruling on a re-seed is recorded
    always_loaded:                 # required where no class is stated
      frontmatter: []              # globs whose leading frontmatter every session is handed
      rules: ["CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md", ".claude/rules/**/*.md"]  # handed whole
      commands: []                 # commands whose output every session is handed
      tokens: 6000                 # the ceiling, held only to shrink
      target: 3000                 # reported and never refused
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
    derived_from: ["<each document this one's content flowed in from>"]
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
the two implementations this facet was read out of arrive already written as data.

This is a facet and no further leg of [§ The loop](03-the-loop.md#the-loop). Nothing is added to that list, no
`carriers` key answers for it and no role enters it: what is carried is a block of configuration and
the check that consumes it, which is the shape [§ 15](18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded),
[§ 16](19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran) and
[§ 20](23-s20-the-sections-a-pull-request-body-must.md#20-the-sections-a-pull-request-body-must-carry) already have. A role would have to be on the
closed list, and [§ 36](39-s36-a-skill-that-is-no-leg-of-the-loop-and.md#36-a-skill-that-is-no-leg-of-the-loop-and-why-none-is-carried-here) would
refuse it.

### The three kinds of check, and the one that is admitted with a warning

Two kinds work and one does not, the division both implementations arrived at independently. A
project states which of its own rules are forbidding and which sentences it quotes, and the kind
each check is decides what its green is worth.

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

`derived_from` records where content flowed in, and is never checked against the text. A document
that does not name what it was built from is correct, so the edge obliges no citation. What is held
about it is that the record is complete — every governed document has a row — and that the declared
graph stays acyclic.

⛔ **`may_name` is what is enforced, and it is enforced in both directions**: a document may name
only what its row allows, and it must name all of it — without the second,
a row stating an edge the text dropped stays green for ever.

An empty `may_name` row may name nothing at all: a filename appearing in such a document is an edge
running the wrong way.

`may_name: null` is a third state: the edge is not enforced for that document. One of the two
projects this facet was read out of governs a document set and declares no reference graph at all,
so under two states its only options were to list every edge its text happens to carry or to be red
for ever. `[]` is a decision that this document may name nothing; `null` is the absence of a
decision, and the run reports how many rows carry it. A project where every row is `null` is told
the graph half holds nothing.

How a mention is recognised is `named_as`, and a path is only the default. One of the same two
projects refers to each of its eight role carriers by its slug and never by its filename, so every
row of its graph would otherwise read as an edge the text dropped — thirty of them. A row stating
`named_as` is matched by that expression instead; a row stating none is matched by its path, at a
path boundary, and a link to it resolves either way.

The default form requires a path boundary. The same project carries a root `CLAUDE.md`, a
`tech/CLAUDE.md` and a `main_website-CLAUDE.md`, and recognises the first with three lookbehinds of
its own; a plain substring test reports an edge to the root file from every document that
names either of the others. The boundary reproduces all three, so no key is declared for them.

The graph a machine walks and the statement a person maintains are one thing, read from one place,
which is why the rows are configuration rather than a table inside a document.

⛔ **Every governed document is a declared node, and a tracked file the globs match that no row
declares is a stop**, not a skip: a new store of prose is the thing that quietly becomes a second
authority. A declared document that is not on disk is the same stop from the other side.

Every governed document is an entry point or reachable from one by `may_name` edges. A document
nothing names and nothing addresses is a document no reader arrives at.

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

The red names the line and the column of the junction, and what its arm met. On twelve diagram
blocks in other repositories three were red, two of them a vertical line one column to the right of
the tee or corner it hangs from and the third a bracket's end pointing at the gap between two words
— and none of the twelve, `tree`-shaped listings among them, was red for a reason its author would
not call a misalignment.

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

A file that grows is held to a budget, as a computed check, where a project states `budget`. A
footprint printed on every run held nothing: a number in a build log is read by nobody on a change
that adds forty lines. ⛔ **Every size is the configuration's, and the check carries none.** A number
written in the check would be a judgement copied out of the place a project states it.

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

The **baseline** names each file and each unit over its target today, with a ceiling at its size,
the shape [§ 54's baseline](57-s54-the-static-type-check-the-code-mjolnir.md#the-baseline-and-the-ratchet-that-holds-it) has for files a checker
fails. Everything the baseline does not name is held to the target itself, a new file included, so
the configuration names the offenders rather than every file. A unit is held where its file is held
to a unit target, whether or not the file as a whole shrank.

⛔ **The run is red where any of these holds**, each naming the file or the unit, its size, its
ceiling and its target:

| the change | read as |
|---|---|
| grows a file or a unit above its ceiling | its size above the ceiling its entry states |
| grows a file or a unit the baseline does not name above its target | its size above the class's target, and no entry |
| shrinks a baselined file or unit to its target | an entry whose file or unit no longer needs one: it comes off the baseline in the same change |
| leaves an entry naming nothing a class holds | an entry for a file that is gone, a unit whose heading is gone, or a unit of a class with no unit target |
| leaves a governed document no class holds, where the budget states a class | the document, which would otherwise have no target at all |
| grows the always-loaded total above its ceiling | the total, the ceiling, every file and command making it up, and each rules file's largest `##` units |
| raises a ceiling, a target or `chars_per_token`, adds an entry, or drops a glob, a command or a class, against the base | the key, its value at the base and its value now |
| states a first budget naming a file or a unit the change adds or edits | the entry, which could be over because of the change |
| carries a paragraph that asks for a re-seed without naming the offset and why it could not hold, and one that offers it beside the offset | the document and the paragraph's line |
| could not be read | a file, a command, a base that could not be found, or a configuration at the base that could not be read — ⛔ never read as within budget |

**The ratchet is [§ 54's](57-s54-the-static-type-check-the-code-mjolnir.md#the-baseline-and-the-ratchet-that-holds-it), read against the
configuration at the ref the change merges into**, cited rather than restated: an entry is added or
raised only against that base, and where the base states no budget the change's budget is a seed,
naming only files and units that are at the base and that the change leaves unchanged. The base is
the merge base with the branch the run's event names (`GITHUB_BASE_REF`), else with the integration
branch the claim carrier derives, so the host's run fetches the whole history. A base that is the
change's own head compares the budget with itself, which is a run on the integration branch after a
merge rather than a change.

**A re-seed is the person's ruling, and one change carries it.** ⛔ A change whose `reseed` names
a value the base does not carry may state the baseline and the always-loaded ceiling afresh, at
the sizes the change leaves: an entry it adds and a ceiling it raises are not refused. The value
names where the person's ruling is recorded, and no role writes one of its own accord. The
classes, their targets, `chars_per_token` and the always-loaded target are held exactly as
without it, and the next change, whose base carries the same value, is held by the ratchet
again. A value differing only by spacing or case is the same value, a re-seed stating a ceiling
above the size it is the ceiling of is refused, and a change dropping a `reseed` the base
states is refused as a narrowing. Whether a new value names a ruling the person made is not
read: the key is in the change's diff, and the review reads it there. Measured: splitting the
surface into parts rewrote every citation of it to a longer path, so every document citing it grew
past a ceiling seeded at its size the day before, and the units the baseline named moved to files
it did not name. No change of that shape passes a ratchet that only shrinks.

**A change at a ceiling offsets its growth in the same file first.** It tightens the file's own
text, or moves a part only some readers need into a file read where its condition holds, and the
red for a size above its ceiling names those two routes and no re-seed. An addition that is an
entry of its own, such as a ruling, goes in a unit of its own rather than into one at its ceiling.
⛔ A role asks the person for a re-seed only after the offset was tried, never as an option beside
it. The ask names each file and unit with its size and ceiling, the growth that could not be
offset, and why. No `reseed` value is written before the person answers.

A ceiling a change leaves above the file's new size is not refused. The run prints the lower value
to write, and how far each baselined file and unit still is from its target, so a change that
shrinks a file shows its progress in the build log.

A glob or a command the base states and the change no longer does — in a class's `files` or
under `always_loaded` — is read as a narrowing and refused with the rest of the table's
last-but-two row, since a file taken out of every class is a file taken off every target. What the
check deliberately does not hold is stated once, with the carrier's other limits, in
[`single-source-of-truth.md`](../../../../docs/single-source-of-truth.md#the-documents-against-the-graph-the-forbidden-list-and-their-own-blocks).

A project stating no `budget` gets the footprint — each governed document's lines and characters —
and nothing is refused, so the run never reads as holding a size nobody stated.

### The rules files every session is handed whole

A rules file is one the harness loads whole into every session before any work: a `CLAUDE.md` at
the code root, an `AGENTS.md` for a harness reading that name, a `.claude/rules/` file with no path
condition. Measured on one adopting project, its `CLAUDE.md` of about 121k characters put the
first request of every session at 86k tokens where this repository's sat at 38k, and every request
after it carried the file again as a cache read. A total counting frontmatter alone read 0 for it.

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
  above its ceiling names the same in its red. The target is still never refused.

⛔ **The ceiling is stated by every configuration setup writes**, the person's ruling recorded at
[ruling 91](../../../../docs/divergences-and-rulings.md#91-a-rules-file-every-session-is-handed-counted-against-a-ceiling-every-project-states).
setup proposes the block from a measurement — the ceiling at the total held, the target at the size
once every `##` unit of a rules file has moved out — and refuses to write a configuration stating no
`always_loaded.tokens`, naming the key. The adoption check reports a project stating none as not
ready. The shared reader does not refuse it, so a configuration already written keeps running every
role until it is written again.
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
is governed for one to hold: the run holds the always-loaded total and its ratchet exactly as
under `list`, and the install step writes its gate. Under `list` a budget may state no class
either, holding that total alone: its governed documents are then held to no size, as with no
budget, and the run prints their footprint beside the total.
The reader names it among what is unavailable, with the consequence rather than the key alone. A
reader asked what holds a document then answers *nothing is stated* rather than *the documents
are consistent*. ⚠️ **`graph: []` is the wrong spelling of it**: that reads as a project that
governs documents and has not written its rows yet.

Stated as a list, the block states every key and none is defaulted, `exempt_targets`,
`box_diagrams`, `budget` and `copied_words` excepted, each for the reason its own subsection states —
[the link check's](#a-link-resolves-to-something-the-repository-holds),
[the diagram check's](#a-box-diagrams-edges-held-where-a-project-turns-the-check-on),
[the budget's](#a-documents-size-held-against-a-budget-the-configuration-states) and
[the copy report's](#a-run-of-words-two-documents-share-reported-and-never-held).
`forbidden: []` and `quoted: []` are a project forbidding and quoting nothing, written; `files`,
`entry_points` and `graph` carry no empty form, a governed set with nothing in it being a check that
never fires while reading as one that does.

⛔ **This key is required of every project, so a configuration that does not state it is refused** —
[§ 1](04-s1-roots.md#the-surface-is-resolved-beside-the-configuration)'s own case: the absent form is stated here
and in every shipped example, and configurations outside this repository are refused until each
writes the key.
