## The day log's destination port

The destination began as one key: a directory, in the section that measures a day. That is the
shape [`schema.md § 26`](../../plugins/mjolnir/config/schema/29-s26-the-day-logs-destination-port.md#26-the-day-logs-destination-port)
replaced; what follows is the argument for the replacement.

A file is an ordinary place for a day log, and a directory addresses a file store completely. None
of the reasons below is about files being insufficient.

- **The store is read back, and not only written.** § 9's own cross-day validation already reads
  every recorded day, and against a directory of per-day text files that is a filename convention
  the surface never stated. A second reader — the role that takes a period's line items out of the
  same store — is proposed and not built
  ([`divergences-and-rulings.md`](../divergences-and-rulings.md)'s still-open list); the shape has to
  admit it. An operation with a stated absent case is what answers this everywhere else here.
- **The grain of the two values differs by consumer.** Hours aggregate across days and a
  description does not, so the store has to be readable for hours over a range without the
  descriptions being what is read — which a store addressed as *a directory of entries* cannot
  express and an operation can.
- **A store that is not a file has no directory.** A spreadsheet, a document or a worklog is
  addressed by an identifier and a tab, and the artifact store's own `dir`
  ([`schema.md § 11`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe))
  cannot carry one either.
- **The day-log role's own rules were written in one carrier's vocabulary.** *A redo deletes the
  file and writes a new one* is how a file is rebuilt whole; a spreadsheet row is replaced, and a
  store with no delete would be patched in place — the thing the rule exists to forbid. The rule
  was right and its statement was not portable, which makes this a port rather than a second key,
  and the same reading reaches every other place that skill said *the file* where it meant *the
  entry*.

### The section a port's operation list is read from had to become a parameter

The contract finds an operation list by its table's column headers and refuses a second one:
appending a second table with those headers to the surface and asking for the list comes back
refused, the operation list stated more than once and the tables free to disagree. That refusal is
correct, and it made a second port impossible while the section the contract read was a constant —
[`schema.md § 26 → Which section`](../../plugins/mjolnir/config/schema/29-s26-the-day-logs-destination-port.md#which-section-a-ports-operation-list-is-read-from)
is the shape that resolved it, chosen over a sibling module.

A second copy of the contract per port would be a second place a fallback could be defaulted — the
defect the contract's own docstring refuses — so what is parameterised is the lookup, and a port is
three facts carried by one marker on the line stating its kind.

Two near-miss spellings of the marker come back **dropped**, not refused — a clause that lost its
colon, which is indistinguishable from English prose, and a capitalised keyword, matched
case-sensitively like every other clause there. What catches a marker lost that way is the contract,
not the reader
([`schema.md § 26 → Which section`](../../plugins/mjolnir/config/schema/29-s26-the-day-logs-destination-port.md#which-section-a-ports-operation-list-is-read-from)):
its section's table then belongs to no port, which is refused as an operation list nothing reads.
The reader's inventory comparison catches it only where the surface is left declaring no port at
all; with another port still declared the inventory is non-empty and that comparison is silent.

### Where the directory went, and why it is still not required

The directory key moved under the kind it was always addressing —
[`schema.md § 26 → What each kind`](../../plugins/mjolnir/config/schema/29-s26-the-day-logs-destination-port.md#what-each-kind-of-destination-block-carries).
It is deliberately unmarked, as § 3 leaves the three state-mapping keys in its per-kind blocks:
whether a project needs a destination at all is the carrier axis's question, so an absent directory
is a decision this reader cannot tell from an oversight.

The reader reports it instead, as it does an unset evidence script: a project mapping the day-log
carrier and stating no directory for the file kind gets the key in `unavailable`, and the role says
what it could not record —
[`schema.md § 11 → A report names what it could not establish`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish).

The conditional marker does not fit. The kind defaults to the file kind, so a condition on that kind
fires for every configuration — including one that writes no `day_log` block at all, which the
reader's own defaults create on the way past. Marking the directory conditionally required would
refuse a project that maps no day-log carrier, the one project certain not to need it.

### The grain, and the address

One entry per day per project, which the skills root already decides —
[`schema.md § 26 → One entry per day`](../../plugins/mjolnir/config/schema/29-s26-the-day-logs-destination-port.md#one-entry-per-day-and-the-day-belongs-to-one-project).
One entry per day across projects, with the project named inside the entry, loses to a rule the day
log already carries: the entry is the two values and nothing else, which a project name inside it
would be the first thing to break. A shared timesheet, the first store two projects would write to,
is answered by the store partitioning, not by the entry growing a third value.

A destination block carries an address and never a credential, so this surface declares no key for
one —
[`schema.md § 26 → The store's address`](../../plugins/mjolnir/config/schema/29-s26-the-day-logs-destination-port.md#the-stores-address-and-what-may-not-be-written-beside-it).
That bounds what may be written in the block, not which kinds may exist: the credential is named in
`environment.inherits` and carried by the shell, exactly as a tracker kind behind a service does it.

### The spreadsheet kind, and the three things it had to settle that a directory never did

The kind was stated for the reading half of this port —
[`schema.md § 26 → The destination's operations`](../../plugins/mjolnir/config/schema/29-s26-the-day-logs-destination-port.md#the-destinations-operations-and-what-each-absence-does).
A directory answers a period by being listed and parsed per entry; a spreadsheet already holds a
column of figures against a column of days, which is what a period's consumer sums. The
descriptions ride in a column of their own and are not a period's line items, which are stated at a
grain the day log is deliberately below.

**The sheet's shape is the project's.** A person who already keeps a timesheet has their own header
words in their own order, so the kind configures a mapping from the surface's three roles to the
sheet's own words and resolves it against the tab's header row —
[`schema.md § 26 → What each kind`](../../plugins/mjolnir/config/schema/29-s26-the-day-logs-destination-port.md#what-each-kind-of-destination-block-carries).
Every way that resolution fails is a refusal naming the key: a word the sheet does not carry, a word
two of its columns carry, two roles landing on one column. A fixed layout would refuse every sheet
that already exists, and a looser mapping fails without a refusal: a figure written into whichever
cell happened to be third reads as a run that worked, and the period read back is short with
nothing saying so.

**Values, never formulas, on the read as well as the write.** A summing formula in the sheet is a
second statement of the period and a stale one is a wrong invoice, so the write asks the host not to
parse what it is given and the read asks for what was *entered*, not what is displayed. A formula in
the hours cell is therefore an unreadable day, never the number it currently shows.

**Nothing holds a spreadsheet against two writers**, and that is reported —
[`schema.md § 26 → What each kind`](../../plugins/mjolnir/config/schema/29-s26-the-day-logs-destination-port.md#what-each-kind-of-destination-block-carries).
The file kind makes *one entry per day* a property of the file system by opening
exclusively; a spreadsheet has no such call and the host publishes no compare-and-swap. So the write
reads the day back and **fails naming both rows** where it finds two, and a person removes one.
A second row is still possible; what the kind guarantees is that no period is answered with the
doubled total.

A date cell holding a real date comes back as a serial number, and the epoch those count from is a
property of the spreadsheet this host's API does not publish — so such a row is reported as one the
kind cannot place in a day, not placed by guessing an epoch. That is the fail-closed direction, and
the row is reported apart from the days for the reason § 26 gives.

### What `locate` may answer with once an address is private

The spreadsheet's identifier is marked `# private`, and the mark bounds the port's own reporting
operation. `locate` exists so a role can say where an entry landed, and § 28 keeps a private value
out of every report — so under this kind `locate` names **the tab and the row** and never the store.
That is the capability answering, not its absent case: a tab and a row say more than the fallback's
configuration name to whoever can reach the sheet, and nothing to whoever cannot.

The same bound reaches a failure's wording: every refusal quotes the call it made, and the
identifier is in that call's URL path, so what is quoted is the part of the path *after* the sheet —
the range, the tab and the operation.
