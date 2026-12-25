# Implement: the person's go on the plan, design stage step 4

**`approach.py decide` exits 0** ⇒ read what the item already records, against the plan kept now:
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/approach.py" read --item <the item> --root <work-root>`.
An approval of this same plan lets this role write, and nothing is asked again. Otherwise write
the ask in the form `approach.py form` prints — the reading, the condition and the plan, which is
the kept implementation plan whole, line for line and in its order — and hold it to that form
and to the kept plan with
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/approach.py" check --file <the ask> --item <the item> --root <work-root>`.
Put it to the person as one design question, alone and with the header "Design: go?" by
[§ The loop](../../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest),
approve or decline, its decline worded as the option
rejecting the plan and saying that it ends the pass, with no further round and no web search, by
[§ The loop](../../../config/schema/03-the-loop.md#a-design-question-carries-an-option-rejecting-every-proposal-and-a-closed-question-none).
Record their answer as it came back:
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/approach.py" record --item <the item> --answer approved|declined --given "<their words>" --by "<who gave it>" --root <work-root>`.
The record is bound to the plan it answered. Then read it back, and make no edit unless the read
says so:
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/approach.py" read --item <the item> --root <work-root>`.

- ⛔ **Only an exit of 0 from `read` lets this role write.** A decline ends the pass with the claim
  and the tree kept, and the reply says so. No record, an edited record and unread comments are each
  a stop, named as they came back. A plan the person asked to change is changed in the kept
  implementation plan, kept again, and asked again.
- ⛔ **A run that cannot reach a person stops here.** It states the setting as unanswerable and
  never records an answer itself; the carrier refuses a record given by the route.

The reply carries the answer `read` came back with, and who gave it.
