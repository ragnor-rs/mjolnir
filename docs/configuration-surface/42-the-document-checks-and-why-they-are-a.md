## The document checks, and why they are a facet

A project can hold its documents to a declared reference graph, and its checks can be classified by
what a failure of each one says. A checker of that kind is often a script that no sweep over file
names finds, so a claim about what a project already has is checked by asking which script names
more than one document, as
[`schema.md § 36`](../../plugins/mjolnir/config/schema/39-s36-a-skill-that-is-no-leg-of-the-loop-and.md#36-a-skill-that-is-no-leg-of-the-loop-and-why-none-is-carried-here)
requires of any such count.

### The admission question, which had to be answered before any of it was built

The closed list at [`schema.md § The loop`](../../plugins/mjolnir/config/schema/03-the-loop.md#the-loop) admits
**roles** and says nothing about a facet, as
[`schema.md § 36`](../../plugins/mjolnir/config/schema/39-s36-a-skill-that-is-no-leg-of-the-loop-and.md#36-a-skill-that-is-no-leg-of-the-loop-and-why-none-is-carried-here)
states. Five sections already carry per-project facts whose only consumer is a check or a hook, and
none is on that list, so
[`schema.md § 38`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#38-the-documents-a-project-holds-to-a-checkable-property)
is carried on § 34's reason: the per-project values arrive already written as data. The item's
framing as a role is refused rather than honoured: nothing is added to the loop, no `carriers` key
answers for this, and no role enters it.

### One root is false for a set whose members are addressed by name

A checker can hold reachability from a single document. That is false of this repository: each role
carrier is loaded by name by the harness and named by no document, so a single-root reading reports
every one unreachable, which is why
[`schema.md § 38 → The two edges`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#the-two-edges-and-which-of-them-is-enforced)
states a list of entry points. No count is written for it, since it is the length of the carrier
directory and changes with the loop. A project that states every document an entry point has turned
the check off and can read that off its own configuration.

### The first real run reported a correct document as broken

The check's first pass over this repository's documents produced one failure, and the assertion was
what was wrong — the reading
[`schema.md § 38 → What a red says`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#what-a-red-says-and-what-stays-in-a-projects-own-script)
exists to force. A cell carrying `` `high \| medium \| low` `` was reported as a row with two cells
too many: the pipes are escaped, the document renders as written, and the count was of the raw
character. A pipe after a literal doubled backslash *is* a delimiter, which a look-back
implementation gets wrong and a consuming one gets right.

### Three plants that certified nothing, each found by disabling the mechanism

Every arm was verified by breaking the thing it names and watching the suite redden —
[`schema.md § 38 → Every check carries a violation`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#every-check-carries-a-violation-it-reddens-on)
states. Three plants did not survive it:

| the plant | why it certified nothing |
|---|---|
| a fence delimiter shown inside another fence | the block held only the two delimiters, so with the matching rule disabled the outer fence closed early, the inner one opened and closed, and nothing was left for any check to see. It now carries a ragged table, which is what the matching rule decides |
| a tilde fence that closes | the same shape: inert prose inside it stays green whether the delimiter is recognised or not |
| a path that is not a governed document | written as a bare path in backticks, it was reachable only by the loop over documents already known, so no mutation of the edge reader could have reddened it. It is a **link** now, which is resolved and then tested against the governed set |

One plant is kept with its limit written down. The smallest legitimate table — one row and its
delimiter — is decided by the delimiter counts agreeing and not by the run-length guard beside it,
measured by widening that guard and watching the plant stay green. The guard's own
subject is a *lone* line of pipes, whose red belongs to the block check and is planted there.

The reader had five plants sharing one refusal: absence, a container and a blank value had been one
branch, so the suite asserted one arm three times and reported two it had never exercised. The
branches are split, and every one of the facet's thirty-eight planted violations names its own.

### A ban fails the document that states it

A forbidding entry with no scope holds every governed document, including the one that defines the
ban, which has to name the banned thing to define it. So
[`schema.md § 38 → Which documents a forbidding entry holds`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#which-documents-a-forbidding-entry-holds)
lets an entry narrow itself with `covers` and take documents out with `exempt`, each exemption
carrying its reason. Both keys are omitted rather than defaulted to an empty list: the absent key
keeps the unscoped meaning, while an empty list would read as a decision and hold nothing, the
state the facet's `graph: []` refusal exists against.

A scope glob matching nothing is reported by the check rather than refused by the reader, because
the reader opens no tree: it holds the shape, and the check, which reads the governed set, holds
the match. An exemption is judged against what its entry would otherwise hold rather than against
the whole governed set, because an exempt glob that only matches documents `covers` already leaves
out reads as an exemption doing its job and does nothing.

### What the facet cannot express

This facet expresses four kinds of thing: the governed set, the graph, the forbidden names and a
document's own blocks. A project's checker can hold others that are computed properties of its
subject matter — whether a term defined in one document has a home in another, whether a figure is
stated where the stage that owns it holds it — and
[`schema.md § 38 → What a red says`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#what-a-red-says-and-what-stays-in-a-projects-own-script)
leaves every one in that project's own script. A key pointing at a command that answers such a
question would satisfy the boundary's letter and leave the project writing the whole procedure.

### Two keys the edges needed

Two keys of
[`schema.md § 38 → The two edges`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#the-two-edges-and-which-of-them-is-enforced)
answer rules a project's own documents can follow:

| the rule | the key |
|---|---|
| a document is named by a **slug** and never by its filename, so its declared edges read as dropped | `named_as`, a row's own spelling, with the path as the default and a link resolving either way |
| a project declares **no reference graph at all**, and under two states its only options are to list every edge its text happens to carry — turning on a graph it never asked for — or to be red for ever | a third state, `may_name: null`. Warned about rather than refused: a project in that position is a legitimate configuration, so the run names the rows it does not enforce and says which checks hold nothing, which is the shape the quoting kind already had |

Two things look like a defect in the project and are the facet's shape:

- A **derivation table** kept inside a document makes edges out of its cells. The facet moves that
  record into configuration, so under § 38 those rows are not in the document at all — the exclusion
  a checker would need is made unnecessary rather than expressed.
- A per-**citer** exception, where one document counts as named only in a form that cannot mean
  anything else. **The facet does not express this**: a key for it would be a map per row carrying a
  pattern per citing document.
