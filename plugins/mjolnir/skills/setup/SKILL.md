---
name: setup
description: Writes a project's configuration by proposing it rather than by hand. Use when adopting the toolkit in a project that states no configuration yet, when asked to configure a project, to set up mjolnir here, to write or fix `.claude/mjolnir.yaml`, or to answer a facet a role reported as unavailable.
argument-hint: "[<the skills root to configure, where it is not this directory>]"
---

# Write a project's configuration

One file is what adopting this toolkit costs a project, and this role is how that file gets
written. **What this role is, what it may not do, and every property of asking it is held to are
[`§ What a project is asked`](../../config/schema/63-what-a-project-is-asked-and-the-one-file.md#what-a-project-is-asked-and-the-one-file-the-answers-are-written-into)'s**,
so read that section, then this one. This file adds the order the steps run in, which command
answers each, and what to do with each answer.

The shared opening and reply rules are
[`§ 7`](../../config/schema/10-s7-carrier.md#what-every-role-does-before-it-acts-and-how-it-reports)'s
subsection *What every role does before it acts, and how it reports*.

The question set is not stated here or anywhere else. It is derived from the surface's own key
inventory when the carrier runs: a facet the surface states and no question reaches is a **bug in
the carrier**, reported by its own suite, and never a facet this role asks a person to hand-write.

⛔ **The key count is the carrier's workload and never the person's.** What a person is shown is a
whole proposed configuration, and what they are asked is the handful of decisions it could not
infer — the rule, and what makes a proposed value the person's own decision, are that section's.

This role writes one configuration file, a second only where
[`§ 28`](../../config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold) applies, and
the person's own harness settings only on their yes (step 5). While it
asks, every reading it takes is a read. Once the file is written, it **prepares the project** the
file describes (step 5): adopting a project changes it, and § What a project is asked states what
is changed and on what confirmation.

The artifacts the toolkit generates are a different step, by that section's own split, and this
role waits on none of them.

## 1. Say what state the project is in

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/configure.py" --skills-root <skills-root>
```

The project resolved is named as
[`§ 1`](../../config/schema/04-s1-roots.md#the-skills-root-is-where-the-role-runs) lists. Run from a sibling
project that has a configuration of its own, this role would interrogate that project's host and
write that project's file.

What comes back is the whole state this role acts on: whether a configuration is there at all, what
the interrogation could read, how many questions stand, and what the carrier's own coverage walk
says. Read `coverage` first and stop on anything in it — an entry there is a facet the surface
states and the carrier does not reach, which makes every answer below incomplete.

`questions_standing` there counts keys, and it is the carrier's own inventory: it is not what a
person is asked and is never quoted to them as that. Step 2's `decisions` is.

A project that states no configuration is the ordinary case here and is reported, not refused: it
is what this role is for. A project that already has one is the other ordinary case — the questions
that stand are then the facets it has not addressed, and § What a project is asked's editing rule
keeps the rest of its file untouched.

## 2. The proposal, which is the first thing the person sees

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/configure.py" propose --skills-root <skills-root> \
  [--search-root <where the configured projects beside this one sit>] [--sibling <one of them>] \
  [--answers <the person's answers so far>] [--out <a file outside the tree>]
```

One command reads everything that can be read and builds the whole configuration from it. What
comes back, and what this role does with each part:

| what comes back | what this role does with it |
|---|---|
| `sibling`, `siblings` | say which configured project was read and why it was preferred — its makeup against this tree's, and whether it is on the same host. `--search-root` names another directory to look in, the default being the one this project sits in; `--sibling` names one outright, where the person prefers another |
| `interrogation` | every reading, the unestablished ones included ([`§ 11`](../../config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)); an unestablished reading is never read as the thing it looked for being absent |
| `values` | ⛔ **show the proposal whole, grouped by where each value came from**: `read` from the tree, the host or the tracker, `sibling` naming the project, `default` from the surface, and `answered` or `stated` for what the person or the file already says. A value nobody is shown is a value taken silently |
| `defaults`, `left_unset` | shown **once, as a group**, and never asked one by one: the keys left at the surface's default, and the optional keys nothing states. ⚠️ Say in one line, with that group, that the composing default costs more per run than the session's own setting may: items and specifications are composed at `levels.composing`, in an agent the filing role dispatches at that level wherever the session falls short of it, never by asking the person to switch ([`§ 57`](../../config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#57-the-model-and-the-reasoning-effort-a-role-runs-at)). The same line names each shipped agent's row written into `levels.stated`, a lowering included |
| `refused` | each value the reader refused, with the reader's own reason. It is already out of the proposal and its question is open again |
| `report` | said as it came back |
| `to_ask`, `decisions` | the only things asked — step 3 |
| `plan` | the write's own dry run, taken on every pass: every key still short of a write while a decision stands, and what the write would change once none does — which step 4 performs |

⛔ **Nothing in the proposal is written by this step**, and nothing in it is the person's until they
have seen it. A project with no configured project beside it is proposed the readings and the
defaults, and asked about each block nothing reached — one decision per block, not one per key.

## 3. The decisions, and only those

Each entry of `to_ask` is one decision: the question that opens it, and under `follows` the keys its
answer settles or leads to. ⛔ **`decisions` is the count the person is told**, never the number of
keys behind it.

- **Ask them in a few rounds, most consequential first**, through the harness's question tool, and
  compose neither the set nor the order here.
- **A menu is offered as a menu** and never as a free-text field. It is a closed question, with
  no rejection option and no `Design` header, by
  [§ The loop](../../config/schema/03-the-loop.md#a-design-question-carries-an-option-rejecting-every-proposal-and-a-closed-question-none).
  A question offering values this role composed rather than a key's menu is a design question, and
  its rejection runs
  [§ 47's deeper round](../../config/schema/50-s47-an-items-research-and-the-read-only.md#a-deeper-round-after-every-proposal-is-rejected)
  with the record kept against `--role setup` and the session. An option listed under `dropped`
  is one the reader would refuse given what is already answered: it is not offered, and the reason
  is said where the person asks for it. `then_asks` says which keys an option leads to, so the
  person sees the cost of an option before choosing it.
- **`sibling_states` is an offer and not a default**: the sibling's own value for a key that names
  something outside any repository — a board, a deploy target — or that each project decides for
  itself. Put it with the question; silence leaves the question open.
- **A question carrying `offered` is put with that value as a suggestion**, and it is not a
  default either
  ([`§ 40`](../../config/schema/43-s40-the-record-a-projects-ordering-is-kept.md#a-directory-that-outlives-a-checkout-and-the-two-ways-one-goes-missing)).
- ⛔ **The window threshold is asked although it is optional**, by § What a project is asked's rule
  for a key marked `# suggested`. Put `context.window.save_at` with the value under `offered`, what
  is not read without it, and the question's own warning about a model with a smaller window. A
  person who wants none is asked why, and the reason goes in the answers as
  `context.window.absent_reason`, in place of the key.
- ⛔ **Whether a change's radius moves the levels is asked the same way**, by
  [`§ 57`](../../config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#a-level-follows-what-the-change-can-break).
  Put `levels.radius.mode` with the value under `offered`. On `read`, ask for the `guarded` and the
  `irreversible` globs too, each `[]` where the project has none. A person who wants none answers
  `none`, or gives a reason, which goes in the answers as `levels.radius.absent_reason`.
- **The performance question is under `report`**, with any measuring script this tree already has, by
  [`§ 60`](../../config/schema/67-s60-the-performance-a-project-holds-a-change-to.md#what-setup-and-the-adoption-check-say-about-it).
  Put it once. ⛔ The limit is the person's number, never this role's suggestion. Targets go in the
  answers as `performance.targets`, and a no leaves the proposed `targets: none`.
- **The question on the documents that describe the product is under `report`**, with the README and
  documentation folders this tree has, by
  [`§ 62`](../../config/schema/69-s62-the-documents-that-describe-what-a-project-does.md#what-setup-and-the-adoption-check-say-about-it).
  Put it once, with what was found as a suggestion. ⛔ Only globs the person agreed to go in the
  answers as `product_documents.files`; a no leaves the proposed `files: none`.
- **Whether a change starts only the checks it can break is off by default**, and `report` says what
  the host requires, by
  [`§ 2`](../../config/schema/05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them).
  ⛔ Say its line before the setting is discussed: GitHub leaves a required check pending when a
  filter skips its workflow, which blocks the merge. Propose no filter where a check is required, or
  where that could not be read.
- **The full test suite a release rests on is proposed under `report`**, with every check left out of
  it, by
  [`§ 56`](../../config/schema/59-s56-the-runs-a-release-takes-at-the-head-it.md#what-a-project-states).
  ⛔ Show the person both lists: a suite left out is one no release runs. Where nothing reads as a
  test suite it comes as a decision, answered by `test_tiers.at_release.full_suite` or by
  `test_tiers.at_release.no_tests` with the person's reason. ⛔ Never write that reason for them.
- **`refused_because` and `owed_because` are the reader's own words** for why a question is open —
  an answer it refused, or a key an earlier answer made necessary. Say them with the question.
- **A facet answered as absent is asked for its reason in the same breath**, and for the trigger
  that would revisit it where one exists. The carrier refuses to write an absence without its
  reason.
- **A question about a value a repository may not hold says so when it is put.** The answer is
  routed to § 28's own file, and the person needs to know that before they give it.
- **A correction is an answer.** Where the person changes a proposed value, it goes in the answers
  file beside the decisions, keyed exactly as the configuration is.

Then run step 2 again with the answers. ⛔ **Every answer is held to the reader on that run**, before
any write: one the reader refuses comes back under `refused` with its question open again, and a
key an answer made necessary comes back as a new decision. The pass repeats until `to_ask` is empty,
and it is not finished while a decision it raised is open
([`§ Nothing is deferred`](../../config/schema/03-the-loop.md#nothing-is-deferred)).

The key-by-key readings stay available for a question about one facet:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/configure.py" interrogate --skills-root <skills-root> \
  --answers <the answers so far, where there are any>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/configure.py" questions --skills-root <skills-root> \
  --answers <the answers so far, where there are any>
```

## 4. Write it

Once `to_ask` is empty, run step 2 a last time with `--out`, which writes the whole proposal as an
answers file. ⛔ **That file is what the person confirmed**, so it is handed over as it came back:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/configure.py" write --skills-root <skills-root> \
  --answers <the answers> --dry-run
```

The plan first, then the write. Nothing is written unless every answer holds, and a run with
`--dry-run` reports exactly what the write would do. Drop the flag to perform it.

- **A refusal is a refusal.** The report names every key that is short, all of them at once. Answer
  them and run again; nothing is written in between. A configuration that neither states nor
  declines the window threshold, or the radius mode, is refused here, though every role still reads
  it. So is one that cuts releases and states neither its test suites nor why it has none (§ 56).
- **A key new to a file that already exists is placed inside the block it belongs to**, or at the
  end of the file where its whole block is absent — which is how a question left open on the first
  run is answered on a later one. A key the carrier could not place is named, not appended, and the
  report says which: the shapes are
  [`§ What a project is asked`](../../config/schema/63-what-a-project-is-asked-and-the-one-file.md#what-a-project-is-asked-and-the-one-file-the-answers-are-written-into)'s,
  and that is a key for a person to put in by hand — appending it blind would state it twice, and
  the reader resolves one of the two copies.
- **Read what it says it changed.** A configured project whose answers are already in the file is
  reported as unchanged, with nothing written at all; a file that is not there is rendered whole and
  carries the generation's own marker.
- A second run leaves the tree byte-identical, which the carrier's suite asserts on the bytes, so
  re-running this role is safe.

**Where a marker has to come out** — a plugin being retired, or a file a person is taking over:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/configure.py" unmark --skills-root <skills-root>
```

⛔ **The marker and never the file.** Removing a project's configuration is removing its adoption,
which is a person's act and not this role's.

## 5. Prepare the project the file describes

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/configure.py" prepare --skills-root <skills-root> --dry-run \
  > <a file outside the tree>
```

What the written configuration depends on outside its own file, read off that file:

| what comes back | what this role does with it |
|---|---|
| `changes` | ⛔ **shown once, whole, each change listed**: every label to create on the tracker, with the key that names it, and every entry to add to the code root's ignore file, with the key that says the path stays untracked. Then **one** question through the harness's question tool, apply or not, and never one question per change, alone and with the header "Setup: go?" by [`§ The loop`](../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest) |
| `red` | each facet check that is red on this tree, with its `cause` and its proposed `remedy`. Shown with the plan, and the remedy is proposed and not made: whether the document or its row is wrong is a reading of the document |
| `left` | what this step cannot do itself, each with `because`: a label set that could not be read, a label the tracker holds under another case, a private file already tracked. Said with the reason, never as a list of things the person has to do |
| `report` | said as it came back |

On the person's yes, apply the plan they saw, naming the file the dry run wrote:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/configure.py" prepare --skills-root <skills-root> \
  --plan <that file>
```

Then read what came back. ⛔ **A non-empty `unconfirmed` means the plan moved since it was shown**:
nothing was applied, and the plan is shown again and confirmed again. Otherwise every change in
`outcomes` answers for itself as done, or carries the host's own words for why not; a change that
failed is reported with those words and the rest stand. An empty `changes` is a project already
prepared, and nothing is asked.

Then what the written configuration holds its code to, read script by script —
[`§ 54 → The inventory`](../../config/schema/57-s54-the-static-type-check-the-code-mjolnir.md#the-inventory-of-what-a-project-runs):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/inventory.py" --skills-root <skills-root>
```

The reply carries its `report` lines and every script that does not read `passes`, with its
verdict and the key that named it. ⛔ A failing or uncovered script is reported, never fixed here and
never answered by proposing the opt-out: what the project does about it is the person's decision.

**Where a script fails and the configuration states no baseline**, one is proposed from the
checker's own run —
[`§ 54 → The baseline`](../../config/schema/57-s54-the-static-type-check-the-code-mjolnir.md#the-baseline-and-the-ratchet-that-holds-it):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/type_check.py" seed --skills-root <skills-root> \
  --root <code-root>
```

Exit 0 with a `proposed` list is shown whole and put as one question, write it or not, alone and
with the header "Setup: go?" by
[`§ The loop`](../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest).
On the person's yes it is written as `type_check.baseline` through step 4's write, key by key.
Exit 1 is a reading that could not be taken, and exit 3 a configuration stating no checker. Either
way its `reason` is said and no baseline is proposed.

**The always-loaded ceiling arrives with step 2's proposal**, measured from the tree, since step
4's write refuses a configuration stating none —
[`§ 38 → The rules files every session is handed whole`](../../config/schema/41-s38-the-documents-a-project-holds-to-a.md#the-rules-files-every-session-is-handed-whole).
Where the person asks for it measured again, a rules file having changed since:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/configure.py" measure-always-loaded --skills-root <skills-root>
```

Its `held`, `parts`, each `parents` file reported and not held, and any `above_target` line are
shown with the `proposed` block, put as one question, alone and with the header "Setup: go?" by
[`§ The loop`](../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest),
and written on a yes through step 4's write.

**What a session here starts with and never called** is read once the configuration is written, by
[`§ What a session starts with`](../../config/schema/63-what-a-project-is-asked-and-the-one-file.md#what-a-session-starts-with-shown-beside-the-configuration):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/configure.py" session-start --skills-root <skills-root>
```

Its `said` lines are shown as they came back. With `proposals` empty, nothing is asked. Otherwise
put **one** question that takes several answers, naming the `file` it writes and each proposal's
names, cost and `id`, `connectors` in place of the single connectors it covers unless the person
asks for them one by one. On the yes, pass each accepted id and no other:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/configure.py" session-start --skills-root <skills-root> \
  --switch-off "<an accepted id>" [--switch-off "<another>"]
```

- **A no writes nothing** and is not asked again in the pass.
- **`refused`** is said as it came back: the reading moved, or the file is not one to write. Nothing
  was written.
- **Where the harness refuses the call**, show the `setting` and the `file` for the person to add,
  and never write it by another route.
- Say that a session opened from now on is what shows the effect.

⛔ These names are the person's own: they go in the reply and never on the tracker or the host.

**The preferences the project already has** are asked for once, on the pass that writes the file or
adds `practices.record`, and on no other: one question, which preferences on how things are built
should hold for every item, *none* being an answer —
[`§ 59 → A preference the person states up front`](../../config/schema/65-s59-the-practices-a-projects-software-is.md#a-preference-the-person-states-up-front-and-where-it-goes).
Where the person names some and the project states no `practices.record`, propose
a Markdown file beside the configuration for that key and write it through step 4 on their yes; on a
no, the reply
carries the wording and nothing is written. Then each preference, one call each:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/practices.py" --skills-root <skills-root> record \
  --rule "<the rule, as one sentence>" --applies-to "<its subject, in a few words>" \
  --case "<what it governs and rules out>" --stated <YYYY-MM-DD> --said "<the person's words>" \
  --root <code-root>
```

⛔ This role suggests no preference of its own: the toolkit ships none.

**Where a baseline is stated**, whether written now or already there, the burn-down is offered:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/type_check.py" burn-down --skills-root <skills-root>
```

Its `items` are shown, one per group with its files, and put as one question: file them or not,
alone and with the header "Filing: go?" by
[`§ The loop`](../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest).
⛔
Nothing is filed without the person's yes — and where this session holds an item or has landed one,
without their own request, typed or picked on the port's question, by
[`§ Nothing is deferred`](../../config/schema/03-the-loop.md#what-holds-found-work-to-its-item). On it, each item is filed through the filing role,
[`skills/file-work-item/`](../file-work-item/), with the title and acceptance check `burn-down`
proposed.

## 6. The reply

The reply opens with the position statement, by
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#where-the-item-stands-said-before-anything-else). What this section
lists takes the form and the place
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#what-a-reply-says-below-the-opening-and-where-the-rest-goes) states
for it.
A go this role needs is asked for in the pass and a wait is waited out, by
[`§ The loop`](../../config/schema/03-the-loop.md#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out).

Held to [`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role), with a table where
the content enumerates. Beyond the shared rules, it states:

- what was resolved — the skills root, the configuration path, and whether a file was already there;
- **every reading the interrogation took and what each one answered** — read, stated as none, or
  unestablished — the unestablished ones named rather than omitted, since those are the keys that
  became questions;
- what was written: the file, the keys it changed, and § 28's own file where one was written, with
  the count of values routed there and never the values themselves;
- **which sibling was read and why**, or that none was, and how many values came from each source;
- **which decisions were asked and what each was answered**, with the count the person was told, so
  that a later pass reading this can tell a facet somebody decided from one a sibling or a default
  supplied;
- every value the reader refused on the way, and what replaced it;
- **every facet answered as absent, with its stated reason**, never as a blank;
- anything that could not be established
  ([`§ 11`](../../config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)): a reading that
  failed, a key that could not be placed, a coverage entry;
- **what was prepared**: each label created and each ignore entry added, as `outcomes` reported
  them, every red facet check with its cause and remedy, and everything under `left` with why this
  step could not do it. ⛔ No item in the reply tells the person to do something this step could
  have done;
- **what the inventory read**: its first `report` line, and every script not reading `passes` with
  its verdict and the key that named it;
- **the baseline**: the list `seed` proposed and whether it was written, or why none was proposed,
  and the burn-down items offered and whether the person said to file them;
- **the always-loaded total**: `held`, each parent file reported, the ceiling and target proposed,
  and whether they were written;
- **the preferences recorded**, each with its wording, or that there were none, or that the project
  keeps no record and the wording it would have held;
- **the window threshold**: the number answered, or that it was declined and the reason;
- **the radius mode**: the value answered with its globs, or that it was declined and the reason;
- **what a session starts with**: the `said` lines, which ids the person accepted, and the file
  written, or that nothing was;
- **what the project can now do, and what it still cannot.** A configuration this role wrote is
  one the reader accepts; which roles of the loop it maps is `carriers`' own answer, and a role a
  project did not map is a legitimate configuration, not a partial install
  ([`§ 7`](../../config/schema/10-s7-carrier.md#7-carrier)) — so the reply names the roles that are now addressable
  and says that the rest are unmapped by decision;
- anything that needs the person running this, asked with the options
  ([`§ Nothing is deferred`](../../config/schema/03-the-loop.md#nothing-is-deferred)): a question whose answer
  they alone hold, a key that could not be placed, a facet whose absent case they have to decide.

Where the configuration is now written, say what comes next: the artifacts the toolkit writes into
a repository are a step of their own, invoked by name, and it waits on nothing this role answered.

## What this carrier is

```yaml
# carrier: beside
```

Read from this file and declared nowhere else, by
[`§ Whether a project can adopt`](../../config/schema/64-whether-a-project-can-adopt-this.md#whether-a-project-can-adopt-this-procedure-at-all-and-the-check-that-answers-it).
