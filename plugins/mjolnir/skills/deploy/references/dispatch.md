# Deploy: a target reached by `dispatch`, steps 6 and 7

⚠️ **A dispatch made inside the port is not a shell call**, so the rails that read one — § 19's and
§ 21's — never saw it. The go in step 5 stands in that place, which is why it is asked for every
target.

**Every call to the runs port names the entry's own repository**, which is the `--root` flag
carrying what the entry's `code_root` states and omitted where it states none — the dispatch here,
and the conclusion and the log read in step 7.
[`§ 29`](../../../config/schema/32-s29-the-hosts-run-operations.md#29-the-hosts-run-operations)'s kind sits in a block a root may
narrow, and the slug a dispatch is made against is
[`§ 1`](../../../config/schema/04-s1-roots.md#a-projects-code-is-not-always-one-repository)'s per-root fact: on a
project with two repositories, a dispatch naming neither would be made against whichever the port
answered with.
