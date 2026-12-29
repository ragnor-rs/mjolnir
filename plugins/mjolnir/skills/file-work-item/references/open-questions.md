# File a work item: an open question, § 4a

Contents: asking, or filing marked where the project files such an item, and what the reply carries.

A question about what the request asks for — a source short of what the item needs, or an
acceptance condition the request cannot yet support — is asked, and nothing is filed until it is
answered. That holds unless the project files such an item marked, which one command answers:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --open-questions
```

[`§ 5 → An item filed with its questions open`](../../../config/schema/08-s5-readiness-gate--an-ordered-predicate.md#an-item-filed-with-its-questions-open)
states which questions qualify, where they are written, and when the mark comes off. What this role
does with the answer:

- **`ask`** ⇒ the question is asked, and never taken by
  [the test § The loop states](../../../config/schema/03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked),
  since an item's text is public. It is asked with its options, as a design question carrying the
  option rejecting every one, by [§ The
  loop](../../../config/schema/03-the-loop.md#a-design-question-carries-an-option-rejecting-every-proposal-and-a-closed-question-none),
  its rejection starting [a deeper round](deeper-round.md), and the pass is not finished while it is
  open.
- **`file_marked`** ⇒ the item is filed with the semantic sections the request does support, carrying
  the `label` the answer names, and every open question is written on the item: in the body under
  `heading` where `written_on` is `section`, in one comment after the create where it is `comment`.
  ⛔ **The label is the answer's, never a word chosen here** — it is the gate's own mark, and any
  other label leaves an item that reads as ready.
- **A question about whether or where to file is still asked first** — a duplicate, a parent, a
  contradiction, the type, the code root, the grouping — and one that can end in filing nothing
  alone, its header ending in "go?", by [§ The loop](../../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest).
  The mark does not hold back an item filed in
  the wrong place.
- **Where `set_labels` is absent, or `comment` is absent under `comment`**, the item cannot carry its
  mark or its questions. Ask instead, as under `ask`, and name the missing capability in the reply.
- **Run again on the answers to an item filed marked**, this role writes each answer where its
  question stands and sets the item's labels without the mark. Only once every question is answered;
  an item with one question still open keeps the mark.

The reply carries:

- **every item filed with its questions open**: the mark it carries, where its questions were
  written, and each question — or, run on answers, each one answered and whether the mark came off;
