## The unit tier, and why its rules are on the surface

These rules govern a unit tier, and each is easily left to a single project's instructions file:

- a test is a ceiling rather than a floor, and the list of cases is the intended extent;
- fakes over mocks, with the seam named — mocking the store proves nothing, so that tier runs
  against a real one;
- the violation is written first and the red confirmed;
- assert values and never key sets; a fixture thinner than the production shape tests the fixture.

Each is advice a careful reviewer would give in any project, and written in one project's file it
reaches that project's sessions and no other's. Hence the statement as procedure in
[`schema.md § The loop → What earns a test`](../../plugins/mjolnir/config/schema/03-the-loop.md#what-earns-a-test-and-what-makes-its-red-believable).

A further rule in that subsection is not in the list above: what a test is **derived from** rests on
the published work ([the reading](../test-first-for-a-model-writer.md)). Which tests a change runs is
not in it either, and rests on what a unit test is: a test of one independent piece of code says
nothing about a change that leaves the piece alone. The list is not the subsection's inventory.

**Why the surface, and not either of two other homes.** The discipline is read by two legs — the
implementing one and the reviewing role — and
[`schema.md § The loop`](../../plugins/mjolnir/config/schema/03-the-loop.md#the-loop) already
settles what follows: a rule read by two roles and written in one of their skills is a second
authority for the other. Promoting these rules into the reviewing role's own text makes that second
authority. A per-project pointer — the shape the role-to-person map takes — fails a different test:
a pointer carries values a role reads, and none of this is a value. Copies free to disagree are the
defect the extraction deletes rather than a configuration of it.

**What is not promoted.** A coverage figure is one project's taste, and promoted it would be imposed
on every other. The case-file naming, the package-mirroring layout and the decision *not* to sit
cases beside the code they cover are local in the same way.

A local rule is still named rather than left out, and the reason is a tier-boundary defect rather
than a naming one. A project can carry cases against a dependency it stands up itself, under a
distinct suffix, and state that suffix **nowhere** in its testing conventions, which list the
framework, the mocking policy, the file naming and the layout — all four of them the unit tier's —
and then stop. The tier left unmentioned is the one its build cannot run unaided, and a convention
nobody wrote down is not a convention a migration can carry.
