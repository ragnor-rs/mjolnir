## 5. Readiness gate — an ordered predicate list

```yaml
readiness:                                   # required
  - { check: state_is,          roles: [initial],  stop: "…" }
  - { check: no_open_blockers,  clears_at: terminal, stop: "…" } # a § 4.2 role, terminal unset; below
  - { check: field_present,     field: "…",        stop: "…" }
  - { check: label_absent,      label: "…",        stop: "…" }
  - { check: ref_exists,        ref: "…",          stop: "…" }
  - { check: queue_position,    ahead_allowed: 0,  stop: "…" }   # reads work_item.priority, § 4.6
  - { check: code_root_stated,                     stop: "…" }   # reads work_item.code_root, § 4.7
  - { check: in_grouping,       grouping: "…",     stop: "…" }   # reads work_item.grouping, § 4.8
  - { check: grouping_ref_exists, grouping: "…",   stop: "…" }   # reads work_item.grouping, § 4.8
  - { check: assignee_matches_role, role: "…",     stop: "…" }   # reads people, § 27
  - { check: claim_free,                           stop: "…" }
```

The copies this was reconciled from **share no single check**, so a fixed sequence would be
wrong for every project. Checks are drawn from a shared library, and a failure is either flagged
or quiet:

```yaml
    check:   state_is | no_open_blockers | field_present | label_absent | ref_exists | queue_position | code_root_stated | in_grouping | grouping_ref_exists | assignee_matches_role | claim_free
    on_fail: flag | stop_quietly
    yields:  never | grouping_exhausted      # label_absent only; below
```

- **The list runs whole.** An item with four problems hears about four, rather than being
  bounced once per round trip.
