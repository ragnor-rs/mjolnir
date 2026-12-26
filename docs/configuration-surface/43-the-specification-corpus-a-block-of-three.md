## The specification corpus: a block of three keys, one of which was already carried

The item asking for this wrote the shape it wanted, and one of its three keys is a second record of
a fact the surface already carries:

| what the item asked for | what the surface already says |
|---|---|
| `root`, a path the corpus hangs under | **no root.** § 38 states its governed set as glob lists against repository-relative paths and carries none, so a `root` beside globs would make every glob relative to a second thing — and the two spellings of one path would be free to disagree. The item notices the absence and still asks for the key |
| `load_bearing`, the part read whole | **carried as asked**, with `[]` legitimate and the corpus's own list refused empty — § 38's division between a marker's question and a shape rule's |
| `ref_for_version`, how a version names a ref | **already there.** [`schema.md § 4.8`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)'s `ref_prefix` is a ref named after a grouping's own value, and [`schema.md § 5`](../../plugins/mjolnir/config/schema/08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)'s `grouping_ref_exists` already composes it. A key here would be two records of one branch-naming scheme |

So the facet carries a carrier, two glob lists and one key naming which of § 4.8's groupings the
corpus hangs off —
[`schema.md § 39 → The ref is the grouping's`](../../plugins/mjolnir/config/schema/42-s39-the-specification-corpus-and-which-copy.md#the-ref-is-the-groupings-and-this-facet-declares-none).
It is a rule of the reader rather than a marked condition, because its requiredness turns on how
many groupings a project carries, which is `work_item.code_root`'s reason for the same choice.

### The obvious rule about `kind` is refused by a shipped example

Refusing every grouping whose `kind` is not `version` would refuse this repository's own cheapest
example, which names its releases with the tracker's milestones and cuts a branch per release, so
`kind` is `milestone` and a ref is named after it. `kind` says what a grouping is to the plan and
`ref_prefix` says that a ref carries its value; this facet needs only the second —
[`schema.md § 39 → The ref is the grouping's`](../../plugins/mjolnir/config/schema/42-s39-the-specification-corpus-and-which-copy.md#the-ref-is-the-groupings-and-this-facet-declares-none).
What not reading `kind` gives up: a `ref_prefix` on a time box gets the corpus read at
an iteration's branch and nothing refuses it.

### Three outcomes, and the third was found by building the read

The item names two — the version's own ref, and the fallback where that branch does not exist yet.
The third is a branch on the remote and not in this clone, so there is no object to read;
[`schema.md § 39 → The fallback`](../../plugins/mjolnir/config/schema/42-s39-the-specification-corpus-and-which-copy.md#the-fallback-is-correct-and-it-is-the-one-thing-here-that-must-be-said-out-loud)
keeps it apart from the fallback.

| the outcome | what it means | the wrong answer it is not |
|---|---|---|
| the version's ref resolved | the copy that governs | — |
| the branch does not exist | the integration branch was read instead. Correct, and reported on every run that takes it | a verdict about the governing copy |
| the branch is on the remote and not in this clone | **nothing was read** | the fallback. Folding the two would read the governing copy's absence from a clone as the version's absence from the project |

The read reaches the remote for one question and opens objects only out of the clone, so a version
nobody has fetched is reported unread with the one command that would fetch it — fetching is the
role's call, not the carrier's.

### The negative is asserted, and one arm's first form reported the right colour

"Nothing is checked out" is asserted: the branch, the head, the porcelain status and a corpus
file's own uncommitted text are digested before and after a read taken from a third branch with a
dirty tree, and compared. The read takes the version's copy and not the uncommitted one, which is
what
[`schema.md § 39 → Which copy governs`](../../plugins/mjolnir/config/schema/42-s39-the-specification-corpus-and-which-copy.md#which-copy-governs-and-why-the-working-tree-is-never-it)
is for.

On a dirty tree git refuses a plain `git checkout` that would overwrite the local change, so a
planted plain checkout stays green there and only a forcing one is caught; a plant nobody forced
certified nothing. So the negative is asserted on the dirty tree and on a clean one, where a plain
checkout succeeds, and the suite asserts that the clean tree really was clean.

### A bare-revision candidate was two of the defects the facet exists against

The reading resolves two candidates and no third: the remote-tracking ref and the local branch —
what
[`schema.md § 39 → The ref is the grouping's`](../../plugins/mjolnir/config/schema/42-s39-the-specification-corpus-and-which-copy.md#the-ref-is-the-groupings-and-this-facet-declares-none)
means by a ref composed from a prefix. The composed name as a bare revision would be a third
candidate, and two defects:

| what the third candidate admitted | what it would have reported |
|---|---|
| a **tag** of the composed name | *at the version* — while the arm that decides the unread outcome reads the remote's **heads** only, so the same name is simultaneously *there* and *not advertised*. The two answers § 39 keeps apart, reached through a candidate nothing on the surface asks for |
| a `ref_prefix` leaving the composed name a revision expression | the working tree's own commit, read as the version's copy — the one thing the facet is for |

An arm reproduces it: a tag named with the facet's own prefix, at the version's commit, with no
branch of that name, which reddens if the candidate is put back. A branch is what the facet
composes throughout, as § 4.8's `ref_prefix` means — `grouping_ref_exists` looks for it among the
remote's heads.

### The claim about contradictions covers every outcome, not the arms that mentioned it

No outcome carries a verdict about whether the request contradicts the corpus, that reading being
the filing role's by
[`schema.md § 39 → the absent case`](../../plugins/mjolnir/config/schema/42-s39-the-specification-corpus-and-which-copy.md#carrier-none-and-the-two-answers-it-must-not-collapse-into-one).
The suite collects every answer it takes and makes the claim once over the set, with the reached
set asserted beside it, since a collector nothing fed would make the claim vacuously true.

The grouping rule asks its question of the resolved set, not the raw `work_item.grouping` block:
a grouping whose carrier is `none` is still written there, § 4.8's rules drop it, and asking the
raw block refused a project planning in no grouping for stating no `ref_prefix` — the right colour
under the wrong key, and a plant certifying the wrong arm. The rule sits beside § 5's, in the one
function that produces the resolved set, rather than with the facet's own glob arms.

### The roles that hold the item read it too, where the project says so

A project can want its version's specification loaded at the start and again while implementing. The
answer is a list of roles and not a second read: `while_working.roles` names which of the starting
and implementing roles run the same command, at the same ref, for the item they hold —
[`schema.md § 39 → The roles that read it while the work is done`](../../plugins/mjolnir/config/schema/42-s39-the-specification-corpus-and-which-copy.md#the-roles-that-read-it-while-the-work-is-done-and-what-narrows-their-read).

| what was weighed | what the surface says, and why |
|---|---|
| reading at every leg wherever a corpus is carried | **opted into instead.** Every project carrying a corpus today would start paying for it in the window on every item, and a corpus written for filing decisions is not necessarily one the work is held to. A project that states nothing reads at filing alone |
| the filing role as a value of the list | **refused.** It reads wherever a corpus is carried, so the entry would be a key that changes nothing |
| a size cap on what is loaded | **refused, in favour of a glob list.** A truncated specification is the wrong copy one step further on, which is the carrier's own reason for capping nothing; `while_working.files` lets the project say what is loaded |
| a narrowing list read as a corpus of its own | **an intersection instead.** A document is loaded only where both lists match it, so a glob reaching outside `files` cannot widen the read |
| an item carrying no version falling back | **a stop.** The fallback is for a version with no branch; an item naming no version has no governing copy to decide, and reading the integration branch for it would read as the version's own |

The two roles add a statement the filing role never needed: *this project does not have this role
read its corpus*. It is neither the absent subject nor a verdict, and the carrier prints it in its
own words so that a role asked to read nothing cannot report that nothing contradicts the item.
