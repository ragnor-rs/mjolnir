## A check that carries the mode is asserted to redden on a violation

`--self-test` plants one violation per check and asserts that check goes red, as the first step of
the workflow — before the tree is held to anything. The discipline is [`schema.md § 38 → Every
check carries a
violation`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#every-check-carries-a-violation-it-reddens-on)'s:
an assertion written before its break tends to match only the break its author imagined, and a
check that cannot fail is not a check.

A script carrying the mode is run through it by its workflow, before the tree — or, for the gate
on the change, the pull request — is held to anything. Not every check here carries it:
`adapter_suites.py` ships none by its own design statement, its job *being* running suites, and
what holds it is what it refuses: a port with no implementation, and an implementation with no test
file. The plant is per *branch that does real work* rather than per check: a plant that reddens a
check by the wrong route proves nothing about the branch it was written for. The counts are not
written down here; the run prints its own.

Where the plants run differs, and only the ordering does. The two document checks and the
reply-register check run every plant as a first phase, before the tree is held to anything; the
port contract, the configuration reader and each implementation's own suite run every plant beside
the assertion it belongs to, because each needs a configuration or a surface of its own synthesised
for it and a first phase would build all of them twice. Either way no check is believed until it
has been shown it can fail. So the step names in `.github/workflows/` fall into two families: a run
with a first phase names it — *Assert each check can fail, then …* — and a run without one says only
what it holds. A step name is not evidence that a suite plants: both families plant, and the run
prints what it planted.

The checks that plant the green side as well as the red are the ones whose scope has a hole in it by
design, each hole an exclusion somebody wrote on purpose; each run prints what it planted. Two are
not derivable from a run. The sweep over landed trees plants both directions of **every** arm it has
rather than of the holes alone — a must-remove beside each must-keep — because a sweep that removes
nothing passes a red-side-only suite whole, and the half that would then be untested is the half
that deletes files. And the restoring role's suite inverts the pair: what it plants is a state a
sweep would have **written** into — a store that is not there, a transcript that is not there, a
working file that is missing — and the assertion is that the tree is unchanged afterwards, so there
the green side is the whole rule and the plant proves the snapshot can see a write at all.

**A green plant naming an exclusion is verified by switching that exclusion off** and watching it
redden, while a plant naming an omission has nothing to switch off, and what it asserts is that a
grammar stayed narrow. A suite keeps the two kinds apart in its own labels, since calling an
omission a verified exclusion claims a step that was never performed.

The reply-register check runs its turn-guard assertions against a state directory of its own, so a
second run of the self-test cannot read the first run's markers and report that a blocking finding
does not block.

**A plant has to reach the branch it was written for, and nothing but the mode reports it when it
stops.** The three plants against the outcome column of the rulings document split the document at
the header the check itself derives the table from: an outcome cell's link shape is an ordinary
citation shape, so a plant substituting into the document as a whole is taken by the first such
citation in prose above the table, every cell stays valid, and the checks stop being exercised.

**A plant may not name the file it plants into.** The sweep takes a file from the strict set and
synthesises one if the set is empty, so moving or renaming a carrier root reddens a check rather
than making `--self-test` — the command the workflow runs — die on a `KeyError`.

When a check goes red, the assertion is as likely to be wrong as the document, by the reading rule
[`schema.md § 38 → What a red
says`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#what-a-red-says-and-what-stays-in-a-projects-own-script)
states. An anchor rule that collapsed runs of whitespace, where the code host replaces each space
individually, reported six sound citations as broken.
