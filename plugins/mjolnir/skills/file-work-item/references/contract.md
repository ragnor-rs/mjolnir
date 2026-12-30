# File a work item: a grouping's contract, § 0b

Contents: reading the contract, writing and agreeing the criteria where they stand unagreed, and
what the reply carries.

**Where the project states `contract.scope: grouping` and the grouping § 0 resolved is the one
`contract.grouping` names, that grouping value's own criteria come before any of its items.**
[`§ 51 → The grouping's contract`](../../../config/schema/54-s51-a-groupings-contract-and-the-run-that.md#the-groupings-contract-agreed-before-its-items-are-filed)
states the order and why. This role reads it first:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/milestone.py" contract-read --value <the grouping value> \
  [--grouping <its name>] --root <the code root>
```

- **It exits 0** ⇒ the criteria stand agreed. Every item this request splits into is derived from
  them: its body carries a line `Covers: G1, G3` naming the criteria it is filed to answer, and
  `milestone.py covers --value <the value> --file <the body>` admits the body before § 5 writes it.
  A unit of the request that covers no agreed criterion is not this grouping's work, and is filed
  elsewhere or asked about rather than given a criterion it does not answer.
- **It exits 1** ⇒ the criteria are absent, unagreed, declined or rewritten since the answer, and
  no item is filed into the grouping yet. Write them from what the request asks the grouping to
  deliver, one statement each: `milestone.py contract-write --value <the value> --criterion
  <a statement>`, with `--criterion` given once per statement. Dispatch `mjolnir:critic` in its `contract` use, in the background, handed the
  request and the criteria
  ([§ 45](../../../config/schema/48-s45-the-critic-and-the-reader-that-judges.md#the-four-uses)), with the arguments `levels.py dispatch --agent
  critic --model "<this session's model>"` prints, its exit 5 asked first
  ([§ 57](../../../config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#what-a-role-does-with-its-level)), and run its
  probes as § 45 states; a reproduced
  finding is fixed in the criteria and written again. Then put them to the person as **one question,
  approve or decline**, alone and with the header "Filing: go?" by
  [§ The loop](../../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest),
  and record the answer as it came back: `milestone.py contract-agree --value
  <the value> --answer approved|declined --given "<their words>" --by "<who gave it>"`. ⛔ A run
  that cannot reach a person stops here, and never records an answer for itself.

The reply carries:

- **where the grouping keeps a contract**, whether it stood agreed or was written and put to the
  person by § 0b, the person's answer as it came back, and the criteria each item covers;
