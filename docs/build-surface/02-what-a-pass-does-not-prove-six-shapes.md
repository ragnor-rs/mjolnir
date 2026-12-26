## What a pass does not prove: six shapes

[#66](https://github.com/ragnor-rs/mjolnir/issues/66) named two of these; the facet they were
written into is
[`schema § 17`](../../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts).
The shapes are:

| the shape | how it happens | what defeats it |
|---|---|---|
| a **replay** — the build reports work it did not do | the build cache is switched on in a properties file and nothing in the stated gating command defeats it; a flag whose subject is the build *daemon* does not | not a flag: the cache and the incremental state, each named |
| a **suite that never ran** — its dependency was absent and skipping is correct | suites gated on an environment variable nobody set, [covered in the sibling document](../configuration-surface/16-a-tier-that-executed-nothing-and-the-build.md#a-tier-that-executed-nothing-and-the-build-that-said-so) rather than here | the executed count, which is [`schema § 16`](../../plugins/mjolnir/config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran) |
| the **wrong root** | only the host's invocation reproduces the finding | [the root](01-a-verdict-is-a-command-a-root-and-a.md#a-verdict-is-a-command-a-root-and-a-condition), stated with the command |
| the **wrong tree** | a constant container name sends every exec to whichever stack holds that name — the linters then report on another branch and exit zero | [`schema § 10 → Which tree a verdict belongs to`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#which-tree-a-verdict-belongs-to) |
| a command that **repairs what it judges** | the command carries `--fix` or `--write`, or a host workflow runs the rewriting form and reports the diff | nothing in the facet today |
| a **deploy** that replays | a named volume over the content directory is seeded from the image only while it is empty, so a deploy pulls a new image and serves the old code | emptying the volume — a state to destroy, not a form of a command |

A form of the command cannot be what defeats staleness. Two staleness defeats
are not forms of anything: a volume that has to be removed first, and a
generated source tree that has to be rebuilt before the type checker is believable. A string naming
a flag expresses neither. What the facet says instead is
[`schema § 17 → What a pass does not prove`](../../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#what-a-pass-does-not-prove-and-the-command-that-defeats-a-stale-one):
`invalidate` is a **command**, absent where nothing can go stale.

None of that changes what the procedure may know, by
[`schema § What the procedure models`](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls):
each of these is a command or a state the project names, and the procedure runs it and reads an exit
status.
