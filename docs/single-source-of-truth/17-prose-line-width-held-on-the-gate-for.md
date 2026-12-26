## Prose line width: held on the gate for files, and nowhere for bodies

`tools/check_prose_width.py --self-test` runs in the `Prose width` workflow, with no credential
and no network. The rule is
[schema § 8 → Prose line width](../../plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#prose-line-width); the check
is narrower than the rule in one direction, listed below.

What it holds: every tracked markdown file — documents, the README, the surface, the skills and
the configuration examples alike — against the width **this project's own configuration states**.
The script carries no number. It reads `language.prose_width` through the shared reader, so a
project that states another width, or states none, changes this gate's verdict by editing a
configuration and nothing else. The kind is **computed**, for that reason. A tree whose
configuration carries no width makes the check hold nothing, and it says so and reddens rather
than passing — the same rule the document checks apply to a glob that matches no file.

It plants both sides. Violations that must redden — an overlong paragraph, an overlong list
continuation, a tree with no width configured, a tree with nothing tracked, a tracked file it
cannot read, a frontmatter marker that never closes — and one exemption plant per excluded kind,
each of which must stay green. Each exemption is verified by **disabling its own exclusion** and
watching that plant redden. The run prints what it planted.

The plants are compared against the tree's **own** result rather than against zero: a whole-file
assertion reads every plant as red while one real overrun is still in the tree, which would make
the exemptions untestable in a change removing overruns.

### What this check deliberately does not hold

- **A body, a pull request or a review comment.** The half of the rule that is *procedure* — the
  half every adopting project inherits — is held by nobody. Those surfaces are not files, so this
  sweep cannot see them, and the gate that does read a pull request could only guess: a
  hard-wrapped body is distinguishable from a short one by heuristic alone — line breaks falling
  mid-sentence — which reddens on a deliberate break, a pasted quotation and a list. The rendered
  half is a convention, held by the writer.
- **Anything that is not markdown.** This repository's Python carries tens of lines past the width,
  the longest half as long again. A programming language's line width is that language's business,
  and the comments inside a configuration example are annotation on a line of data.
- **Whether a wrapped paragraph is wrapped *well*.** A line of twenty columns beside one of
  ninety-nine passes, because the rule is a ceiling and not a measure of raggedness — the
  *fidelity* limit.
- **A line made long by several short unbreakable runs.** Every run is set aside before the
  measurement, so a line of four code spans and a few words passes at well over the width while
  being breakable between them — a planted 144-column line of that shape is not reported. The
  stricter reading, *one* run, reddens the ordinary citation line this repository carries by the
  dozen. Nothing in the tree is exempt by this route.
- **A document outside the repository.** A project's ordering document (§ 40) and the per-item
  working papers (§ 11) live outside every tree, where `git ls-files` cannot reach them and no
  width is stated for them.
- **The width as a configured *value*.** The sweep that forbids a configured value from appearing
  in a carrier root reads every scalar a configuration states, and a number is not one of them: a
  width is a bare integer, and a sweep that matched one would redden on every count, threshold
  and year in the tree. That leaves unguarded a role's text stating a width instead of reading it;
  the rule's reader is the writer of a document rather than a skill.
