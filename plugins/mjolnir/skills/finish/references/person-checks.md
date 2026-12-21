# Finish: a check a person answers, step 7

- **A check whose answerer is a person is not this role's to answer, and reading the diff is not
  an answer to it.** Read whatever record already exists — the reviewing role writes one about its
  own pass, [`skills/review/`](../../review/), and that is a disclosure rather than an answer to any of
  these checks — or hand the check over with its own stop message and the state the change is in.
  A `done:` check a person answers is not the merge ask either. Where one is put to the person,
  the question carries the change's address the same way, by
  [`§ The loop → The ask names the change by its address on the host`](../../../config/schema/03-the-loop.md#the-ask-names-the-change-by-its-address-on-the-host).
- ⛔ **Before any such check is put, the running change is back as this pass and the review found
  it**, by
  [`§ 53`](../../../config/schema/56-s53-the-running-change-a-persons.md#the-running-change-as-the-role-found-it-and-a-step-it-cannot-take).
  Read the state the plan run or its tests left, and return it; a try-it target stays up. A step
  the session is refused, such as starting a stopped stack, is put to the person on its own, once,
  with how to confirm it. Its result is read back before the check is put, and it is never part of
  the check's question. A step not done is put again, and the check is not.
- ⛔ **`human_verification` is put only after this role has exercised the running change itself**,
  where the project names a target for it.
  [`§ 53`](../../../config/schema/56-s53-the-running-change-a-persons.md#53-the-running-change-a-persons-verification-is-handed-with)
  states the rule, the order and what the ask carries. What is this role's is the commands, in
  that order, before the check is put:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/try_it.py" decide
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/try_it.py" start --tree <tree> --head <the change's head>
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/try_it.py" form
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/try_it.py" check --file <the run record> --tree <tree>
  ```

  - **`decide` exits 3** ⇒ no target is configured. The check is put as before, and the question
    says that no target is configured.
  - **`start` exits 1** ⇒ a stop. Either the tree or the target was refused, or the target did not
    come up. No step ran, so the check is not put, and the reply carries the refusal or the exit
    and tail it printed.
  - **Otherwise**, run every step against the running target. That is each step `start` lists,
    unchanged, its addresses the tree's own, then this change's own steps, which this role writes:
    its writes, its refusals and its edge cases, not only its reads. Every address a step names is
    one `start` printed for this tree, never one the configuration states for another, by
    [`§ 53`](../../../config/schema/56-s53-the-running-change-a-persons.md#the-address-a-trees-stack-answers-on). Return what
    each write changed, and record the run in the form `form` prints. A step that cannot be run is
    recorded as not run, with why.
  - ⛔ **A change read by eye against a design carries a `visual` step for each page and width a
    person reads**, by
    [`§ 53`](../../../config/schema/56-s53-the-running-change-a-persons.md#a-visual-change-and-the-design-it-is-read-against).
    The change is visual where a criterion or a plan line reads it against a design, where the
    item links a design file, or where a document the project keeps names a design source for
    what the change touches. Each step carries
    `design`, one pair for each page at a width with the frame read from that source, or
    `no_design_because` where no source exists. Under `none` the check composed by hand carries the
    same pairs in a group of their own after the steps.
  - **`check` refusing** ⇒ the record is fixed and checked again, never worked around.
  - **`check` holding** ⇒ post its `comment` on the change as printed, then put its `question` as
    the check, as printed and never reworded. The comment's first line is the marker the merge
    guard and step 8's precondition 6 read the run by, so a comment retyped without it is no
    run. Where it reports steps not run, the question already names them, and it is put that
    way. A check put with no carrier composing it is laid out by
    [`§ 8`](../../../config/schema/11-s8-language-register-audience--per-artifact.md#what-a-reply-says-below-the-opening-and-where-the-rest-goes)'s
    grouping all the same: the change, what runs and how to reach it, what was observed, the ask.

  ⛔ A target the project marks live is never started for this: the reader refuses one at the
  load, and `start` refuses one again.
- **The answer that comes back is written down by this role, on the change, naming who answered and
  what they saw.** An answer arriving in conversation and living only in this reply is one the next
  pass cannot read ([`§ 11`](../../../config/schema/14-s11-session-context.md#a-role-boundary-is-a-window-boundary-and-the-artifact-is-what-crosses-it)),
  and § 13 asks for a record. Nothing is ticked on the strength of an answer that was not recorded.
  It is recorded under the check's own name, with the verdict and the head it was put about:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/enforce.py" record --change <owner>/<repo>#<number> \
    --question <the check> --head <the head it was put about> --verdict '<the verdict>' \
    --given '<the answer as it came back>' --by '<who answered>'
  ```

- ⛔ **Each such check is put on its own and answered before the merge ask, never in one question
  group with it**, by
  [`§ 7 → A done check a person answers holds the merge before the ask does`](../../../config/schema/10-s7-carrier.md#a-done-check-a-person-answers-holds-the-merge-before-the-ask-does).
  The merge guard holds the merge on each of them by the same section.
