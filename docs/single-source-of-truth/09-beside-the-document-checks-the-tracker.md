## Beside the document checks: the tracker port's own contract

[The document checks](02-the-three-kinds-and-why-one-of-them-is.md#the-three-kinds-and-why-one-of-them-is-absent)
and [the names sweep](06-the-second-sweep-naming-no-other-project.md#the-second-sweep-naming-no-other-project) hold a document claim; the rest hold a module, a shape or a rule — the
configuration reader `plugins/mjolnir/scripts/config.py`, whose own checks are its work item's;
the day-log carrier `plugins/mjolnir/scripts/day_log.py`, whose are likewise its own and which this
document records nowhere else; the prose-width sweep; the reply hook; and the port contract
recorded here. Each is a check of its own in `host.checks`.

The `Day log` check does not hold a measured day. That needs a transcript store, a commit history
and a day log with entries in it, and a runner has none of them. Whether the script reproduces a
project's own total is read by hand, in that project and against its own evidence.

`plugins/mjolnir/scripts/_port_suite.py --self-test` runs in the `Port contract` workflow. It is
not a document check; it holds a claim about the tree that a reviewer would otherwise be the only
thing holding.

What it holds: that the operation list and every absent case are read out of
[schema § 3](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)
rather than written in the script; that an unavailable operation comes back as the fallback stated
there and never as an error; that an advance to a status whose configured writer is not the
procedure is refused with the writer named
([schema § 4.2](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer));
and that against a configuration whose `kind` is `none` every operation is unavailable while the
report reads as a configuration rather than a fault.

It holds every one of those once per port the surface declares. The list comes off the surface's
own `# port:` markers
([schema § 26](../../plugins/mjolnir/config/schema/29-s26-the-day-logs-destination-port.md#which-section-a-ports-operation-list-is-read-from)),
so a port is held the moment it is declared. Two properties of that loop are asserted, since the
way this gate would fail is by holding the general machine against one port: that the surface
declares more than one port, and that the one `load()` answers for with no argument is among them.
Every plant is spliced into the port's own section rather than into the document: a plant on the
operation column's name would hit whichever section stated it first.

One check is the half the per-port lookup cannot see: an operation table sitting under a section no
`# port:` marker names is refused on the surface, that being an operation list no port reads and no
adapter is held to.

One check runs the file as a script, in a subprocess. The contract states *three answers, never a
traceback* — the stated fallback where a capability is absent, the result where it is present, and a
`failed` outcome naming the host's own words where a call did not go through, per [schema §
3](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s
rule that no absence is an error and that a host which did not answer is not a tracker that cannot.
A script that an implementation imports is loaded twice when it is run — once as the entry point and
once under its own name — and an exception it declares becomes two unrelated classes, which the
`except` in the invoking code cannot bridge. So `port.py` declares no class, which is asserted: an
implementation imports `_port_contract.py`, where the exceptions stand. An in-process suite has one
class and cannot see this, so the case is a subprocess. The failure is provoked with no host and no
credential: the client is absent from the path handed to the child, so the first call out raises
from inside an implementation. The verdict is read off what was printed, not off the exit status — a
reported failure and a traceback both exit non-zero.

The kinds are
[the same two](02-the-three-kinds-and-why-one-of-them-is.md#the-three-kinds-and-why-one-of-them-is-absent). Reading the operation list and the fallback text out of the
surface is **computed** — a reworded fallback travels, and a table that states the list twice, or
states an operation twice, or loses a cell out of a row, reddens rather than silently changing
what a role is told. One check is **forbidding**: that the contract itself names no tracker the
surface declares, in the slug spelling or the prose one and in any case, to the same de-slugged
grammar [check 6](02-the-three-kinds-and-why-one-of-them-is.md#the-three-kinds-and-why-one-of-them-is-absent) uses and with the kinds derived by asking the reader which `kind` values are
trackers.

### What it deliberately does not check

- **That an adapter is correct.** The gate imports whatever is installed, and what it asserts
  about an implementation is that the install is load-bearing and that the report names exactly
  the operations that implementation leaves alone. It performs no operation against a host —
  the job carries no credential, and every branch that invokes an operation runs against a double
  or a stated-empty registry rather than against whatever happens to be built. An
  implementation's **own** decisions — a cursor followed to the end, an id resolved by name, a
  guard that refuses before it writes — are held by
  [each implementation's own suite](10-beside-the-contract-each-implementations.md#beside-the-contract-each-implementations-own-suite), which
  is a different subject and a different workflow. Whether a call actually does what the
  tracker's API documents is held by neither; it is held by running it, and the measurements live
  on the work item.
- **Any module but the contract.** `plugins/*/scripts/` sits outside the sweep's strict set, an
  implementation being written in some language; that exemption is an artifact of the strict set
  being path-shaped, not a reason to exempt a module from the *tracker*-name rule. So the contract
  asserts the rule of **itself**, and nothing holds the reader beside it or the adapter modules,
  where a kind's name is legitimate anyway. A carrier root is still swept by
  [check 6](02-the-three-kinds-and-why-one-of-them-is.md#the-three-kinds-and-why-one-of-them-is-absent).
- **That a fallback is the right fallback.** Whether writing a gate result into a description is
  what a project wants where comments are impossible is a judgement, not something a check can
  read — the *fidelity* limit.
