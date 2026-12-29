## The body gate: the sections a change has to answer

`plugins/mjolnir/scripts/check_body_sections.py --self-test` runs in the `Body sections`
workflow, with no credential and no network. The rule is
[schema § 20](../../plugins/mjolnir/config/schema/23-s20-the-sections-a-pull-request-body-must.md#20-the-sections-a-pull-request-body-must-carry).

**One implementation and two callers, asserted.** A host run and a local run disagreeing about a
body is the state the facet exists to remove, so the arms render the vendored copy, execute it as a
separate process against the same planted bodies the source is held to, and assert the same exit
status and the same verdict on each. Three bodies — answering both sections, answering one,
answering neither — because a copy agreeing on green alone would agree with any implementation that
never refuses.

**The file is split at a sentinel.** Everything above the sentinel line is the rule and is what the
install step vendors; everything below is the renderer and the suite. The acceptance this carries is
[§
20](../../plugins/mjolnir/config/schema/23-s20-the-sections-a-pull-request-body-must.md#20-the-sections-a-pull-request-body-must-carry)'s
— a generated file carries no heading the configuration did not state — and it is held **on the
parse tree**: every string literal of a rendered copy is either one the vendored half already
carried or one the fixture configuration stated, and anything else is named. A whole-file render
would carry the suite's own fixture headings into the artifact.

**What a body is read from, in order.** An explicit file, then the environment variable the
generated workflow sets off the event, then the host's own CLI for the pull request on this branch.
A body that could not be read is reported as that and on a status of its own, by
[§ 11](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish): read as an
empty body it would refuse every section at once. An empty `PR_BODY` is a body and not an absence —
a body edited down to nothing is exactly what the gate is for.

What else the suite holds: a section answered at any heading level, in any case, and with the
emphasis a body wraps a heading in; the configured *nothing* answer accepted bare, as a bullet,
and without its trailing period; a section closed with a horizontal rule still read as answered; a
heading quoted inside a fence read as not stated at all; a heading stated twice refused; an empty
section refused; and the *nothing* answer with anything beside it refused, which is the arm that
makes the whole-section rule load-bearing. Every refusal is reported, never the first, so a body
missing three sections hears about three. The kinds are **computed** throughout: each arm is a
verdict over a body this suite wrote, and the one list the script carries — the sections — is
empty in the copy that ships.

**The opposite reading lives in this file.** A collecting role asks which of a project's sections
*this* change owes work under and which it closed with the configured answer — the gate's own
grammar read the other way. Whether a section closed with *nothing* turns on a normalisation — a
list marker, a trailing period, the emphasis a body wraps a line in, its case — so a role deciding
it by eye would be a second grammar. It sits below the sentinel, because it reads the configuration
and a vendored copy may import nothing of this toolkit; the arm asserting every import of the
rendered half is in the standard library holds that. It has three readings — owed, closed with
nothing, and `unheld` for a body the gate itself would refuse — and its key arm is the *nothing*
answer written as an emphasised bullet without its period, which the grammar reads as the answer
and an eye would call owed. It is no verdict about the change, and a project stating no section is
answered on a status of its own.

**The grammar is shared with the gate on open items and the heading is not**, by
[§ Nothing is deferred](../../plugins/mjolnir/config/schema/03-the-loop.md#nothing-is-deferred). How a section is
found in a body is one implementation here, which that gate imports; the heading it looks for
stays with it, because a section carried in this facet is one a project may stop stating and that
one is a section no project may stop carrying.

**What this repository is not a subject of.** `body_sections` here is `[]`, so no gate is
installed in this tree and no body of this repository is held by one. The install's own suite
exercises the artifacts, against a fixture built from the example that states a section — and the
generated workflow and its registered entry are then handed to the drift check, so the two
statements of that run are held to each other as every hand-written entry here is. The collecting
reading's own command runs in this tree for a project stating no section, and in a temporary skills
root carrying a shipped example for the arm that reads one. No run here covers the role: nothing is
deployed from this repository, so what a deploy does with a step it collected is read on the
surface.