- **`no_open_blockers` reads [`§ 3`](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s
  `read_blockers` and nothing else** — never a line of a body, never a title, never a work-item
  reference matched in prose. The rule that puts the edge there is
  [`§ 3 → An edge is a relation`](06-s3-tracker-port.md#an-edge-is-a-relation-and-a-body-keeps-the-reasoning-about-it).
  **Where that capability is absent the check reports *unanswered*, never *no blockers*** —
  [§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)'s rule: a tracker that cannot be asked reads
  exactly like a tracker with nothing to report. This check is *not* refused where its source is
  absent, unlike a check whose input is a facet a project **states** — where a configuration
  carrying the check and not the facet is a contradiction the reader can see. A capability is not
  stated: [§ 3](06-s3-tracker-port.md#who-declares-a-capability) puts it in the adapter, so nothing read at
  configuration time knows whether this predicate will have a source, and the answer arrives per
  item instead. So configuring this check on a tracker whose adapter has no such capability is a
  gate that answers *unanswered* for every item forever, and no reader will say so.
  **[§ 12](15-s12-ordering.md#12-ordering)'s ordering is not a second source for it.** That facet's whole output is
  identifiers, most takeable first — it carries no blocker, no state and nothing about what a
  blocker produced — so a verdict taken from an item's *presence* in that list is derived from the
  backlog's shape, and neither bar below can be applied to a reading that does not say which
  blocker is which. An ordering command may read the same relations, and that changes nothing: what
  a project's command computed is not a fact the procedure can see.

- **A dependency's bar depends on what the dependency produced.** A code dependency is satisfied
  when its code is on the integration branch; a non-code dependency only when it is finished, and
  requiring both bars stops every dependent. So the bar is this list's and never the tracker's:
  `read_blockers` answers with each blocker's own state and no verdict.

- **`clears_at` states that bar as a [§ 4.2](07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer) role, and unset it is
  `terminal`.** A blocker clears once its status is at or past that role's, read off its own
  type's list, or once it is closed with its work done; so `clears_at: code_landed` clears one
  that has merged, deployed or been accepted. ⛔ **A blocker closed without its work** — not
  planned, a duplicate — **still blocks at every bar**, `terminal` included, and **one whose
  standing could not be placed counts as open**. ⛔ **Every reader of blocker standing applies the
  one bar** — the start gate, [§ 24](27-s24-session-restore--the-readings-a-pass-is.md#24-session-restore--the-readings-a-pass-is-resumed-from)'s
  listing, a recorded plan's candidates, a yielding label's reading and a grouping run's link — so
  a listing and a start never disagree about the same item. The configuration reader refuses
  `clears_at` on any other check, a role `statuses` or any `statuses_by_type` list does not map,
  and two blocker entries stating different bars.

- **Some failures are not defects.** An item that is correct and merely early, or one whose
  board automation did not fire, stops without being flagged. A gate that flags those flags an
  item whose author has nothing to fix.

- **`queue_position` reads [`§ 4.6`](07-s4-work-item-facets.md#46-priority) and nothing else**, and a project configuring
  it while that facet's carrier is `none` is **refused, naming the facet's own `absent_reason`** —
  the gap is settled where the configuration is read rather than by a gate running a check with
  nothing to compare. What a bullet states is which facet its check reads, so a check added to the
  library above states its own and falsifies nothing written here. It is not
  [§ 12](15-s12-ordering.md#12-ordering)'s ordering: that facet says which item to *offer* and a project may
  configure either of the two without the other.

- **`code_root_stated` reads [`§ 4.7`](07-s4-work-item-facets.md#47-code-root) and nothing else.** It passes an item whose
  stated value resolves to **exactly one** of § 1's named roots, and stops all three of the other
  readings: an item that states none, one that states something no root answers to, and one that
  states two. **A project whose carrier is not `none` configures it, and is refused where it does
  not** — the inverse of the sibling above: the check is the last point before a claim is taken,
  and a role past the gate that stops instead has already read the item and reported a gap the gate
  was configured to catch. Where the carrier *is* `none` the check is refused, there being nothing
  on an item to read; and **a project with one code root may configure neither it nor the facet** —
  one answer makes the check pass every item, which reads as coverage. **What answers it is the
  same resolution the roles run**: a gate that matched the carrier itself could admit an item the
  role that resolves its root then stops on. Where a project orders it after a check that reads a
  ref in the item's own repository — `claim_free` and `ref_exists` both do — those checks have no
  root to read against and are reported unanswered by
  [§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)'s rule rather than passed. Nothing holds the
  gate to answering it through that resolution: a predicate here may have a shipped implementation
  and `claim_free` does, but no list's own execution is anybody's implementation, so what keeps the
  two from diverging is that the mapping is read in one place and a role addressing the project
  instead of the root is refused by the reader (§ 1).

- **`in_grouping` and `grouping_ref_exists` read
  [`§ 4.8`](07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into) and nothing else.** The first passes
  an item that names a grouping the facet carries; the second passes where the ref `ref_prefix`
  joined onto that grouping's own value exists on the remote.
  **Each carries a `grouping` where the project carries several and omits it where the project
  carries one** — § 4.8 resolves the single form to one entry, and a check naming none where there
  are two is handed a stop rather than the first of them. **A project configuring either while the
  facet's carrier is `none` is refused, naming the facet's own `absent_reason`**, as
  `queue_position` is: a check with nothing to read reports *unanswered* on every item forever, and
  a gate is the one role that may not ask for anything. The inverse is not required: a project may
  carry a grouping and gate on neither, a grouping having readers besides the gate.
  **`grouping_ref_exists` is refused where that grouping states no `ref_prefix`**, there being no
  ref for it to compose; `ref_exists` is what names a ref the configuration spells out.

- **`field_present` naming a field a grouping's carrier names is refused, with the field
  named.** The two entries would be one question asked twice, and a gate that states the field is a
  gate no second project can adopt without renaming its own field. It is the only pair this reader
  can decide — what any other field holds is the project's fact — so `field_present` keeps every
  other use it has, a missing weight among them.

- **`assignee_matches_role` reads [`§ 27`](30-s27-the-role-to-person-map.md#27-the-role-to-person-map) and nothing else**, and
  **it carries a `role`** — the one the item's person is compared against, named in the entry
  because the surface publishes no role vocabulary for the map. An entry stating none is refused
  where the configuration is read. **A project configuring the check while
  `people.carrier` is `none` is refused, naming the facet's own `absent_reason`**, as
  `queue_position` is: a check with nothing to compare reports *unestablished* on every item
  forever. The inverse is not required — § 27 states why the map has readers besides this check.
  **The role is resolved by lookup, never through *who am I***: § 27 marks `current_user`
  procedure, so the reading in which the check becomes *assigned to whoever is asking* is refused
  at the configuration.

### The mark that says an item is not ready, and the two roles that read it

**`label_absent` is the single statement of which label stops an item starting, and the gating
role is what puts the label there.** One statement and two readers: this list refuses an item
carrying it, and the role that sends an item back for repair sets it. A second key naming the same
label would be a configuration free to disagree with itself about which items are ready.

An item sent back unmarked reads exactly like one nobody has looked at. **Where a project
configures no `label_absent` that never yields, or more than one, the gating role has no mark to
set** —
it says so and leaves its verdict on the item, rather than choosing between two labels or inventing
a third. The filing role sets the same mark where a project files an item with its questions open,
under the subsection below, and is held to the same rule about how many labels there are.

### A label that yields once its grouping is exhausted

Some labels mark an item the person would rather write themselves, and would still rather a session
took than nothing. **A `label_absent` entry stating `yields: grouping_exhausted` stops an item only
while another item in the item's own grouping is takeable**; `never`, the default, stops it
whatever else is. Measured on an adopter: once every other item in the release was blocked, taken
or done, a start found nothing to claim while two marked items sat free.

- **Takeable is a reading, never a stated fact.** Another item in the grouping counts when it is
  open, carries no `label_absent` label (a yielding one included, or two marked items would each
  admit the other), passes the list's own `state_is` and `no_open_blockers` where it carries them,
  and no claim holds it, a ref whose work landed holding none, as § 10 reads a claim.
  `scripts/yields.py` takes the reading and names each item that held the label.
- **A reading it could not take holds the label.** Another item whose blockers or claim went
  unread, one held in another repository, a listing the tracker cut, a grouping it could not list,
  the item's own labels unread or the item absent from the listing, or a check this list carries
  that the carrier cannot answer for another item (a field, a ref, a priority, a person) each leaves
  the label stopping the item, named as unread: an item admitted over work a session could have
  taken is the one outcome the label exists against.
- **The grouping is the one the item carries**, named by `grouping` where the project carries
  several, and refused as `in_grouping` is: a project planning in no grouping, the single form
  named, or a name the facet does not carry. An item carrying no value for it keeps the label.
- **A yielding label is never [the mark](#the-mark-that-says-an-item-is-not-ready-and-the-two-roles-that-read-it).**
  An item held for questions nobody answered is held however its grouping stands.
- **A start says which way it went**: the label yielded, and the reading that showed the grouping
  exhausted; or it held, the entry failing as any other does, with the item takeable instead or
  what went unread.

### An item filed with its questions open

```yaml
open_questions:
  mode: ask | file_marked                    # default: ask
  written_on: comment | section              # default: comment
  heading: "…"
```

A request can leave a question open that only its author can answer, and some authors answer days
later in a chat. Under `ask` the filing role puts the question and files nothing until it is
answered, so meanwhile the work exists only in that chat. **`file_marked` files the item at once,
carrying the open questions and the mark this section's gate refuses**, so the work is tracked
and visible, and the gate holds it back until the questions are answered. **`ask` is the default**,
and a project stating nothing files as it always has.

- **The mark is `label_absent`'s label and no other.** A key naming a label of its own would be the
  second statement the subsection above rules out, and could name a label the gate does not refuse.
  **A project stating `file_marked` while `readiness` configures no `label_absent` that never
  yields, or more than one, is refused where the configuration is read.** With none there is no
  mark the gate refuses. With two, the filing role would be choosing which one the item carries.
- **The questions are written on the item, never only in the reply.** `written_on` says where:
  under `comment`, in one comment written after the item is created; under `section`, in the body
  under `heading`, in the item's own language
  ([§ 8](11-s8-language-register-audience--per-artifact.md#8-language-register-audience--per-artifact-not-per-project)). **`heading` is required
  under `section` and refused under `comment`**, where nothing would read it. A question in the
  reply alone is invisible to whoever answers it, and to the role that next reads the item.
- **Only a question about what the request asks for is filed open.** That is a source short of
  what the item needs, or an acceptance condition the request cannot yet support. It is not a
  question about whether or where to file the item: a duplicate, a parent, a contradiction, the
  type, the code root and the grouping are each still asked first. Filing past one of those
  produces a duplicate or a misplaced item, which the mark does not hold back.
- **The mark comes off when every question it was filed with is answered.** The filing role, run
  again on the answers, writes each answer where its question stands and drops the mark from the
  item's labels. It removes no mark while any question is unanswered, and **neither does the
  gating role**: an item carrying a question filed open is held where it stands, with its mark,
  however its other checks come out. Clearing the mark there would admit an item whose questions
  nobody answered.
- **A tracker that cannot write the mark or the questions cannot file an item marked.** Where
  `set_labels`, or `comment` under `comment`, is absent
  ([§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)), the role asks instead, as under
  `ask`, and its reply names the missing capability. An item filed without its mark reads as ready,
  which is the one outcome this mode must not produce.
