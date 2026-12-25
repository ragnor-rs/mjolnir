# File a work item: the fit step, 3c

Contents: how the step sits beside the others, and what this role reads, writes and does when
`fit.py decide` exits 0 or 1, and what the reply carries.

[`§ 52`](../../../config/schema/55-s52-whether-a-request-fits-the-projects.md#52-whether-a-request-fits-the-projects-design-judged-before-it-is-filed)
states the step, the verdict and what it does, and how it sits beside § 3's contradiction outcome,
§ 0a's corpus read and § 42's step. What is this role's is where it falls: after 3b, once per
confirmed item, and before section 4 writes a body.

- **It exits 1** ⇒ a source matches no file. That is a stop naming the glob, never a step run
  over the sources that did match.
- **It exits 0** ⇒ read the request against every file it lists, against the corpus copy § 0a
  already read where it says `corpus: true`, and against the code the request would touch. Write
  the verdict in the form `fit.py form` prints, and hand it over:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/fit.py" check --file <the verdict> --root <code-root>
  ```

  A refusal is fixed and handed over again.
- **What comes back decides what this role does.** `file` ⇒ carry on to section 4. `ask` ⇒ ⛔
  **put its question to the person through the harness's question tool before anything is
  written**, with the header, the options and the citations it prints, in a call of its own,
  the header ending in "go?", by
  [§ The loop](../../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest).
  It is a design question:
  its options are three proposals, filing nothing among them, and last the rejection of all three
  with its description, which the carrier prints once and nothing here adds again, by
  [§ The loop](../../../config/schema/03-the-loop.md#a-design-question-carries-an-option-rejecting-every-proposal-and-a-closed-question-none).
  The answer decides: file as asked, file the reshaped request, file nothing and say so, or none of
  them, which is [a deeper round](deeper-round.md) before anything is filed. ⛔ **A run that cannot
  reach a person stops here** and answers for neither side.
- ⛔ **Nothing is filed, closed, reopened or rewritten by this step.** Whichever answer the person
  gives is carried out by sections 4–6, or by filing nothing.

The reply carries:

- **where the project runs the fit step**, each item's verdict with what it read and cited, and
  for anything but `proceed` the question put and the person's answer as it came back;
