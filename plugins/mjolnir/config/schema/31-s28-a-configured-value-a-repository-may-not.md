## 28. A configured value a repository may not hold

```yaml
private:
  carrier: file | none         # required; absent_reason
  source: "<a path, relative to the skills root>"   # required_when: private.carrier = file
  keys: []                     # required_when: private.carrier = file
  blocks: []                   # default
  absent_reason: "…"           # required when carrier is none
  revisit_when: "…"
```

Stating a project's facts in one file pays off when the file is committed — that is how a
procedure several projects copied becomes one they share and review. ⛔ For some projects part of
that file cannot be committed. [§ 9](12-s9-day-log.md#9-day-log)'s evidence names chat threads, calendars, a person
and a path on the machine the log is kept on — and every measured copy of that procedure was
git-ignored in its own repository, the archive's address being the reason that reaches all of them
and an organisation's rules or a second collaborator the reason that reaches two
([the record](../../../../docs/divergences-and-rulings.md)). A tracked file carrying the same values
makes the *procedure* shareable and the *values* public.

**So a value of that class is written in a file the project does not track, and the tracked file
states which keys it supplies.** `source` addresses the file, `keys` names every path resolved from
it, and nothing on this surface or in the tracked configuration holds the value itself. ⛔ Both
halves are required together — a pointer with no list is an overlay free to supply anything, and
a list with no pointer is a set of keys nothing answers.

⛔ A key may be listed only where this surface marks it `# private`. The marker is declared under
[§ The file itself](02-the-file-itself.md#the-file-itself) and the mark is the whole of what makes a key eligible. An
overlay merged over the tracked file with no list and no marks would let `host.checks`, a status
vocabulary or a readiness list move out of review one key at a time — the *declare the whole
configuration private* reading, rejected because it un-reviews the procedure to protect the values.
What is marked is a value somebody did not agree to be named in; what is never marked is a rule.

**The file is a mapping of dotted path to value, and carries nothing else:**

```yaml
# the project's own untracked file, addressed by `private.source`
day_log.evidence.chat.path: "…"
day_log.evidence.chat.patterns: ["…"]
```

⛔ Paths are written absolutely, from the top of the configuration, so the list in the tracked file
and the keys in the private one are compared as written. Nested blocks are not read: a reader
merging two trees would be a second resolver of this surface.

⛔ Every way this resolves wrongly is a stop, and not one of them falls back to an empty value —
[§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)'s rule, where the permissive reading is a day
measured from no chats at all, which under-reports the work and looks like it worked:

| what is wrong | what the reader does |
|---|---|
| `source` does not open | refuses, naming the keys it was to supply and every path tried: in a tree, its own and the main checkout's |
| `source` is blank under `carrier: file` | refuses; a pointer addressing nothing is reported here rather than at the first read |
| it reads as anything but a mapping, the empty one included | refuses; a document is not parsed here, for § 27's reason one facet over |
| a listed key is absent from it | refuses, naming the key — never an empty list and never a default |
| a listed key is there with nothing under it | refuses, naming the key and what it held; carrying a key is not answering it |
| it carries a key the list does not name | refuses, naming the key; the list is the bound and an unlisted key defeats it |
| a listed key is marked by no `# private` | refuses, naming the key |
| a key is listed twice | refuses; one statement per key, a path listed twice reading as two facts the file answers once |
| a listed key carries a value in the tracked file as well | refuses; two statements of one fact are free to disagree |
| `keys` is empty under `carrier: file` while `blocks` names nothing, or carries one under any other carrier | refuses; a pointer supplying nothing, and a list nothing answers, are each half a statement |

⛔ Listing a key is the statement that the layer *answers* it, so carrying it is not enough. A
listed key the private file holds with null or an empty list under it is refused by the row above
that names it: a layer that answers with nothing is the fall-back to nothing every row here exists
against — a day measured from no chats, or every committer read as the log's owner. A key meant to
be unanswered is left off the list: `attribute_to` absent from both halves is *no author filter*,
which § 9 states, and that differs from a layer that was asked and said nothing.

The two halves are held to one test of what counts as an answer, so the collision is a *value*, not
the key's presence: a key sitting at null or at an empty list in the tracked file states nothing,
which is what a project migrating its values out leaves behind — as is a marked default, which lands
on the key whether the project wrote it or not. The tracked file may still carry the key's shape,
what it may not carry is an answer, and the private file may carry nothing else.

⛔ A read of a *block* holding a listed key is refused rather than answered. `day_log.evidence` is
one read and `day_log.evidence.chat.patterns` is another; the first would come back as the tracked
file's shape with every listed key under it empty and nothing saying so. Block reads are ordinary —
a role reads `carriers` and `statuses` whole — so the refusal names the keys and the remedy is to
read them.

**A listed key is *stated*, so it satisfies requiredness.** A key marked `# required` or
`# required_when` and named in `keys` is not refused for being absent from the tracked file, and the
refusal moves to the layer, where a key the private file omits is reported by name. The list is
therefore read before requiredness is enforced: the other order refuses every project that moves a
conditionally required value out, and § 9's archive address is exactly that key.

⛔ What is reported is the pointer and the list, never a value. A report goes somewhere this
configuration does not, so [§ 26](29-s26-the-day-logs-destination-port.md#the-stores-address-and-what-may-not-be-written-beside-it)'s rule
for an address holds here for the values themselves: a role says which keys its project resolves
privately and from which file, and a value a role needs is read when it is needed, not printed into
the report.

One file per project, not a pointer per facet: every marked key would otherwise carry its own
carrier, its own path and its own absent case. No count of those keys is written here or anywhere
else; the number is the marks' to answer. [§ 27](30-s27-the-role-to-person-map.md#27-the-role-to-person-map) needs no entry here:
its carrier is already a pointer at a file of values — the same rule, not a second mechanism.

What this facet does not reach: a credential is held out of every configured value by
[§ 14](17-s14-what-a-role-holds-and-what-may-cross-the.md#14-what-a-role-holds-and-what-may-cross-the-boundary) — named and never valued — and is not
a private value to be relocated. § 26's `out_dir` is an address the role's own command expands and
carries no mark, while that section's `sheet` is a store's identifier a project may not be able to
commit and is marked: a store somewhere a project may not name is reached by marking the key that
names it, never by listing a key the surface leaves unmarked. ⚠️ A reader older than a mark reads
the tracked file alone, which splits by requiredness: a listed key that the surface marks
`# required` or `# required_when` is **refused** there with the key named — § 1's obligation
arriving from the other side, measured against the installed reader — while a key carrying neither
marker resolves absent, the one direction here that fails quietly. What closes that half is the
plugin and the surface travelling together. The day-log role holds the part of it that lands in a
day — a `chat` stream whose patterns resolve to nothing is refused rather than measured as no chats.

⛔ `carrier: none` is an answer and not a stop: a project all of whose values may be committed
carries no private file, states why, and is reported in the absent list. It is not the same
statement as having no values of that class — a project may hold chat names it is free to commit —
so `revisit_when` is where the condition that would change it is written, a client's organisation
or a second collaborator being the two measured.

### An untracked file, read from a tree that does not carry it

⛔ **`source` is resolved against the tree first and against the main checkout second.** The file
is untracked by design, and a tree the procedure cuts is a fresh checkout, so it carries none. Where
`source` resolves to no file under a tree's skills root, the reader resolves the same path, relative
to the top of the tree, against the main checkout: the parent of the repository's common directory,
which every tree of one repository shares. A tree's own copy is read where one exists. The main
checkout itself, a skills root in no repository and a `source` outside the tree each read the one
path they resolve to, with no second one tried.

One copy per machine is held this way. Nothing is linked or copied into a tree, so nothing there
goes stale or is swept with it, and a tree reaches the file however it was entered.
[§ 27](30-s27-the-role-to-person-map.md#27-the-role-to-person-map)'s `source` is resolved by the same rule. A file neither place
holds is refused by the first row of the table above, which names both paths tried.

### A block every key of which is a rule, and which a repository still may not hold

The bound above is a value's, and one project is barred by its own rules from more than values. Its
repository's instructions keep the developer's own tooling out of the codebase entirely, and
[§ 9](12-s9-day-log.md#9-day-log)'s facet *is* that tooling: the rounding, the billable exclusions, the sections and
the audience are each a rule by this section's test, so none may carry `# private`, and together
they are an hours-and-billing arrangement in a repository being published. That project's
configuration was ignored whole for that reason after every value had moved out.

**So `blocks` names a block the file supplies whole, and says why it is outside review:**

```yaml
private:
  blocks:
    - block: day_log
      reason: "…"
```

```yaml
# the same untracked file `source` addresses, one entry per named block
day_log:
  day_start: "05:00"
  sections: billed_only
```

⛔ A block may be named only where this surface marks it `# private_block`, a mark distinct from
`# private` and never implied by it, and refused where that one is. What carries it is the day log's
own facet, the carrier mapping its role and the language of its artifact — the three places that
tooling is stated — and ⛔ no facet of the loop carries it: statuses, the readiness list, the
exemption classes and the host's checks are the rules a migration exists to make reviewable.

⛔ The reason is required and sits in the tracked file, so a reviewer reads what they are not being
shown rather than finding a facet missing. It is the one statement about a named block the tracked
file carries; the block itself is in the private file alone.

| what is wrong | what the reader does |
|---|---|
| a row names a block the surface does not mark | refuses, naming the block |
| a row has no reason, or anything beside `block` and `reason` | refuses, naming the row |
| two rows name one block | refuses; one statement per block |
| a key in `keys` sits inside a named block | refuses; the block already supplies it |
| the tracked file states anything at or under a named block | refuses, naming the block; two statements of one block, and the one in review |
| the file carries no entry for a named block, or one with nothing under it | refuses, naming the block |
| `blocks` names a block under any carrier but `file` | refuses; a list nothing answers |

⛔ A named block is read at load, unlike a listed key. A block holds rules this reader validates and
every role reads, so one left out until a read asked for it would be a facet nothing ever checked,
and an accessor reading the tracked half would answer without it, silently. The block is put in
place before any rule here runs, so it is held exactly as the same block written in the tracked file
would be: its defaults, its requiredness and its cross-key rules, by the one resolver. ⚠️ A project
naming a block does not load where the file is absent, and the refusal names the file and the
blocks rather than reading as a configuration with no day log. A listed key keeps its lazy read. To
a hook that is an unreadable configuration, and what a guard does then is
[§ 7](10-s7-carrier.md#a-hook-in-a-project-that-states-no-configuration)'s — with the file moved away, every guard
announced itself inert. So a project naming a block makes the file reachable from every tree it
works in, which a fresh one does through the main checkout's copy, by the rule for an untracked
file above.

What is reported is still never a value: the configuration a role prints shows each named block as
the marker it shows a listed key as.
