## 39. The specification corpus, and which copy of it governs

```yaml
spec_corpus:
  carrier: repository | none              # required; absent_reason
  files: ["<a glob the corpus matches>"]  # required_when: spec_corpus.carrier = repository
  load_bearing: ["<a glob read whole>"]   # required_when: spec_corpus.carrier = repository
  grouping: "<the release scope>"         # where the project carries several groupings
  while_working:                          # optional; absent, the filing role alone reads the corpus
    roles: ["start | implement"]          # required in the block; a non-empty list of those two
    files: ["<a glob the corpus matches>"] # optional; narrows what those roles load
  absent_reason: "…"                      # required where the carrier is none
  revisit_when: "…"
```

A project whose specification lives in its own repository has one copy of it per version — the
branch for each version carries the corpus as it stood for that version — so which copy governs is a
fact about the item and not about the working tree. This states where that corpus is and nothing
about what is in it: not a section list, not a heading, not a document's own shape, which is
[§ 38](41-s38-the-documents-a-project-holds-to-a.md#38-the-documents-a-project-holds-to-a-checkable-property)'s subject one facet over and
[the boundary](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)'s middle column either
way.

This is a facet and no further leg of [§ The loop](03-the-loop.md#the-loop), by § 38's own rule: nothing is added
to that list, no `carriers` key answers for it and no role enters it. What is carried is a block of
configuration and the read the filing role performs with it — and, where the project names them, the
same read performed by the starting and implementing roles.

### Which copy governs, and why the working tree is never it

A session files an item while standing on some other item's branch, on the integration branch, or in
a tree cut from an old release. Each of those is a different copy, and ⛔ **the one that governs is
the one belonging to the version the item is *for*** — read at that ref, never out of the working
tree and never by checking anything out, which under
[§ 10](13-s10-branch-model.md#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it)'s tree per item would move a
checkout a parallel session is standing in.

The filing role decides *duplicate, parent, or new* and then classifies the dependency: read against
a corpus two versions stale, behaviour that was removed reads as current and behaviour the item is
about reads as missing. That role is also required to surface a **contradiction** between the
request and the corpus before filing, which is meaningless unless the corpus is the one that governs
the target version.

### The ref is the grouping's, and this facet declares none

No key here states how a version names a ref. `grouping` names one of
[§ 4.8](07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)'s own groupings, and the ref is that
grouping's `ref_prefix` joined onto the value the item carries — the same composition
[§ 5](08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)'s `grouping_ref_exists` performs. A second key
would be two records of one branch-naming scheme, free to disagree about which branch a version is
on.

Two refusals follow from the one key: a `grouping` naming no grouping the project carries, and a
grouping stating no `ref_prefix` — there being no ref for the read to be taken at.

⚠️ **`kind` is not read.** Refusing every grouping whose `kind` is not `version` reads as the
natural rule and is wrong: the shipped `github-issues` example names its releases with the tracker's
own milestones, `kind: milestone`, and cuts a branch per release. `kind` says what a grouping is to
the plan and `ref_prefix` says that a ref carries its value, and it is the second of those this
facet needs. A project that puts a `ref_prefix` on a time box and names it here gets the corpus read
at an iteration's branch, and nothing refuses it: the key naming the grouping is the project's own
statement of which one carries the corpus.

`grouping` is required where the project carries several groupings and omitted where it carries one,
which is § 5's rule for the same key on its own entries. It is stated in prose rather than marked
for [§ 1](02-the-file-itself.md#the-file-itself)'s reason and `work_item.code_root.carrier`'s: the marker answers *must
this key be written*, and what this turns on is *how many* groupings a project carries, which no
condition on a key's value can reach.

### The fallback is correct, and it is the one thing here that must be said out loud

A version whose branch does not exist yet falls back to the integration branch. ⛔ **The fallback is
reported, on every run that takes it** — a corpus written for a later version is otherwise read as
the governing one and the run gives no sign, which is [§ 2](05-s2-code-host.md#2-code-host)'s rule that absence of
signal is not an answer. The report names the ref it actually read and not the one it was asked for.

Which branch is fallen back to is derived, and no key here states it. § 10 speaks of the integration
branch throughout and this surface declares none, so the derivation is the claim carrier's own.

⛔ **A branch the remote advertises that the clone does not hold is a third outcome the fallback must
not absorb.** The read opens objects out of the clone, so there is nothing to read and the answer is
unread — reported with the one command that would fetch it, a fetch being the role's call and not a
read's. Taking the fallback would read the governing copy's absence from *a clone* as the version's
absence from *the project*. A remote that could not be reached at all takes this arm too and never
the fallback, by [§ 2](05-s2-code-host.md#2-code-host)'s rule: a remote nobody could ask is not a remote that answered
*no such ref*.

### `load_bearing`, and what the rest of the corpus is for

`files` is the corpus; `load_bearing` is the part of it read whole, and the rest is matched on
keywords taken from the request. Both are glob lists against repository-relative paths and neither
is a root, which is § 38's shape: `*` stops at a separator here and `**` crosses one, so a project
can say *this subtree and not a nested one*.

`files: []` is refused and `load_bearing: []` is not. An empty corpus is a step that reads nothing
while reading as one that reads something, and `carrier: none` is how a project says that instead;
an empty load-bearing list is a project stating that every document in its corpus is reached by
keyword.

⛔ **A document the read cannot take as text is reported as not read, by path and with the reason,
and is never a stop.** A glob says where the corpus is and not what kind of file is there, so a
corpus that keeps its source artifacts beside the documents distilled from them — the shape
[§ 11](14-s11-session-context.md#11-session-context)'s rule that the artifact governs encourages — matches binaries as a
matter of course. A blob that does not decode, or that carries a NUL byte, is listed in the report
and nothing of it reaches the reading: fed through as text it would be a document the role believes
it read, and dropped without a word it would be a document the role cannot know it missed. A
`load_bearing` match is the same report, since nothing in the file could be read either way. A stop
instead would end the read at the first such file, and with `while_working` stated, every start in
that project. What the file says is **unanswered**, by
[§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish), and never read as agreeing with the item.

### The roles that read it while the work is done, and what narrows their read

The filing role reads the governing copy wherever a corpus is carried; `while_working.roles` names
which of the starting and implementing roles read it too, for the item they hold. An absent block is
neither of them, so a project stating nothing new reads its corpus at filing alone. The read is
the filing role's own — the same command, the same three outcomes, the same ref — with the item's
version in place of the request's. It is opted into because it costs the window on every item a role
takes, and a corpus written for filing decisions is not necessarily one the work is held to.

- The filing role is not a value of the list. It reads whenever the carrier is `repository`, so
  naming it would be a key that changes nothing, and it is refused.
- The version is the value the item carries for this facet's grouping, read off the item by the role
  and never worked out — [§ 4.8](07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)'s field whose
  wrong value is invisible on the item. ⛔ **An item carrying no value is a stop reported as
  unanswered, and never the fallback**: that arm is for a version with no branch.
- **The starting role reads after its gate and before its claim.** ⛔ **A contradiction between the
  item and the governing copy stops the start**, reported with the ref it was read at: which of the
  two is wrong is a person's decision. The unread outcome is not yet a stop there: the report names
  the one fetch that would read it, a fetch is the role's own call, and a second unread answer is
  the stop.
- **The implementing role reads with the item, before the work.** A contradiction met there is a
  decision and is asked, by [§ Nothing is deferred](03-the-loop.md#nothing-is-deferred): the work is held to the
  copy that governs it.
- Every run reports which copy it read — the outcome and the ref — so a fallback read is never
  mistaken for the version's own.
- What the contradiction is stays the role's reading and not the carrier's, exactly as it is at
  filing.

A role at either leg keeps three statements apart: *no corpus is configured* (`carrier: none`, the
subsection below); *this project does not have this role read its corpus* (a corpus carried, the
role not in `roles`); and a verdict about a corpus actually read. ⚠️ **The middle one is easily
printed as the third** — a role not asked to read anything has found nothing to disagree with for a
reason that says nothing about the specification.

`while_working.files` narrows what those roles load. A document is loaded only where it matches both
this list and `files`, so the list can narrow the corpus and never widen it. `load_bearing` then
divides what is left, as it divides the whole corpus at filing. No size cap is offered in its place:
a truncated specification is the wrong copy one step further on. `files: []` here is refused, by the
corpus's own rule: a narrowing to nothing is a read that opens nothing while reading as one that
opens something, and leaving a role out of `roles` is how a project says that instead. A narrowing
that matches nothing at the ref is reported as an empty corpus, never as a specification that
agrees.

### `carrier: none`, and the two answers it must not collapse into one

A project with no corpus of its own states `carrier: none` with its reason, and the filing role
files normally. The reader names it among what is unavailable, with the consequence rather than the
key alone.

⛔ **A report keeps *no corpus is configured* apart from *no contradiction was found*.** The second
is a verdict and the first is the absence of a subject for one, so a role printing the second where
it meant the first has claimed that a corpus it never read agrees with the request. A corpus
configured and read at the integration branch under the fallback above is likewise a verdict about
the wrong copy, which is why that arm is reported.

A corpus kept somewhere other than the repository is this absence and not a carrier. A wiki, a
document store, a tracker's own pages: each is a port rather than a ref read, and
[§ 3](06-s3-tracker-port.md#the-trackerless-adapter-and-a-kind-with-no-implementation)'s ruling on growing an adapter for
one measured shape applies. `revisit_when` is where a project records needing one.

⛔ **This key is required of every project, so a configuration that does not state it is refused** —
[§ 1](04-s1-roots.md#the-surface-is-resolved-beside-the-configuration)'s own case: the absent form is stated here
and in every shipped example, and configurations outside this repository are refused until each
writes the key.
