# File a work item: a unit the project exempts

Contents: the exempt-class question asked of the configuration, and its three answers.

**A unit whose change this project exempts from the loop is not an item**
([`§ 30`](../../../config/schema/33-s30-the-changes-that-do-not-go-through-the.md#where-an-exempt-change-goes-and-the-one-role-it-runs)), and that is
asked of the configuration, not judged here — a project stating no class exempts nothing. **It is
asked while the split is still a proposal and before it is put for confirmation**: an item filed
for an exempt change is one the loop then runs whole, which is the cost § 30 measures.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --exempt-for <the paths the unit would touch> \
  [--of-kind <kind>]
```

- **Only where the paths are already known.** A request that does not say which files it touches
  is not run through this and is filed — a guess at the paths would be this role deciding the
  facet's question, and the permissive direction there is work that never gets tracked.
- **`exempt`** ⇒ the unit is dropped from the split, and **the report says which class and why**;
  it belongs to the bookkeeping role's commit third instead. A preference on how things are built
  is written into the project's practices record first, in this pass, with
  `practices.py record --stated`, by
  [`§ 59`](../../../config/schema/65-s59-the-practices-a-projects-software-is.md#a-preference-the-person-states-up-front-and-where-it-goes):
  that role commits what is in the tree and writes no entry.
- **`through_the_loop`** ⇒ the unit stays in the split and is filed, which is every unit's answer
  under a project that states no class.
- **`ask`** ⇒ the question is put first and alone, with the header "Exempt: go?" and the class and
  its kinds named, by [§ The loop](../../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest).
  Answered exempt, the unit leaves the split as under `exempt`; answered through the loop, it
  stays. The split is then put for confirmation in the same pass. Not resolved by filing anyway,
  and not resolved by dropping the unit either — both decide the facet's question on a person's
  behalf, in opposite directions.
