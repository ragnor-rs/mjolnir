## The second sweep: naming no other project

The convention in the README — that this repository names no *other* project — and the surface's
own rule that [no value appears under a carrier
root](../../plugins/mjolnir/config/schema/00-the-configuration-surface.md#the-configuration-surface) both say the **search is the
check** rather than a reading of the procedure. `tools/check_no_project_names.py` is that search,
in its own workflow. Most of its checks are of the *forbidding* kind, so the script stands or
falls on whether the thing forbidden has a stable form; the computed ones stop the rest holding
nothing. No count of either group is carried, for the reason given
[above](../single-source-of-truth.md#how-the-single-authority-claim-is-held).

Three scopes. The repository-wide one looks for what identifies
someone else's project; the strict one — the carrier roots, never the whole tree — looks for
anything a role's text may not carry at all, a value and a tracker and a stack among them; and
the third is **every tracked configuration**, this project's own and the examples, which is where
a value of
[§ 28](../../plugins/mjolnir/config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)'s class
would be checked in. A carrier is a skill, a command or a hook (schema § 7), so the
strict set is matched by *shape* — `plugins/*/skills/`, `commands/`, `.claude/hooks/` and so on —
rather than from a hand-kept list of roots.

| # | Check | Scope | Kind |
|---|---|---|---|
| 0 | No repository but this one's is named, as a URL, an install-command argument or a `repo:` value | every tracked text file | forbidding |
| 1 | No path under a home directory | same | forbidding |
| 2 | No address | same | forbidding |
| 3 | No identifier that resolves on a tracker — a Jira key, a Trello id or a prefixed account id **written as a value**, or either service's URL anywhere | same | forbidding |
| 4 | The strict set matched a file at all | the carrier roots | computed |
| 5 | Every file under a plugin is a carrier, a configuration or a manifest — nothing else | `plugins/**` | computed |
| 6 | No tracker is named, in the slug spelling or the prose one | the strict set | forbidding |
| 7 | No package manager, task runner, build tool, checker, manifest or lockfile; no stack's own flag; no interpreter in front of something this repository does not ship; no directory change prefixing a command, no directory flag, no absolute path | the strict set | forbidding |
| 8 | No value any configuration supplies | the strict set | forbidding |
| 9 | No machine named by its address, which is the one identity shape of a *machine* with a form a pattern can hold — a hostname is any word and an alias is any word somebody chose, so those are held by the names living outside every working tree ([schema § 21 → The machines named](../../plugins/mjolnir/config/schema/24-s21-a-command-that-could-open-a-session-on-a.md#the-machines-named-are-the-ones-that-are-not-live)) rather than by this sweep | same | forbidding |
| 10 | No role is resolved by asking who is running — the spellings that resolve the current user and nothing else, each one a form English does not also use ([schema § 27](../../plugins/mjolnir/config/schema/30-s27-the-role-to-person-map.md#27-the-role-to-person-map)) | the strict set | forbidding |
| 11 | No tracked configuration carries a value under a key the surface marks `# private` — a chat thread's name, a calendar's own name, a person, a path on somebody's machine ([schema § 28](../../plugins/mjolnir/config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)) | every tracked configuration | forbidding |
| 12 | No invocation of the host client **for a run** — its own `run` subcommand, a dispatch, a pull request's runs, and the endpoints behind all three, in a command line, in a list of quoted words, or split across a continuation. The client itself stays permitted, being how a pull request is opened, read and merged ([schema § 29](../../plugins/mjolnir/config/schema/32-s29-the-hosts-run-operations.md#29-the-hosts-run-operations)) | the strict set | forbidding |
| 13 | No tracker's own vocabulary for a **dependency** — the field an edge is carried in, the endpoint it is posted to, the sides and the wording of a link call. This is check 6 one level down: a role writing one of these names a tracker's *shape* without naming the tracker, which check 6 passed while it was the same defect. ⚠️ Matched in code regions only, by rule 1 and more load-bearingly than anywhere else here — a link type's wording is also an ordinary English phrase, and a shipped role explains the direction of a dependency in exactly those words ([schema § 3 → An edge is a relation](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#an-edge-is-a-relation-and-a-body-keeps-the-reasoning-about-it)) | the strict set | forbidding |
| 14 | No kind behind **any other port** is named, in either spelling — check 6's rule with the subject read off the `# port:` markers rather than off the tracker block, so a port landing later is swept the moment its kind has a slug for a name. ⛔ **Slug-shaped kinds only, and the bound is the check**: a single-word kind of a port whose word is ordinary English cannot be forbidden in prose about that word, so `file` is held by review and said so in as many words beside the port's own suite runner ([schema § 26](../../plugins/mjolnir/config/schema/29-s26-the-day-logs-destination-port.md#26-the-day-logs-destination-port)) | the strict set | forbidding |

A row takes the next number and never one already in the table: a row is resolved by what it
says, and the number is this table's own ordering, not a position in the script.

Nothing holds this table against the script's own list: the check that compares a table to a list
reads one table, under one header. A row here that has gone stale is a reader's to catch.

Check 5 makes the shape-matched strict set safe: a carrier in a directory the shapes do not reach
— `plugins/other/skils/`, one letter out — would otherwise be swept by nothing *and* reported by
nothing.

Two rules make a forbidding sweep sound:

1. **A stack token counts only as code, never as prose.** In markdown that means inside a code
   span or a fenced block; in a script it means outside the comments. `make`, `go`, `task`,
   `just`, `stack`, `bundle`, `mix` and `pod` are ordinary English words in a sentence and
   unambiguous commands in a code span, and a shebang names an absolute path by construction. A
   sweep of prose for any of them would redden on a reworded sentence, the *quoting* failure.
   Fenced blocks are found by a line toggle rather than a paired regex: one trailing space after a
   fence's language tag makes a paired regex match one block's closer against the next block's
   opener, which hides every command and sweeps the prose between them instead.
2. **A value counts only as a whole code span or a whole quoted string.** A value written as a
   value stands alone in its span, so a sentence that merely contains the word is not one: a
   status vocabulary of `open` and `closed` does not forbid the word "opening", which the day-log
   skill uses freely. The wrap is not part of the value — this repository hard-wraps its prose
   at `language.prose_width` and most forbidden values are multi-word, so newlines are normalised
   away before matching. Matching is **per paragraph**: the single-backtick form is paired, so
   flattening a whole file lets one unbalanced delimiter re-pair every span after it — a stray
   backtick at the top of a shipped carrier stopped most of its regions being read as values while
   the region count barely moved. A paragraph is the widest scope a wrapped span needs, since a
   hard wrap never crosses a blank line, and the narrowest that bounds what one stray delimiter
   costs. A span whose delimiters sit either side of a blank line is not read; markdown does not
   carry one either. A fenced block's own backticks are removed first, for the same reason as
   rule 1: they would shift the pairing of every span after them. A ``…`` span is removed the same
   way — split on, never paired, since a paired form matches one span's closer against the next
   span's opener. What is inside such a span is read as well as collected, because this
   repository's idiom for showing a literal span is a ``…`` around one. Both removals are scoped to
   markdown: in a script the halves of two unrelated `` ``` `` literals pair with each other across
   hundreds of lines, and taking that region out blinded the sweep over 722 lines of one module,
   with a planted tracker key inside it going unreported.

It derives what it can, for the reason
[above](04-the-check-must-not-become-one-more-copy-of.md#the-check-must-not-become-one-more-copy-of-the-principles):

| Derived, at run time | Hardcoded |
|---|---|
| the one permitted slug, from `host.repo` in this project's own configuration | the host-URL, address and tracker-identifier grammars |
| the tracker names, from the `kind` alternatives of the surface's **tracker block** and every configuration's declared kind | the closed list of stack tool names |
| every other port's slug-shaped kinds, from the `# port:` markers' own key paths and the same paths in every configuration | nothing: which ports exist is the markers' answer, and no list of them is kept here |
| the forbidden value set, from **every scalar the configurations state** — this project's own included — minus the vocabulary the surface publishes | nothing: no list of key names is kept here, and none is kept in step |
| the file list, from `git ls-files`; the strict set, from the carrier shapes | a carrier directory's name, and the code-span and quoted-string forms of rules 1 and 2 |
| the file to plant a violation into, from the strict set | the exceptions below |

The tracker names are read from the `tracker:` block specifically: a line-anchored read of every
`kind:` cannot tell `host.kind: github` from `tracker.kind`, and subtracting the host's name
afterwards would be a carve-out of *content* in a script that hardcodes form.

The other ports are read off their markers, which is how a port whose block is nested is reached.
The destination's sits under `day_log:`, where a read anchored at column zero finds nothing;
the marker carries the key's own dotted path, so there is no block to find and no indentation to
parse.

A multi-word kind — the kinds
[schema § 26](../../plugins/mjolnir/config/schema/29-s26-the-day-logs-destination-port.md#26-the-day-logs-destination-port) and
[schema § 3](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#3-tracker-port) state — is matched in every
separator spelling: `googlesheet`, `google sheet`, `google-sheet` and `google_sheet`. A plant
using a single-word kind cannot show the underscore case, where the underscore is a *boundary*
the lookarounds handle rather than a *join* between the name's parts, so there is a plant of each
shape.

Reading the forbidden values out of the configurations makes the acceptance item's pair work in
opposite directions, both measured: **a new example configuration adds to what is forbidden under
a carrier root instead of tripping anything, and a status word added to a skill reddens the
build.**

### The line: a vocabulary the surface publishes, against one a project invents

Every scalar a configuration states is read, whatever key it sits under, and the subtraction is
what the surface **publishes**:

- a closed alternation, `kind: worktree | in_place`, in either shape the surface writes one — as
  the value, or as a comment beside a value;
- a value marked `# default`;
- a closed vocabulary stated as a list, § 9's `streams` being the live instance, where the
  configuration's own list is a **subset** of it.

**Published is narrower than written.** The surface *illustrates* some keys with a concrete
value — `label_prefix: "type:"`, `type_branch_prefix: { bug: bugfix }` — and a project writing the
same string has still invented it, so an illustration subtracts nothing. What tells the two apart
is the marker, per
[schema § The file itself](../../plugins/mjolnir/config/schema/02-the-file-itself.md#the-file-itself): the alternations
and the marked defaults are read through the surface's own reader rather than parsed a second time
here, so a marker's grammar has one implementation and a facet added to the surface changes what
this sweep forbids with no edit to the sweep.

A reading keyed on key names cannot express that line. Against a list of twenty-two singular key
names, planted one at a time into a carrier file as a code span, `closed`, a workflow name and an
artifact directory each reddened, while **a configured branch prefix and a configured label both
passed** — the two the project invented. The prefix sits under
`work_item.type_branch_prefix.<one of the project's own types>`, a key the project itself writes,
and the label sat in a list under a plural key whose singular `label` is a readiness check's
argument. The branch prefix is read by the starting role, whose text is the one place that value
must not appear, since reading it from configuration is what that role is for.

The alternations must stay nameable: § 6's dirty-tree derivation and § 10's routing table are
both stated *by mode*, so a role forbidden from saying `worktree` could not name § 10 at all. Each
of those two subtractions carries a plant in the **green** direction, verified by emptying the
published set and watching both redden.

A published alternation's members are single tokens, that being the reader's own grammar, so a
multi-word value cannot be published and stays forbidden wherever a project configures it.
Measured by planting a facet on the surface in both spellings: the single-token member is
subtracted and the two-word one is not.

A third shape a key-name reading cannot reach is § 2's facet, which
[#47](https://github.com/ragnor-rs/mjolnir/issues/47) turned into assertions. `host.checks` is a
**list of entries**, so a workflow name, a trigger pattern and a path filter each sit under a key
that is a member's and not a path's. Three plants read those three facts out of the configuration
and name each one in a carrier, which makes *no consumer carries a workflow name, a trigger
pattern or a path filter of its own* a property of the search. The third plants the filter into
the configuration as well, because no workflow in this repository filters by path; each half alone
was measured green and the two together red.

A fourth subtraction is every dotted key path the surface declares.
[§ 28](../../plugins/mjolnir/config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)
gives a project a list of the keys it resolves from outside the repository, so those list members
are **key paths**, and read as values they would forbid a role from naming the key it reads — the
day-log role cites `day_log.attribute_to`, which is the key it reads `attribute_to` from, and the
sweep reddened on it against an example's `private.keys`. The surface states those strings, so a
configuration writing one is choosing the surface's word. Its green side is a plant, verified by
dropping the declared paths from the published set and watching the role redden again.

What stops the derived set shrinking to nothing is three reported arms, there being no key list to
go stale: a surface whose published vocabulary cannot be read, a configuration that does not parse,
and a configuration that states no concrete value at all. Each is one of the planted
violations, and the first proves the subtraction is read from the surface rather than copied into
the script.

### The exceptions, encoded rather than assumed

A literal reading of the convention would forbid every one of these, so each is in the script, and
no count of them is given.

- **`config/examples/`** is whole example configurations and is data rather than procedure. It is
  the one place a concrete status word or label prefix is written down — the surface's own
  [boundary](../../plugins/mjolnir/config/schema/00-the-configuration-surface.md#the-configuration-surface) — and it is where the
  sweep reads the forbidden set *from*. The strict set asserts that nothing under a carrier root
  carries a value regardless. This is also the **only** place a bare all-caps value counts as a
  placeholder: `OWNER/REPO` and `KEY` are stand-ins, but in a configuration that is somebody's
  actual facts `TODO` and `IN_PROGRESS` are values. Applied everywhere, the all-caps rule would drop
  the commonest status spellings and every uppercase project key out of the forbidden set.
- **This repository's own slug**, derived rather than listed. Removing `host.repo` from the
  configuration reddens the build rather than quietly permitting every slug, which is one of the
  planted violations.
- **A placeholder under a `# private` key**, for the third scope above. The examples write
  `<the exported archive>` where a project writes an archive, so the exemption is the
  **placeholder's own form** rather than the file it sits in: a concrete chat name, calendar or
  path in an example trips the check exactly as one in this project's own configuration does, and
  both directions are planted. The `config/examples/` entry above is a scope; this is a shape.
- **Every entry under this heading is permanent.** An exemption with no instance is removed rather
  than left empty, because an exemption path with no entry and no plant is a branch nothing
  exercises.
- **The public artifacts cited as evidence.** Each is an artifact rather than a project in
  scope, and each sits in a table in the script with its reason beside it, so **an entry means
  editing that table and saying why** — the published context-engineering practice
  [`§ 11`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#11-session-context)'s measurements are drawn from
  is cited by repository URL, a measurement whose source is not citable not being a measurement.
  Each entry names the roots it is permitted in, because a slug permitted everywhere passes in a
  skill and as a `repo:` value in a configuration. Emptying the table, or moving a citation outside
  the roots its entry names, reddens the build; both directions are measured.

`docs/` is deliberately outside the strict set: it quotes the measurements the surface was derived
from and has to keep naming the build tool that reported a cached pass as work done. A rule that
forbade a tool name in a measurement would forbid the evidence.

**The script exempts itself — that one file, not all of `tools/`.** It necessarily writes down
every token it forbids: its grammars spell out the home-directory prefixes and its planted
violations contain addresses and foreign slugs. Its sibling is swept like any other file, because
`tools/` is where [#15](https://github.com/ragnor-rs/mjolnir/issues/15)'s extracted evidence
script and [#50](https://github.com/ragnor-rs/mjolnir/issues/50)'s linters land, and somebody's
home path hardcoded as a default in one of those is what check 1 exists for.
