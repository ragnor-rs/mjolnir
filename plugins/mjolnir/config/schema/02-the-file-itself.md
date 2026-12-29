## The file itself

**A default is marked, never described.** A key whose line in a block below carries `# default`
has the value shown as its default; `# default: <value>` states one the line does not show. The
marker is the single statement of a default: prose beside a block says why a default is what it is
and never repeats the value, and the reader applies what it finds here rather than carrying a copy.

**Requiredness is marked the same way.** A key whose line carries `# required` must be written by
every project, and a configuration missing it is refused with the key named. **A key carrying
neither marker is legitimately unset**, and the reader accepts its absence. A key marked here is
refused when it is missing without the reader changing; a marker dropped from here stops a refusal
that nothing else was asserting.

A block that merely holds other keys carries no marker of its own — `host:` is required exactly
insofar as the keys under it are, and marking both would state one fact twice. The marker goes on
the key a project actually writes a value for, and on a list or block that **is** the value, as
`carriers` and `host.checks` are.

**Requiredness that turns on another key's value is marked too, with its condition.**
`# required_when: <key> = <value>` names the key the condition reads — absolutely, from the top of
the file — and the value that turns it on. [§ 3](06-s3-tracker-port.md#3-tracker-port)'s per-kind tracker blocks are
what it is for: a key that addresses one tracker is required there and meaningless everywhere else.
**The condition must be one some configuration can meet** — a key this surface declares, and,
where that key states an alternation, a value from it — because a condition that never fires is a
requirement nothing enforces while reading exactly like one that does. Two kinds of unmeetable
condition get past that: the value is compared as the text written here, so a condition on a
number or a boolean cannot fire; and a key this surface shows only inside a fence that opens at an
indent is reachable by no absolute path. What catches both is the reader's own suite asserting
that every marked condition is met by some example configuration.

**A condition whose refusal needs an argument stays in prose** beside the key, enforced by the rule
in the section that states it — `tree_dir`, `context.artifacts.dir`, `ordering.command` and
`work_item.code_root.carrier` each do, and each refusal says something about trees, boundaries,
orderings or repositories that `required where X is Y` would lose. The split is not
expressible-versus-not: `ordering.command` could be marked, `tree_dir` has a half no marker can
state at all (null under `in_place`), `context.artifacts.dir` is required only where
`context.artifacts.committed` is `true` — a boolean, which a marker's text comparison cannot fire
on — and the last turns on *how many* roots a project carries, which no condition on a key's value
can reach. The marker is for a condition stated the same way across many
keys, where the generic message is the whole of what a reader needs. *Must this be written at all*
and *must this be written given that* are different questions, and the bare `# required` answers
only the first.

**A facet with a real absent case marks its carrier `# absent_reason`.** `carrier: none` is then
accepted only with a reason stated beside it, and the facet is named in what a reader reports as
unavailable. Several markers on one line are separated by `;`, in any order, and prose may sit
among them: `# stated, never inherited from the working directory; required`.

**A key whose value a repository may not hold is marked `# private`.** The key stays declared where
it is, and a project still states its shape in the tracked file; what the marker adds is that the
project may name the key in [§ 28](31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)'s list and
supply its value from the file that facet points at. **It marks a value and never a rule**, so it
is refused on a `carrier`, on a `kind` and on § 28's own keys: a configuration whose carriers and
kinds could move into an untracked file is a configuration nobody reviews, which § 28 rejects
outright. A surface marking no key at all is not refused — every list entry is then refused with
the key named, which is loud — and so this marker is absent from the reader's own completeness
refusal.

**An optional key whose absence nobody would notice is marked `# suggested`.** The value shown, or
the one `# suggested: <value>` states, is offered with the key's question and ⛔ **never applied by
the reader**: a default would decide for the project in silence, which is what the mark is there
to prevent. A project answers it with the key, or declines it with `absent_reason` in the key's own
block. One that has done neither is **undecided**: the reader loads it and reports the key, and
[§ What a project is asked](63-what-a-project-is-asked-and-the-one-file.md#what-a-project-is-asked-and-the-one-file-the-answers-are-written-into)
states what setup does with it. The mark is refused beside `# default` or `# required`, each of
which decides the absence already.

**A closed set of values is written as an alternation** — `a | b | c` — either as the key's value
or as a comment beside it. The reader accepts what the alternation states and nothing else, so a
value added here is accepted without the reader changing.

**A key the surface has stopped declaring is marked `# retired: <key>`**, in a block of its own
beside the prose retiring it, in the section that used to declare the key — a retired key has no
line left to carry a clause, which is what retiring it means. The clause is what the reader
performs, and the prose beside it says why. The placement is a convention for whoever reads this
file: the reader takes the clause from any block on the surface, and no refusal would catch it.

**A key this surface will never declare is marked `# procedure: <key>`**, in a block beside the
rule it would turn off, there being no key line to hang a marker on. It is for a rule that is
procedure everywhere: the key does not exist, a configuration stating it is refused, and the
refusal is a clause the reader performs. It names a bare key and not a dotted path, unlike every
other marker here: a key that was never declared sits at no path, so the reader refuses one of that
name wherever a configuration puts it.

**The reader reads the clause and never that prose**: a grammar over English reads what English
says rather than what it means — measured against this file, where such a grammar read a live
required key out of a sentence *denying* that it was retired
([the reasons](../../../../docs/configuration-surface/21-the-surface-carries-no-revision-key-and.md#the-surface-carries-no-revision-key-and-the-markers-do-its-job)).

```yaml
# retired: version
```

**`version` is retired, and a configuration that still declares it is refused with the key
named.** It stated which revision of this surface a configuration was written against, so a reader
of an older file could tell a facet absent by decision from one that did not exist when the file
was written. The markers above answer that where the key is declared: requiredness is marked, a
legitimately unset key carries no marker, and every facet with a real absent case carries a
`carrier` whose `absent_reason` **is** the decision written down. Nothing read the revision
([the reasons](../../../../docs/configuration-surface/21-the-surface-carries-no-revision-key-and.md#the-surface-carries-no-revision-key-and-the-markers-do-its-job)).

Retiring it gives up a diagnostic, not a behaviour: a refusal on a file written before a key
existed reads like one on a file that left the key out, and names the key either way. The remedy
is the same in both cases — make the file match the markers, writing what is marked required and
deleting what is marked retired.

**A file read on several machines uses only YAML that both of PyYAML's parsers take.** The C parser
reads the file wherever PyYAML has one, and the Python parser reads what the C one refuses, and
everything where there is no C one. So some spellings load on one machine and are refused on
another: a tab after a value, a tab between a key's colon and its value, and a question mark inside
a word of a list as in `[x?y]` load only with the C parser. ⛔ On a machine that refuses the file,
the guards that read it hold only a merge, by
[§ 7](10-s7-carrier.md#which-direction-a-guard-fails-in). Setup does not warn about such a spelling.

### A key the surface declares nowhere

⛔ **A configuration carrying a key that no fence on this surface declares, at any depth, is
reported with the key named, and the reader resolves nothing from it.** The report is a line of
`unavailable`, which every role reads before acting, and it names the path as the file spells it — a
list entry by its index. ⛔ **Reported and not refused**: a file written against a newer surface
carries keys an older reader's surface does not declare, and a refusal would make that file
unreadable to every role still on the older one. One block is the exception, `merge` under
`auto_when_proven`, for the reason [§ 49](52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes)
states. What the person running a role does about it is one of two acts — declare the key here with
what reads it, or take it out of the file — and the test between them is
[§ What the procedure models](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)'s:
whether any role reads it to decide what to do next.

What counts as declared is read off every fence as the configuration would be read, so a key a
fence states in flow form — `- { check: …, stop: … }` — is as declared as one on a line of its own.
Four shapes answer for a key no fence states at its own path, and each is a rule stated elsewhere
on this surface rather than an exception:

| a configured key | is declared where |
|---|---|
| inside a fence that opens at an indent | its path is the tail of the configured one, and the head is itself declared |
| an entry of a collection whose keys the project chooses — a code root's name, an item type, a target's input | the collection is declared, the entry being the project's own word |
| inside a named code root, under a block it narrows ([§ 1](04-s1-roots.md#a-projects-code-is-not-always-one-repository)) | that block declares it |
| inside a named grouping ([§ 4.8](07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)) | the single form declares it |

⚠️ **A facet's absence record, `absent_reason` and `revisit_when`, is declared under every
declared block**, since an absence is a stated decision wherever a facet can be absent.
