## 52. Whether a request fits the project's design, judged before it is filed

```yaml
fit_check:
  runs: never | at_filing  # default: never
  sources: []              # default: []
  corpus: skip | read      # default: skip
```

The filing role can stop a request on three grounds, and none of them reads the project's design
or code to decide whether the request fits: [§ 3](06-s3-tracker-port.md#3-tracker-port)'s contradiction outcome,
[§ 39](42-s39-the-specification-corpus-and-which-copy.md#39-the-specification-corpus-and-which-copy-of-it-governs)'s corpus read and
[§ 42](45-s42-whether-the-work-is-already-built-and.md#42-whether-the-work-is-already-built-and-where-a-role-asks)'s step, each with the subject
[the table below](#how-it-sits-beside-the-three-steps-it-extends) gives it.
So a request that a ruling forbids is filed as build work wherever its wording shares nothing with
the item that would have led to the ruling. This was found on 2026-12-10 (#581), while filing a
request that contradicted a standing refusal: the conflict surfaced only because a keyword search
happened to return the item that recorded the refusal.

This facet makes the question a step: before anything is written, the filing role judges the
request against the design sources the project names and against the code, and records one verdict.

This is a facet and no further leg of [§ The loop](03-the-loop.md#the-loop), by § 42's reasoning. No `carriers`
key answers for it and no role enters it. It is a step inside the filing role, and that role's own
file says where the step falls: after the duplicate check, the relationships and § 42's step, and
before the body is written.

### What the project states

| key | what it states |
|---|---|
| `runs` | `never`, the default, runs no step and no reply mentions one, so a project stating nothing files exactly as before. `at_filing` runs it for every item the filing role is about to write |
| `sources` | the design documents the step reads, as globs relative to the code root: the rulings, the surface, a decision log, any document the project holds its design in |
| `corpus` | `read` also reads § 39's corpus, at the copy § 39 says governs. `skip`, the default, does not |

⛔ **A step that runs with nothing to read is refused.** Under `at_filing`, a project that lists no
source and states `corpus: skip` would get a verdict resting on the code alone, while reading as one
that weighed the design. ⛔ **`corpus: read` beside a corpus the project does not keep is refused**,
since it is a source somebody configured that nothing opens. A glob that matches no file is
refused when the step runs, by name, never skipped.

Under `never` nothing has to be listed, so a project can state the sources before it turns the step
on. What it does state is still held to its shape, and `corpus: read` beside no corpus is refused
under either value.

### The verdict, and what each one has to carry

The step records one verdict per item:

| verdict | what it has to carry |
|---|---|
| `proceed` | the sources and code read. The request fits, and it is filed as asked |
| `reshape` | at least one citation, and the **change** to the request, stated as the request would read after it |
| `reject` | at least one citation, the source the request **conflicts with**, and the **decision that would have to change** to admit it |

⛔ **A `reshape` or `reject` with no citation is refused**, as § 42 refuses a `built` with none. A
role may not turn a request down, or rewrite one, without pointing at where the design says so. A
citation is one of these:

| citation | what it names, and what holds it |
|---|---|
| `path` | a file in the tree, with any line it names, held to be a file there |
| `ruling` | a ruling, as `<path>#<identifier>`: the file its record is kept in, held to be a file, and the identifier that record gives it, held to appear in that file |
| `section` | a section of a document, as `<path>#<heading>` or `§ <number>`, held to its form |
| `item` | an item, as `#<number>`, a tracker key `<KEY>-<number>`, or an address, held to its form |

A `reject` names the source it conflicts with by one of its own citations, so the conflict it
reports is one it pointed at. What a citation cannot establish is that the cited text actually
forbids the request: that is the role's reading. What the carrier holds is that the reading points
at something real or well formed.

Every verdict names the files it read, and they are files, never a directory standing for
everything in it. They include at least one of the design sources the project lists, where it
lists any, and at least one file of the code. Where the corpus is the project's only design
source, the verdict names the copy it read. A verdict that read nothing, or read the code and none
of the design, is a guess, and it is refused whatever it says.

### What a verdict does, and what it never does

- **`proceed`** ⇒ the item is written as the request asked, and the reply carries the verdict.
- **`reshape` or `reject`** ⇒ ⛔ **one question goes to the person before anything is written**:
  file as asked, file reshaped, or do not file — a design question, so it also carries the option
  rejecting all three, by
  [§ The loop](03-the-loop.md#a-design-question-carries-an-option-rejecting-every-proposal-and-a-closed-question-none).
  The question carries the verdict and its citations,
  so the person sees what the recommendation rests on. Their answer decides, and the filing role
  then carries it out through its own sections.
- ⛔ **A run that cannot reach a person stops**, naming the verdict. It never answers the question
  itself, in either direction: filing over a `reject` puts work into the backlog that the design
  forbids, and dropping a request on the role's own reading loses work somebody asked for.

⛔ **The step closes nothing, reopens nothing and rewrites nothing by itself**, for § 42's reason. A
verdict that names an act it performed is refused.

### How it sits beside the three steps it extends

Each of the three keeps its own subject, and this one adds the subject none of them has:

| step | what it compares the request with | what it decides |
|---|---|---|
| § 3's contradiction outcome | what an open item states | whether to resolve the conflict before writing |
| § 39's read at filing | the corpus copy that governs the version the item is for | which copy the other judgements read |
| § 42 at `file` | the code, bullet by bullet | whether the work already exists |
| this step | the design sources named here, the corpus where `corpus: read`, and the code | whether the request should be filed as asked, reshaped or not at all |

Where the step reads the corpus, it reads the copy § 39 already resolved and does not read it a
second time. A contradiction with an open item stays § 3's outcome. A conflict with a closed ruling
or a design document is this step's `reject`, and a finding that the work exists stays § 42's.

### The fit carrier, and what it holds

`plugins/mjolnir/scripts/fit.py` is the one carrier. `decide` says whether the step runs and lists
the files its sources resolve to, refusing a glob that matches nothing. `form` prints the verdict's
format. `check --file` reads a verdict, refuses the shapes above, and prints what the role does next
and the question it puts. The carrier never reads the design or the code: whether a request fits is
a reading only the role can take, and the carrier holds that reading to its shape.

What was measured: the carrier's own suite only. This repository states `at_filing`, and no filing
has yet run under it.
