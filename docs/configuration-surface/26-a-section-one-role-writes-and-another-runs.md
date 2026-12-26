## A section one role writes and another runs

The facet is
[`schema § 20`](../../plugins/mjolnir/config/schema/23-s20-the-sections-a-pull-request-body-must.md#20-the-sections-a-pull-request-body-must-carry);
what is here is the reason for it and the questions it settles.

**What it is for.** A project can have a workflow whose single job asserts that a pull request body
states what the change needs done to an environment before it can be deployed. The role that deploys
a batch collects exactly that section out of every change the batch carries and performs what it
collected, so the body is an interface between two roles. Stated in a workflow file and nowhere
else, the heading it turns on is a body element the configuration does not carry, and a gate
enforcing a fact no configuration states is the shape this surface exists to delete.

**How it differs from the title gate.** Two properties separate them, and both change what can be
built:

| | The title gate | This one |
|---|---|---|
| What the rule reads | a pattern over the event payload, which a workflow can state inline | a body, which needs a parser |
| What `host.checks` records | an entry mirroring nothing, which the duplicate-run guard reads as never-guard | an entry whose `mirrors` names a command a person can run, which that guard reads as guardable |
| What has to be installed | one file | a checker as well, because a host run executes files and the toolkit is not one of them |

**The questions, and the arguments that settled each.** The last three were settled by reading the
facet's one reader, which showed that a step could not be expressed in the direction that mattered.

| Question | Settled | The argument |
|---|---|---|
| What makes a heading a facet rather than a convention | **Another role reads it**, stated on the entry as `read_by` | Any heading can be made mandatory, and a gate over a heading nobody collects is a contributing guide enforced by continuous integration. Writing the reader down on the entry is what keeps the test applied rather than remembered, and it is also what a refusal names — a body handed back with nothing saying who was waiting on the section leaves the author guessing |
| Whether a section can be required with no way to answer *nothing* | **No; `nothing_needed` is on every entry** | A required section whose only passing form is content turns every change needing nothing into a change that has to invent some, and what the body then carries is a sentence written to satisfy a gate. The answer also has to be the *whole* of the section: a body stating it and then listing work has said both things, and the collecting role would have to choose |
| Whether the open-items section belongs in the facet | **No** | It is required of every body with no key that turns it off, and an entry here is one a project may stop stating. Carried here, the rule would become configurable — which the rule's own precedence refuses. Its heading stays with the gate that reads it, and what the two gates share is the grammar for finding a section in a body rather than the heading |
| What carries a step a change owes a deploy — the work item, the release grouping, or this facet | **This facet, and no second carrier is added** | The question was put to the item and the grouping before this facet existed. A step is discovered while the change is written, so the item's body would state it as a prediction made before the work; a facet of the item is written through `set_field`, which the port reports unavailable on some trackers; and a grouping is a *set*, so a step carried there cannot say which change owes it. The change is also the only one of the three a gate already holds |
| Where a collected step falls against the collecting role's own act | **`when`, required of every entry** | A schema change must reach a live database *before* the image carrying the code that reads it — and a facet that only calls the step preparation leaves the role collecting it free to run it **after** the invocation. With no key, a step's timing is whatever the collector finds convenient, and the convenient place is after the act. The same argument `not_live` is required by one facet over: a project that never looked and a project that decided read identically otherwise |
| Whether who answers a step is a second axis or derivable from `when` | **A key, and the correlation is stated rather than used** | A `before` step is often a person's and an `after` step the procedure's, and a value derived from that correlation would be wrong wherever the two part. What makes the key load-bearing is a step on a database the procedure holds no credential for: with no way to say *this one is a person's*, it is expressible only as a step the collector would try to run itself |

The headings are in the repository's language, not the tracker's: the example that states two
writes its items in one language and its repository in another, and the body is a repository
artifact. A heading transliterated out of the tracker's language matches nothing a body carries.

This repository requires no section: nothing here is deployed and no role collects a section out of
a change, so `body_sections` is `[]` and the gate is installed nowhere in this tree. The rule is
exercised by the checker's planted bodies, and the install by a fixture built from the example that
states a section, with the generated workflow and its registered entry handed to the drift check
that holds every other entry here.

The reader's own suite holds every shipped example to stating `when` and `answered_by`, and
holds the examples between them to stating each value of `when`, so a row of the surface's table
that no example reaches reddens. The collecting reading, the opposite question over the same
grammar, is asserted against planted bodies beside the gate's; its key arm is the *nothing* answer
written as an emphasised bullet with no period, which the grammar reads as the answer and a role
reading by eye would call owed. The role itself is unexercised here, this project deploying
nothing: the collector's refusal for a project stating no section was run in this tree, and the
reading arm in a temporary skills root carrying a shipped example.
