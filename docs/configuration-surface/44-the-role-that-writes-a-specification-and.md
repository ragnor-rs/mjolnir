## The role that writes a specification, and the half already carried

A role that turns raw source material into a specification and then into work items is not one this
toolkit carries. Such a role can move from a slash command to a skill while staying one role, which
is [§ 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#7-carrier)'s axis, so a sweep keyed on
either carrier alone reports a different number from a sweep keyed on the role.

### Where the seam falls

A project that keeps such a role and adopts this toolkit keeps the document-writing local and
rewires what it wants from the loop into calls and keys:

| what it wants from the loop | what answers it |
|---|---|
| starting and finishing an item | this toolkit's own roles, called rather than reimplemented |
| the grouping an item is filed into | `work_item.grouping` in the configuration, read from the one file rather than depending on another role's text |
| the tree an item is worked in | `branch_model.tree_dir` and the project's own tree-mechanics file, rather than an instruction to follow another role's steps |

### What the overlap is

The overlap with the roles the toolkit has is the whole of what such a role does with items:
creating the item, a duplicate search with no status filter, and the branch cut in its own tree. All
three are the filing role's duplicate check and the starting role's claim. The rest of the role is
about documents.

### Two ways to write a specification do not meet

With the overlap removed, two implementations of the role can share a sentence of description and
nothing else:

| | distilled from sources | taken from an interview |
|---|---|---|
| where the content comes from | provided artifacts, distilled | the person, interviewed question by question |
| what it validates | each document against the sources, in both directions | each document against the others, for consistency |

Reconciling them would mean adopting one and configuring the other away — a copy with a
configuration wrapper, the shape
[`schema.md § 36`](../../plugins/mjolnir/config/schema/39-s36-a-skill-that-is-no-leg-of-the-loop-and.md#why-a-utility-has-no-home-on-this-surface-from-either-direction)
refuses from both ends.

### The part with nothing per-project in it

Three rules generalise, all about the *source* rather than the document. They are stated at
[`schema.md § 11`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#what-a-source-establishes-and-the-hole-a-distillation-reads-over).
A role that interviews a person owes none of them: there is no export to parse and no referenced
artifact to look for.

Their per-project values are none, which
[`schema.md § 36`](../../plugins/mjolnir/config/schema/39-s36-a-skill-that-is-no-leg-of-the-loop-and.md#why-a-utility-has-no-home-on-this-surface-from-either-direction)
makes the sign that a shared file is wanted — except that these are not a utility: the filing role
already reads a request somebody else wrote and distils it into an item, so the leg that owes them
exists. They ship as procedure on that leg.

### What a project holding a specification keeps, and what is dropped

A project's specification — its top-level documents, its entries and its plans — does not depend on
this toolkit authoring it. Entries kept as files move onto a real tracker and the documents stay
documents. The two things that bear on such a corpus are both carried: what *holds* it is [§
38](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#38-the-documents-a-project-holds-to-a-checkable-property),
and which *copy* of it governs a given item is [the corpus
facet](43-the-specification-corpus-a-block-of-three.md#the-specification-corpus-a-block-of-three-keys-one-of-which-was-already-carried) the filing
role reads. What is dropped is the authoring.

The filing role reads a specification corpus it did not author, at the ref the item's grouping
names
([`schema.md § 39`](../../plugins/mjolnir/config/schema/42-s39-the-specification-corpus-and-which-copy.md#39-the-specification-corpus-and-which-copy-of-it-governs))
— so what a spec-writing leg would produce is already consumed by a leg that never needed one. A
project carrying no corpus files its items unchanged — that facet's absent case, and the test a
leg of [§ The loop](../../plugins/mjolnir/config/schema/03-the-loop.md#the-loop) has to pass.
