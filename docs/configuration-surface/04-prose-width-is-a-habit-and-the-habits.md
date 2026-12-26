## Prose width is a habit, and the habits differ

The seventh setting axis 5 carries. Where prose wraps is seldom written down in a role or in a
project's conventions, which is why it is asked for as a key rather than assumed.

There are two shapes, and the gap between them is not a matter of degree. Where a project
hard-wraps, almost every prose line lands under the width and the overruns are a short tail; where
it does not, a long line is a *paragraph*, because an unwrapped paragraph is one line however long
it is. This repository wraps.

So a single shared number would be one habit imposed on projects that never chose it, and the absent
case is an ordinary one rather than a degenerate one — which is why
[`schema.md § 8 → Prose line width`](../../plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#prose-line-width)
makes `prose_width` configuration with absence meaning no wrapping at all.

None of this supports a second setting for bodies. It covers files, because files are what a
checkout holds; the rendered surfaces are argued from the renderer, and the rule there is procedure.
