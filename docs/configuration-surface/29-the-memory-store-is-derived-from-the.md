## The memory store is derived from the working directory

The memory third of the bookkeeping role had no store on the surface. Where it writes was found by
reading where this project's own store lives, and the answer is why the facet is not a path key:
[`schema.md § 25`](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#25-the-memory-store-and-the-tree-a-save-may-refresh-it-from).

### What a memory step rests on

| what a memory step rests on | what it decided |
|---|---|
| the store can be the agent harness's own per-project directory, named after the **absolute path of the checkout** | `derived` is an ordinary case rather than a hypothetical one, and a path key alone would not describe it |
| the shape is one file per fact plus an index file loaded at session start | `index` names a real file rather than an invented one, and the index's own line format is each project's |
| an index line such as `- [Title](file.md) — hook` | the carrier takes the line as given: the format is the project's and is not the toolkit's to state |
| delete a memory the day it is proved wrong, because a stale one is asserted with the same confidence as a true one | the read-time half of the rule, which § 24 had already taken |
| prefer recording the measurement over the conclusion — a memory saying *X is slow* rots in a way one carrying the figure and the date does not | **the write-time half**: this is `provenance` and `premise` in prose |
| the tree hazard | the hazard is real and silent, and a memory step easily says nothing about it |

**A project can repair the tree hazard itself.** The harness derives its per-project directory from
the working directory, so a worktree session gets one with no store in it — no index is loaded, and
anything saved lands where the main checkout never reads it. The repair is to run the role from the
main checkout, or to **symlink each worktree's derived directory to the checkout's**.

That repair is what `carrier: path` is for, not what `derived` plus `any_tree` is — the first
question the refusal at
[`schema.md § 25 → write_from`](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#write_from-and-the-pair-of-outcomes-a-refusal-is-one-half-of)
raises. A project that has linked its trees' directories has *made the store pinnable*: it names
that one path, every tree writes it, and the link is how the harness's own loader comes to agree
with the pin. The refused pair is the other case — a project that has done nothing, where *wherever
the session is standing* really is a different store.

**The measurement in this repository**, which has done nothing of the kind and is what the `derived`
arm is written from. The agent harness keeps a per-project directory and derives its name from the
**absolute path of the working directory**. When read, the harness held five such directories for
this one repository — the primary checkout's and one for each of four worktrees cut from it — and
the store existed under the checkout's alone. The other four carried transcripts and no store. So a
session standing in a tree had: no index to load, and nowhere a save would write that the checkout
would ever read. Nothing announced either half; the save reports success.

| what was measured | what follows |
|---|---|
| five per-project directories for one repository, one per working directory | the store is a function of where the session stands, not of which project it is |
| a store under the checkout's directory and under none of the four trees' | a session in a tree loads no index and writes where nothing reads |
| nothing in either half says so | the hazard is silent, which is what makes it a rule rather than a caution |

**A moved or renamed checkout is the same failure without a tree**, so the facet is not scoped to
the worktree branch model: the derived name changes with the path, and the old store is
orphaned.
[`schema.md § 24`](../../plugins/mjolnir/config/schema/27-s24-session-restore--the-readings-a-pass-is.md#what-a-load-may-not-assume-survived)
already lists a moved checkout among what a load must not assume survived, and this is what it
breaks. A store outside the tree is also outside `.gitignore`, so the argument that two copies are
safe where both are ignored does not reach it — these facts are neither committed nor ignored, and a
reader assumes a project's memory is in the project.
[`schema.md § 25 → Why a project cannot simply be told to write a path`](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#why-a-project-cannot-simply-be-told-to-write-a-path)
is where all three of those land.

### Why two carriers rather than one path key

A path every project writes does not survive this project. The store this repository refreshes is
the harness's own derived directory; a path written in the configuration would create a **second**
store, one the procedure writes and the harness ignores — two records of one thing allowed to
disagree. The value for a project in that position states that the harness decides and the
procedure must not guess.

The two carriers differ in kind, not degree, and the table at
[`schema.md § 25 → The carriers`](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#the-carriers-and-what-each-of-them-closes)
is the comparison: a pinned store closes the hazard by construction and owes the project one thing
to keep true, while a derived store closes nothing by construction and has every open half it leaves
reported instead. Neither is the better configuration in general; which one a project gets is a
property of where its store already is.

**Why the absent case is a carrier and not a null path.** The block is not optional — not even
written where `session.parts` names the third and refused where it does not — for a reason found by
this repository's own gate: every configuration here is held to carrying every top-level key the
surface declares, so an optional block is one three of the five shipped examples could not write.
The absent case is `carrier: none` with a reason, as every other facet's is, and it is not a second
statement of the thirds list because the reader refuses every disagreement between the two —
[`schema.md § 25 → The carrier and the third have to agree`](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#the-carrier-and-the-third-have-to-agree-in-both-directions).

No key under this block carries a default. A marked default is applied by creating whatever
blocks it needs to land in, so `# default: main_tree` on `write_from` wrote a `memory` block into
every project — including the shipped collection example, which then stopped loading, naming a
store it does not configure.

### What a refusal buys over a convention

The rule can be held in prose: run the bookkeeping role from the main checkout and reach into the
tree with an explicit path. It is correct and unenforceable. `write_from` is that rule made a value,
and it buys the **pair of outcomes** at
[`schema.md § 25 → write_from`](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#write_from-and-the-pair-of-outcomes-a-refusal-is-one-half-of):
either the one store was written, or the third refused and the reply names it. A third that quietly
wrote nothing reads exactly like one that wrote.

**Which working directory a session is standing in is read from git and never from the
configuration.** § 1 resolves a work tree against that tree's own files, so a session in a tree
resolves the *tree* as its skills root. Comparing a working
directory against the resolved root answers *yes, this is the checkout* in exactly the case the
facet is written about. What answers it instead is `--git-dir` against `--git-common-dir`, which
differ in a linked worktree and agree in the checkout — and where git answers neither, the decision
is reported unanswered rather than as the checkout, the permissive reading being the one that writes
a tree's own store.

### The index contends and the per-fact files do not

The store's shape where one exists is one file per fact plus an index file loaded at session start.
The per-fact files are safe under parallel trees — two sessions rarely write the same fact — and the
index is not, being the file every session reads and rewrites.
[`schema.md § 25 → The index`](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#the-index-is-the-one-file-two-sessions-contend-on)
makes the write an append under a lock rather than a read, an edit and a write back.

The outcome assertion — many sessions writing at once, every entry still present — **passes with no
lock at all**: twelve processes each appending one short line kept all twelve lines with the `flock`
call removed. A second arm holds the mechanism directly: with one process holding the lock, a second
writer must wait, the single assertion that reddens when the lock goes. The two arms and what each
reaches are in
[`docs/single-source-of-truth.md`](../single-source-of-truth/48-the-bookkeeping-roles-derivations-and-the.md#the-memory-store-the-write-decision-and-the-two-arms-on-the-index).

### Write-time admission, and the half a reader cannot recover

A store's failure mode is not only where it is but what gets into it. The published work on agent
memory names a poisoned store as a defect class whose sound defences are **admission at write
time** — what may be committed, with what provenance — and a **re-check at read time**, and names
prompt-level filtering of a store that is already wrong as repeatedly insufficient. A store whose
only policy is *the save writes it* has neither.

The write-time half is a preference for recording the measurement over the conclusion, because a
memory saying *X is slow* rots in a way one carrying the figure and the date does not — the reason
the form asks for the source and not only for a label.

So the entry form carries the fact, its provenance, what it was established from, and the premise it
rests on, and the admission runs before anything is written:
[`schema.md § 25 → What may enter the store`](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#what-may-enter-the-store-and-what-a-reader-does-with-what-is-in-it).
Two of those four earn their place from a direction this surface already names: a recalled fact
reflects what was true when it was written
([`schema.md § 24`](../../plugins/mjolnir/config/schema/27-s24-session-restore--the-readings-a-pass-is.md#24-session-restore--the-readings-a-pass-is-resumed-from)),
so an entry that does not say what would falsify it obliges its reader to invent the check — and a
repeated fact rendered identically to a measured one becomes a measured one by being read twice.

The rule reaches the entry's shape, not its truth: that a fact carries its provenance and its
premise is decidable, and whether the premise still holds is read against the tree by
whoever reads the fact. `asof` was left out of the form for that reason — a date says when a fact
was written, not whether it is still true, so it would answer staleness with a number that reads
like an answer.

### What the admission costs a store it cannot reach

Measured in this repository. The admission is held by the one command that places a fact in the
store, and under a derived carrier that command composes no path and writes nothing: handed a
complete entry it answers that there is no directory for it to write a fact into and no index for it
to lock. So every entry in that store is in the harness's own shape — a leading YAML document
carrying a name, a one-line description and a subject label, then the fact as prose — and not one of
them has been through the rule.

It is a **third** cost by the way it fails: the index's contention loses work and a moved checkout
orphans it, both of which a reader eventually notices, while an unprovenanced fact reads exactly
like a provenanced one forever. The table at
[`schema.md § 25 → The carriers`](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#the-carriers-and-what-each-of-them-closes)
states the three.

The read-time check meets the same wall from the other side. A reading written for the entry
form alone refuses a store-shaped entry as a file that is not one YAML document — true, and it tells
its reader nothing about what they are holding. The rules that replaced it are at
[`schema.md § 25 → What a reader does with a store whose admission never ran`](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#what-a-reader-does-with-a-store-whose-admission-never-ran),
and each of them fails in the direction that under-claims.

**The layout the carrier reads.** The store this
repository's harness keeps holds each fact as a file opening with a `---`-fenced YAML document —
`name`, a one-line `description`, and a `metadata` block whose `type` is one of a small set of
subject words — followed by the fact itself as prose. That is the one foreign layout the carrier
reads, and the surface defers to it, a store's own layout being the harness's fact.

⚠️ `metadata.type` is not a provenance: it says which part of the project a fact is about, and a
provenance is an evidence class. Reading the first as the second would make every fact in the store
*measured* by construction, which the provenance field exists to prevent — hence the rule *no key
of a foreign shape*, not a list of keys not to read.

### Reporting a fact stale rather than restating it

The read-time half [`schema.md § 24`](../../plugins/mjolnir/config/schema/27-s24-session-restore--the-readings-a-pass-is.md#24-session-restore--the-readings-a-pass-is-resumed-from)
already stated — a recalled fact is checked or reported unchecked — had nowhere to put the answer. A
reading that can only ever say *unchecked* renders **nothing checked it** and **checked, and still
true** identically, and a fact whose premise has gone has no way of being reported at all except in
the prose of whoever happened to notice.

[`schema.md § 25 → The standing a recalled fact is reported
under`](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#the-standing-a-recalled-fact-is-reported-under) is where
that lands. One decision in it is **not** symmetric: *current* over an entry stating no premise is
refused and *stale* over the same entry is not. The two answers do not cost the same. A reader who
has found the fact wrong has found that out whatever the entry says, and treating it as stale
under-claims; a reader who says the premise holds when the entry stated none has asserted the fact,
which over-claims. Refusing both would be refusing the safe answer for the unsafe one's reason.

The mechanism tells the three apart, and the exit status a caller reads keeps a stale fact off the
one a current fact gets. Whether the reader's reading of the premise against the tree is right is
outside it — the same split the admission carries.
