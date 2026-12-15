# The configuration surface

Every per-project fact the shared procedure needs, named once. A project states these in
`.claude/mjolnir.yaml`, relative to its **skills root**. The procedure reads them; it never
names a value itself.

**This surface is the single statement of every rule and flow of the shared procedure.** It is
the part files under `schema/`, this one first and then one per section, read in the order their
names sort; the index `schema.md` lists each of them with its subsections and states no rule. The
documents under `docs/` explain why the surface has this shape and record how each divergence was
settled; the work items track what is not yet built. None of them is a second authority — where
another text appears to state a rule, the binding form is the section here that it cites.

A gate on every change holds every document that cites the surface to it, and holds a ruling's
outcome to living here or in a **numbered** work item. No check can establish **fidelity** —
whether a paraphrase elsewhere still matches the section it cites — because a check that quotes a
sentence back at its source goes red on an innocent reword and green when a claim is reworded into
its opposite. So a document paraphrases as little as it can and cites instead, and a reviewer
covers the rest. The checks and their limits are stated once, in
[`docs/single-source-of-truth.md`](../../../../docs/single-source-of-truth.md), and not enumerated
here.

**The boundary this surface defends has a section of its own**, the next part:
[§ What the procedure models](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls) — what a
role reads from here, what a project's own command or script answers instead, and how a reader
tells a facet that is missing from the boundary working as designed.

**Absence is a configuration, not a gap.** Several of these facets have a real absent case. A
facet that is deliberately absent carries `absent_reason` and, where one exists, `revisit_when`: a
stated decision with a trigger rather than an unset value. A skill must run against a config whose
tracker is `none`, and must not report that as a broken install.

**Where the values live.** No value in the surface appears anywhere under `skills/`. The
`examples/` directory beside its index holds whole configurations for each tracker and is data
rather than procedure — it is the one place in the toolkit where a concrete status word or label
prefix is written down, and it is excluded from the "names no particular project" search by being
examples of a shape rather than any project's facts.

---
