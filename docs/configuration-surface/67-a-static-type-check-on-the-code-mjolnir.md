## A static type check on the code mjolnir runs, stated rather than defaulted

**Mjolnir's own scripts were held to a strict typing gate, and the code it runs inside a project was
held to nothing.** A project's check commands, deploy commands, `resource_up` and `resource_stop`,
skills and hooks run inside a role's own leg. A type error in any of them fails there, and the role
reads the failure as the step's answer. On 2026-12-10 the person ruled three things (#589): Python
goes first and the checker is a key per language, the check is on by default and skipping it is a
recorded opt-out, and only the code mjolnir runs is in scope, never the application's. The rule is
[`schema.md § 54`](../../plugins/mjolnir/config/schema/57-s54-the-static-type-check-the-code-mjolnir.md#54-the-static-type-check-the-code-mjolnir-runs-is-held-to).

- **Unwritten is refused wherever the configuration calls Python**, at
  [`schema.md § 54 → The keys`](../../plugins/mjolnir/config/schema/57-s54-the-static-type-check-the-code-mjolnir.md#the-keys-and-when-the-facet-must-be-stated).
  The alternative was a report that let every role keep running. On 2026-12-11 the person chose
  the refusal (#590): a warning beside a running role reads as a configuration that has no check
  to run, which is the silent default the ruling forbids. The cost is that every adopter whose
  configuration calls Python stops until it states the key or the opt-out, one edit that setup
  proposes. The condition reads the configuration's commands rather than one key's value, so it
  stays in prose rather than a `# required_when` marker. Scripts under the plugin root, and the gate
  scripts the installer copies into a project, are the toolkit's own and are held to its own gate,
  so they do not count. The condition also reads the project's own hooks and skills, through the
  same tree reading the inventory below uses (#591). The person ruled on 2026-12-11 that the
  inventory feeds the condition, so a project whose only Python is a hook or a skill script is
  refused the same way. Only a load that reads the tree applies that half, and it reads only the
  committed `.claude/settings.json` and scripts inside the project: one person's
  `settings.local.json` would make the same configuration load for one person and be refused for
  the next.
- **The facet and its `done:` check are refused apart**, at
  [`schema.md § 54 → The done check`](../../plugins/mjolnir/config/schema/57-s54-the-static-type-check-the-code-mjolnir.md#the-done-check-that-reads-it).
  A checker nothing reads would look like a check the project runs, and a check with nothing to
  run would be answered by nothing. A command a host run already mirrors is answered by that run,
  so the local check never repeats a verdict the host already gave.
- **Setup proposes the checker the tree already configures**, at
  [`schema.md § 54 → What setup proposes`](../../plugins/mjolnir/config/schema/57-s54-the-static-type-check-the-code-mjolnir.md#what-setup-proposes).
  It proposes the default, mypy `--strict`, only where the tree configures no checker. A sibling's
  entry is never carried, because its paths are the sibling's. The opt-out is never proposed,
  because it is the person's decision and comes with their reason.
- **The carrier holds the exit and never judges the code**, at
  [`schema.md § 54 → The type-check carrier`](../../plugins/mjolnir/config/schema/57-s54-the-static-type-check-the-code-mjolnir.md#the-type-check-carrier-and-what-it-holds).
  A red checker and a checker that could not start are both unanswered. A checker that is not
  installed must not read as one that found nothing.
- **One reading lists every script mjolnir runs, each with its verdict**, at
  [`schema.md § 54 → The inventory`](../../plugins/mjolnir/config/schema/57-s54-the-static-type-check-the-code-mjolnir.md#the-inventory-of-what-a-project-runs)
  (#591). It covers the configuration's commands, the project's own skill scripts and its harness
  hooks, so the question "how much of this is untyped" has one answer and a migration onto the
  check has a starting set. The verdict is per script, which the `done:` check's one exit per
  entry cannot give, so the listing runs a host-mirrored checker again and attributes its error
  lines to scripts. A red run whose output names no file reads as unattributed: guessing which
  script failed would turn a reading nobody took into a pass.
- **A project with failing scripts turns the check on with a baseline**, at
  [`schema.md § 54 → The baseline`](../../plugins/mjolnir/config/schema/57-s54-the-static-type-check-the-code-mjolnir.md#the-baseline-and-the-ratchet-that-holds-it)
  (#592). Otherwise its only choices were to opt out or to fix everything before the first change.
  This repository moved onto its own gate the same way (#490–#497). The ratchet reads the
  checker's error lines file by file, because the baselined files keep the run red. For the same
  reason a baseline beside a host-mirrored checker is refused: the gate would read that run red on
  every change. It is held against the base's baseline, because "adds an entry" is a comparison
  and the configuration in the tree alone cannot answer it. A change whose base states no baseline
  is the seed, so adopting needs no second mechanism. The seed may name only files the change
  leaves as they were at the base, so a regression cannot be seeded. An empty list is refused
  rather than kept, which makes removing the key the end state.
  The burn-down is grouped by directory rather than by configuration key: a script several keys
  name would otherwise belong to several groups, and a directory is what one person fixes in one
  change.
