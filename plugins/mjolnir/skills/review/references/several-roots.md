# Review: where the project carries several code roots

Where the project carries several code roots, the first and the fourth of those seven are the
root's rather than the project's — the host's runs and the branch model, which
[`§ 1`](../../../config/schema/04-s1-roots.md#a-projects-code-is-not-always-one-repository) states are read per
code root — so the reader refuses a project-level read of either and this role resolves the item's
own root in step 2, once the change and its item are in hand. The tracker port is not one of
them: one tracker answers for every root of a project, so a project-level read of it is the one
answer there is.

**Then, where § 1's collection carries several code roots, which repository this change is in** —
read off its **item** by [`§ 4.7`](../../../config/schema/07-s4-work-item-facets.md#47-code-root), which is where that fact
lives, and never off the branch:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --root-for "<what the item carries>" --facets roots host
```

The runs read in step 8, the threads answered in step 7 and the record written in step 9 are that
root's, and every runs-port call in step 8 names it, `--root <that root's name>`. An item naming
no root is a stop rather than the first root — a review recorded against the wrong repository is a
verdict about a change nobody made. Where the facet's carrier is
`none` the root arrives on this role's invocation, which is § 4.7's stated absence and goes in the
reply. The value is quoted; a title handed over unquoted arrives word-split.
