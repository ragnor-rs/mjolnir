## Beside the contract: each implementation's own suite

`plugins/mjolnir/scripts/adapter_suites.py` runs in the `Adapter suites` workflow, with no
credential and no network. It asks the port what is installed and runs the test file beside each
implementation, `_<module>_suite.py`. It is one entry rather than one per tracker: a gate entry per
implementation would spell a tracker's name in this repository's configuration and again in a file
name, and a port's own package is the one place in the toolkit where the thing behind it may be
named. It is one entry across the ports as well: the runner asks the surface which ports there are
and sweeps each one's package, so a new port's implementations are covered the moment they land.
Beyond running the suites it asserts that every declared port has an implementation installed, and
that each implementation has a test file.

What it holds is per implementation, and the implementation states it: the contract's suite reaches
none of it. For the board behind `kind: github-projects` that is every list read whole or refused
rather than returned short — the measured ceiling being a first page that reads as a complete
answer — every id resolved from the board by the name a configuration gives, every value shaped by
its own column's type, and every operation that writes reading the item first, so that a number
naming a pull request is refused *before* the write rather than after it. Where a milestone is the
grouping it is also that every item in it is read, that one off the board stays in the set and is
named, and that what the milestone cannot hold is reported — the omissions being
[schema § 4.8's](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)
to list. The matching of a value to a milestone is one module, read by both kinds on that host.

For the cards behind `kind: trello` it is a different list, because the tracker is: a state resolved
to **one** list by name, with an ambiguous name and a name the board does not have both refused
rather than resolved by position; a card number resolved through the board's own index, re-read once
before refusing, because the number is relative to its board and is not an address any endpoint
takes; the number read from the field and parsed from the URL in that order, the URL arm being the
one a real interface over this tracker makes necessary; a collection refused at the host's ceiling,
there being no cursor to follow; a filing that resolves the `initial` role, because a card cannot
exist with no list; and every write that carries text held to `policy.forbid_on_item` before the
call, rather than asking a role to observe it.

The forms that decide whether a span belongs to a barred class are one module,
`adapters/_policy.py`, not one per implementation — the rule they answer being
[schema § 3 → A write forbidden by policy rather than by capability](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#a-write-forbidden-by-policy-rather-than-by-capability).
Two modules carrying one grammar are two statements allowed to disagree. What stays per
implementation is the **refusal**, whose wording names the thing a write was about to reach — a
card, an item.

For the issues behind `kind: jira` it is a third list again, and the tracker is the reason: the
identifier is a **key** and not a number, so the guard every operation resolves through is that the
key belongs to the project this configuration states — a key resolves across the whole site, so one
from another project answers perfectly and every write lands in somebody else's backlog. Beside it:
a status reached by the transition that **leads to** it rather than by the transition's own name,
with a word no move reaches refused and both readings of that stated; a dependency whose direction
is held by a **round trip** rather than by reading the call, because the write and the read are two
separate chances to invert the tracker's own inward-against-outward wording; a body rendered to the
document shape this tracker takes and read back from it, with the shapes that do not survive named
in the module and asserted to come back as the text they were written as; a search bounded by the
project, which is the host's own requirement rather than a convenience, and every term quoted into
its operand so that no caller can narrow the states a duplicate check covers; and a field addressed
by **name** and resolved against the site's own catalogue, every custom id being site-specific;
a list written by the element type the catalogue states, replacing what was there and read back;
and the fields a filing owes sent in the create itself, one nobody supplied refused before it.

The address and the credential are resolved above the transport, which is a *seam*, per
[schema § What earns a test](../../plugins/mjolnir/config/schema/03-the-loop.md#what-earns-a-test-and-what-makes-its-red-believable)
— resolved inside it, both guards are walked past by the substituted transport, and
a site carrying a path and a shell holding no token read as calls that went out and were
answered. The suite
asserts the transport is **handed** an address and a credential rather than reading either. In
the port's own suite, the kind a double is registered against is derived from a stated word, not
chosen from the set the surface states, which would leave no uninstalled kind once every
implementation lands.

Two of the card implementation's properties are about the report rather than the call. The first
is
[schema § 14's own rule](../../plugins/mjolnir/config/schema/17-s14-what-a-role-holds-and-what-may-cross-the.md#nothing-credential-shaped-leaves-for-a-surface-outside-the-project)
that a refusal never quotes the value it refused: the key and the token travel as query
parameters on this tracker, so every failure message quotes a call that carries them; the suite
plants recognisable values in the shell, fails a call, and asserts the message names the two
**variables** and contains neither value. The second: the four operations that carry a person's
text each refuse a planted barred span with the write unmade, beside a sentence that has to stay
green.

Two kinds, as everywhere here. **Computed**: the operation set is compared against the list
[schema § 3](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)
states, so an operation the surface grows is unimplemented-and-unaccounted-for rather than quietly
missing, and the implementation names the ones it leaves out on purpose in one place the suite
reads. **Forbidding**: no shipped carrier — skill, command or hook — carries a board, field, card
or option id, in any of the spellings the host hands out. That sweep is the mechanical half of
`resolve: by_name`, and the shape it forbids is a table of option ids pasted
verbatim into one skill after another, with the same ids inlined again in the mutations beside it.

An implementation with no test file beside it is a failure named in the run: its script imports no
test file, so nothing else would show that one is missing. Finding no implementation at all is a
failure too, since a runner holding nothing reports green.

A suite lives in a module beside its implementation. A file carrying both can exceed the host's
per-file patch limit (about a hundred kilobytes), and the gate on the change refuses a
**modified** file nothing read. The suite's module name opens with `_`, the port's own rule for a
module in `adapters/` that is not an implementation: discovery skips those, and the runner reads
the same rule — a suite imports the names it exercises, `KIND` among them, so without it a suite
counts as a second implementation of its own kind.

### What it deliberately does not check

- **Anything the host does with a payload.** Every case answers through the seams the
  implementation names — the client call, and the one probe that reads a failure rather than a
  body — so a suite here cannot establish that a mutation lands, that a cursor the host issues is
  the one it accepts back, or that a column holds what was written into it. That half is driven by
  hand against a live board and recorded on the work item.
- **That a fallback or an absence is the right one.** Three operations have no implementation
  behind the board because an issue has no check-item object; whether writing a task list into a
  body is what a project wants is the judgement behind the fallback, not something a check reads.
- **Which implementations ought to exist.** The runner reports what is installed. A kind the
  surface states and nothing implements is a work item, and the port already reports it apart from
  a project that needs no tracker.
- **An implementation renamed to open on an underscore.** It stops being an implementation by the
  package's own rule, so it leaves the discovered set and nothing reports it. A module that omits
  `KIND` is reported.

### The one kind of plant that cannot be in-suite

The sweep for ids plants one of each spelling the host hands out and asserts the grammar reddens on
each, beside a sentence about ids that has to stay green; the refusals around a short list plant a
page that claims a successor with no cursor, a cursor the host repeats, and a cursor that never
ends. The behavioural half cannot be planted from inside the suite, because the thing to plant is
the code under test: those assertions are proved to bite by breaking the implementation, running
the suite, and reading *which* assertion goes red — the break undone from a copy of the file. The
breaks, and the assertion each one reddens, are recorded on the work item.

The fixtures follow from what such breaks find. A fixture thin enough that the operation fails for
another reason lets an assertion about a refused write pass while the write was unreachable.
So a pull request's payload answers in the same shape an issue's does, and a fake answers every call
the host would answer — a fake that refuses an unexpected call turns a behavioural red into a
traceback. A value computed inside an assertion — `item_number(card) == 75` written out — raises
where the comparison is, so removing the arm under test ends the run having printed no failure at
all; every read of an operation's answer goes through a helper that reports a refusal as a value.
A fake whose two answers about one card are built separately can disagree, so that
an archived card reads back open against the fixture; the single-card answer is read out of the
same index the collection answers with.

A fixture URL is a shape, not one read off a live board: the sweep in `tools/`, whose other half
is [the surface's rule that no value appears under a
carrier root](../../plugins/mjolnir/config/schema/00-the-configuration-surface.md#the-configuration-surface), refuses a real one.
