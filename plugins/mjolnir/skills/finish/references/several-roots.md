# Finish: several code roots, steps 1, 2 and 6

Where the project carries several code roots, two of those are the root's rather than the
project's — the branch model and the host's runs, which
[`§ 1`](../../../config/schema/04-s1-roots.md#a-projects-code-is-not-always-one-repository) states are read per
code root — so the reader refuses a project-level read of the slug or of `host.checks`, and this
role resolves the item's own root in step 2, once the item is in hand.

**Then, where § 1's collection carries several code roots, which repository this item is in** —
read off the item by [`§ 4.7`](../../../config/schema/07-s4-work-item-facets.md#47-code-root), with the same command and the
same mapping the starting role ran. Here rather than in step 1, because the item carries the
answer; and before step 3, because the commit is the first act that addresses a repository:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --root-for "<what the item carries>" --facets roots host
```

An item that names no root is a stop and the first root is not the answer. The branch is not the
source of this fact — § 10 composes it from the prefix, the number and the title and it
carries no repository — and where the facet's carrier is `none` the root arrives on this role's
invocation, which the reply names as § 4.7's stated absence. The value is quoted, since a title
handed over unquoted arrives word-split and § 4.7 stops on a list where it expects one string.

Step 6's `settle`, which waits in the background as it does there:

Where § 1's collection carries several code roots, the call names the one step 2 resolved —
`--root <that root's name>` — since a project stating this port's kind per root has no
project-level answer and the port says so.
