## What a change's tests showed, and the four readers of one answer

`plugins/mjolnir/scripts/proof.py` holds [schema § 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened)'s rule, and its cases are in
`_proof_suite.py`, which `_qa_suite.py --self-test` runs. The opening command, the change's `Evidence`
section, the merge ask and the merge policy each take this one reading. The records it reads are
`local_tests.py`'s, `local_checks.py`'s and `scenarios.py`'s, and the plan is `test_plan.py`'s.
A scenario the person declined for the change's radius is shown as not run and holds nothing back at
the opening. It holds the merge policy back, which `_merge_policy_suite.py --self-test` holds.
A check the change's radius left out has a row of its own, apart from the results, and holds nothing
back. That the opening is refused before any host or tracker call is held by `_open_change_suite.py
--self-test`, over stand-ins that fail the case when they are called. A suite of each reddens
where the refusal is taken out, or where a shown result no longer comes from its record.

The same reading carries the choices a role took without asking, which `choices.py` keeps. The
opening command, the change's second section, the merge ask and the merge policy read them there.
Their cases are in `_choices_suite.py`, which `_research_suite.py --self-test` runs: a body, or the
text of a merge ask, that leaves one out is refused, and so is a merge over one the review has not
read at the head. The landing command reads them too, and the same cases hold that it asks nothing
of the host while one waits for the person's answer, or for the work to be done as they chose. A
merge approved in advance goes on with them listed, and `_merge_ahead_suite.py` holds that one the
review found to be the person's brings the question back.

A criterion's evidence is another record, and
[schema § 44](../../plugins/mjolnir/config/schema/47-s44-the-criteria-ledger-and-the-evidence.md#evidence-held-at-a-later-commit-and-what-its-inputs-are)
lets it hold at a later commit that changed none of its inputs. The unit runs and the scenarios here
are taken again at each commit. A check's result can stand from an earlier one, and its row then
shows that commit. `_evidence_inputs.py` observes the inputs, and its cases are in `_evidence_suite.py`,
which `_ledger_suite.py --self-test` and `_qa_suite.py --self-test` each run a half of.

A dormant finding the QA critic's pass keeps holds the merge ask and the merge policy too, by
[schema § 48](../../plugins/mjolnir/config/schema/51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-qa-critics-pass).
`_qa_dormant.py` reads it, and its cases are in `_qa_dormant_suite.py`, which
`_qa_suite.py --self-test` runs.

### What this check deliberately does not hold

- **That a record is true.** The records are files on this machine, and one edited by hand is read
  as it stands.
- **That a unit suite tests what a planned line says.** The line shows the runs of the suites that
  cover it.
- **That a role recorded each choice it took.** The review reads the diff for one nobody recorded.
- **A change opened outside the session.** The command is what refuses, and a person's own create
  passes through none.
