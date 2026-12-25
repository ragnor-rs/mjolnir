# File a work item: the built step, 3b

Contents: where the step falls and what it is run over, and what this role reads, writes and does
when `built.py decide --point file` exits 0.

[`§ 42`](../../../config/schema/45-s42-whether-the-work-is-already-built-and.md#42-whether-the-work-is-already-built-and-where-a-role-asks)
states the step, the finding and what it does. What is this role's is where it falls and what it is
run over: after the duplicate check and § 3's relationships, before anything is written, over
the request and over every **closed** candidate 2c tiered above Low.

- **It exits 0** ⇒ read the code against each bullet the request states, and against each closed
  candidate's own acceptance condition. Write one finding per item in the form `built.py form`
  prints — the request's under the identifier `request`, in the state the form gives an item
  nobody closed — and hand each one over with
  `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/built.py" check --file <the finding> --root <code-root>`.
  A refusal is fixed and handed over again.
- **Before a bullet is given `read_on`**, read
  [`§ 42 → The finding`](../../../config/schema/45-s42-whether-the-work-is-already-built-and.md#the-finding-and-what-it-has-to-carry),
  which says which bullets take it. ⛔ The reply names every bullet the answer lists under
  `unread`, with where it will be read where it has a place, whatever this role does next.
- **What comes back decides what this role does**: proceed with the finding in the reply, stop and
  put it to the person, alone and with the header "Built: go?" by
  [§ The loop](../../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest),
  or **ask, with the two offers it names**, which is the closed candidate
  whose work is absent or only partly built. § 3's duplicate outcome would send the request to that
  item. Reopening it keeps its history, and filing anew starts clean. Which one is the person's
  choice.
- **Nothing is reopened, closed or rewritten by this step.** Whichever offer the person takes is
  then carried out by § 3 or by §§ 4–6, as that outcome already is.
