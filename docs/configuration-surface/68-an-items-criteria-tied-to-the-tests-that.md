## An item's criteria tied to the tests that exercise them

**Coverage judged per change and per file, which is § 15's, ties no scenario to an item's
criterion.** A change touching a judged tree passes it wherever its diff carries a case, a row or an
exemption, whether or not that case exercises what the item asked for. § 48 reads a criterion in the
item's own tree only, so neither ties the stood-up end-to-end tier to a criterion, and a feature
could ship with every unit test green and no scenario exercising it. The rule is [`schema.md §
55`](../../plugins/mjolnir/config/schema/58-s55-an-items-criteria-tied-to-the-tests-that.md#55-an-items-criteria-tied-to-the-tests-that-exercise-them).

- **The ties live beside the ledger, keyed by its criterion ids**, not in the item's body, at
  [`schema.md § 55 → The record`](../../plugins/mjolnir/config/schema/58-s55-an-items-criteria-tied-to-the-tests-that.md#the-record-and-what-the-ties-carrier-holds).
  The ledger is the one statement of an item's criteria (§ 44), so a second list in the body would
  be free to disagree with it. The cost is that an item keeping no ledger ties nothing, and neither
  does a project stating `contract.scope: none`.
- **A named test is held to a suite that can run it**, through a § 31 entry's `named` glob and
  command, rather than to a test list of its own, at
  [`schema.md § 55 → What a suite states`](../../plugins/mjolnir/config/schema/58-s55-an-items-criteria-tied-to-the-tests-that.md#what-a-suite-states-to-run-the-tests-an-item-names). A test is held where a suite would run it, which
  is the claim a tie makes. An end-to-end scenario is also held to a register row, so a tie
  cannot name a scenario the register has stopped describing.
- **The requirement is the register's own rule carried to the criterion**, at
  [`schema.md § 55 → What a criterion names`](../../plugins/mjolnir/config/schema/58-s55-an-items-criteria-tied-to-the-tests-that.md#what-a-criterion-names-and-what-refuses-it):
  on a change § 15 judges, a criterion names a scenario or a written reason. It applies only where a
  suite states `named`, so a project carrying a register and stating nothing more is asked for
  nothing. A criterion naming only unit tests needs the reason too, since a unit test leaves the
  scenario missing.
- **The run belongs to the reviewing leg's launch**, not to a role of its own, and an end-to-end
  test's to the finishing leg, before the change is opened, at
  [`schema.md § 55 → The run`](../../plugins/mjolnir/config/schema/58-s55-an-items-criteria-tied-to-the-tests-that.md#the-run-of-exactly-the-named-tests). Ruling 50
  ([divergences and rulings](../divergences-and-rulings.md)) names each caller of a launch. A command § 19 says spends
  is not run by the carrier, and neither is an opt-in suite, for the reason § 31's preflights are
  not: the spend guard reads the
  harness's calls, and a command a carrier runs is not one of them. So a spending suite reads `not
  run` here, which the evidence section shows. A paid end-to-end suite has a run of its own, on the
  person's go.
- **The person sees the ties in the evidence section, and a broken tie withdraws the ask**, at
  [`schema.md § 55 → What the person is shown`](../../plugins/mjolnir/config/schema/58-s55-an-items-criteria-tied-to-the-tests-that.md#what-the-person-deciding-the-merge-is-shown). A tie to a test not run or failing withdraws
  nothing by that section: the person deciding the merge reads it there. Where the test is one the
  change owes, its result withdraws the ask by [`schema.md § 7`](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened).
- **How the ties behave on a real item is not established.** The carrier's suite holds them in a
  repository and with suites it builds.
