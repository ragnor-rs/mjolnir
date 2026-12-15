# File a work item: several code roots

Contents: asking which repository the work is in, the `title_prefix` carrier, and what the reply
carries.

**Which code repository the work is in is asked for here or nowhere**, where the project carries
several code roots: [`§ 4.7`](../../../config/schema/07-s4-work-item-facets.md#47-code-root) makes it a facet of the item, the
gate refuses an item that states none, and this is the one role that writes the item in the first
place. **It is asked for and never worked out** — § 4.7 rules out the branch, the type and the
assignee as sources, and the repository is decided by *whose code it is*, not by whose need the
work serves, which no role can read off a request. Where the facet is absent, or the project has
one root, there is nothing to write and nothing to ask.

**Under a `title_prefix` carrier the answer is part of the title and so belongs to this step**,
not to § 5's writes: § 4.7 has that carrier written by the title `create_item` is handed, and
§ 4.7's match is a whole word — the value opens the title and the character after it is not one
that continues a word — so a title composed without it names no root and a title composed around
it cannot be corrected later, the facet's own no-rewriting rule applying to the title it rides. A
`label` or `field` carrier is written in § 5 with the project's other facets.

The reply carries:

- **which code repository each item was written against**, where the project carries several — and
  where its carrier is `none`, that the item states none and the root reaches a later role on its
  invocation ([`§ 4.7`](../../../config/schema/07-s4-work-item-facets.md#47-code-root));
