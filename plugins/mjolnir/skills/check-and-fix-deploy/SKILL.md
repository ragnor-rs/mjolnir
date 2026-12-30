---
name: check-and-fix-deploy
description: Checks everything a deploy target serves, fixes every defect in one work item, has the target deployed again and repeats until none is left. Started by a person after a deploy, by typing its name; no role or agent enters it.
argument-hint: "[<the target's name>]"
disable-model-invocation: true
---

# Check a deploy, fix what is broken, and check again

The outcome is **a target on which a whole round found no defect**, or a stop that names every
defect left and every fix that is not on the target. No item is accepted by this role: what waits
for the person is listed.

⛔ **The rules are
[`§ 63`](../../config/schema/70-s63-the-check-and-fix-of-a-deploy.md#63-the-check-and-fix-of-a-deploy-repeated-until-no-defect-is-left)'s,
and this file states none of them again.** What decides a step is its carrier's answer, never this
session's own reading: which items are read, what is a defect, how a round ended, whether the
target serves the fix, and how many rounds are left.

⛔ A part only some runs take is in `references/`, named where it applies with its condition, and
read whole before that step goes on wherever it holds: nothing a script prints stands in for it.
It is read unsubstituted: its commands' plugin-root placeholder stands for `${CLAUDE_PLUGIN_ROOT}`.

⛔ Where the window was compacted after this file was loaded, read this file again whole, with each
reference the current step names, before the next step: the harness puts back only its start. Then
`deploy_check.py --root <skills-root> state --run <the run>` says where the run stands.

## 1. Resolve, and open the run

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --facets deploy verify tracker language carriers statuses
```

⛔ In the same request as the reader, a call of its own: `port.py`. Neither is acted on before the
reader's `unavailable` list is read.

The shared opening and reply rules are
[`§ 7`](../../config/schema/10-s7-carrier.md#what-every-role-does-before-it-acts-and-how-it-reports)'s
subsection *What every role does before it acts, and how it reports*.

Then the run is opened on the target the person named, or continued:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_check.py" --root <skills-root> open --target "<the target's name>"
```

`--target` is given once for each target named, and left out where none is: ⛔ this role never
picks one. `--umbrella <the item>` is added where the person names the umbrella item of an earlier
run. Every command below takes `--root <skills-root>` before its name and `--run <the run>` after it.

| exit | what this role does, here and at every command of the carrier |
|---|---|
| 0 | goes on with the step `next` names |
| 1 | reads `because` or `missing`. A missing setting is a stop naming it. Any other refusal names what has to be done first, and that is done, never worked around |
| 2 | stops, naming what could not be read |
| 3 | puts `question` to the person with the question tool, exactly as printed and alone, and acts on the answer |
| 4 | ⛔ reads [`references/stops.md`](references/stops.md) |

⛔ Read [`references/stops.md`](references/stops.md) too when a question goes unanswered, a round
closes as `incomplete` or `environment`, or a role this one enters stops.

## 2. Begin the round

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_check.py" --root <skills-root> items --run <the run>
```

`--choose <name>=<value>` and `--grouping-value <value>` are passed as the deploy was handed them,
where the target declares a choice or names a grouping. The answer lists every item to read, with
why it is in the round, what is served and could not be listed, and under `left_out` what the
target's `excludes` leaves out.

⛔ Read [`references/cause.md`](references/cause.md) when the answer carries `down`, or step 3's
smoke test failed or carries `broke_off`.

## 3. The smoke test

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_check.py" --root <skills-root> smoke --run <the run>
```

Start it in the background: a smoke test may take minutes, and what the person reports meanwhile is
kept. It runs the command the project states for this target and no other. ⛔ `not run` is said
with its reason and never as passed. This is not the smoke set a change runs before it is opened
([`§ 31`](../../config/schema/34-s31-test-tiers--what-each-one-needs-before.md#how-many-scenarios-run-by-how-much-the-change-can-break)),
nor the smoke tier of a release
([`§ 56`](../../config/schema/59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases)).

## 4. Every item, read by the accepting role

For each item of the round, one after another, enter [`skills/accept/`](../accept/) on the item and
this target. It takes the readings as it always does, reads its own reference for a run of this
role, and hands the record over:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_check.py" --root <skills-root> reading --run <the run> \
  --item <the item> --record <the file `verify.py record` printed into>
```

- **An item that states no criteria** ⇒ `--no-criteria` in place of the record.
- **An item that could not be read** ⇒ `--unread "<why>"` in place of the record.
- ⛔ **No fix starts while an item is unread.** A defect met here is recorded, and the round goes on.

A defect nobody's criterion covers, or one the person reports at any point of the run, is recorded
as it is met, `--by person` where it is theirs:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_check.py" --root <skills-root> defect --run <the run> \
  --what "<what failed>" --seen "<where>" [--item <the item> --criterion "<its criterion>"] [--by person]
```

One the person reports before a round or after it closed is recorded the same way, at once: it is
kept and is a defect of the next round. ⛔ It is never held in this window until then.

## 5. Close the round

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_check.py" --root <skills-root> close-round --run <the run>
```

| `result` | what follows |
|---|---|
| `clean` | step 9. Nothing is filed, fixed or deployed |
| `defects` | step 6 |
| `moved` | step 2, for the same round on the commit served now |
| `incomplete`, `environment` | ⛔ [`references/stops.md`](references/stops.md) |

## 6. The one umbrella item

⛔ Read [`references/umbrella.md`](references/umbrella.md) when a round closed as `defects`: the
entries, the one create, a later round's additions, and what is written on each failed item.

## 7. The fix

⛔ **The limit is read before every fix**, with `deploy_check.py limit --run <the run>`. Exit 3 is
its question: the person's number of rounds goes back as `--allow <n>`, and *Stop here* is
`stopped --why "<their answer>"`. No fix starts before one of the two.

Then enter [`skills/start/`](../start/) on the umbrella item. It claims the item and enters the
implementing role, which enters the finishing role, which enters the reviewing role: the same
tests, the same review and the same merge approval as any other change. ⛔ **This role has no other
way to land a fix**: it runs no merge and asks for none itself. One change carries every defect of
the round.

⛔ **The merge does not end the run.** Once the finishing role reports the change landed, this role
goes on in the same pass:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_check.py" --root <skills-root> fix --run <the run> \
  --commit <the commit the merge made> --tried "<what the fix did, in one line>"
```

## 8. The new deploy

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_check.py" --root <skills-root> redeploy --run <the run>
```

Exit 0 ⇒ enter [`skills/deploy/`](../deploy/) on this target. ⛔ **It asks what it asks on any
deploy, and a go given for an earlier round does not cover this one**: this role neither answers for
the person nor says that they already agreed. A go that is refused or unanswered ⇒ nothing is
deployed, and the reply names each fix that is not on the target, by
[`references/stops.md`](references/stops.md).

Then whether the target serves the fix:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_check.py" --root <skills-root> redeployed --run <the run>
```

Exit 0 ⇒ step 2, for the next round: the smoke test and every item again. Exit 1 ⇒ the target still
serves a commit without the fix, or it could not be told: ⛔ nothing is read on it. Find out what
the deploy did, from its own log, and deploy again through the same role.

## 9. The reply

The reply opens with the position statement, by
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#where-the-item-stands-said-before-anything-else).
What this section lists takes the form and the place
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#what-a-reply-says-below-the-opening-and-where-the-rest-goes)
states for it.
A go this role needs is asked for in the pass and a wait is waited out, by
[`§ The loop`](../../config/schema/03-the-loop.md#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out).

- **how the run ended, as the outcome sentence** — no defect found at the commit served, after how
  many rounds · stopped with defects left, and on what. ⛔ Never *accepted*;
- the target by name, whether its entry states it live, and the commit it serves;
- **each round**: its smoke test, how many items were read, how it closed, and each defect with the
  item it belongs to;
- the umbrella item, by identifier and title with its address, or that no defect was found and none
  was filed;
- each fix: the change that landed it, what it tried, and whether it is on the target;
- **what waits for the person** — every item `waits_for_the_person` lists, the umbrella item among
  them, with its readings; and each accepted item that failed in a round, whose acceptance is
  theirs to keep or take back;
- each criterion held for a later target, each item under `left_out`, and each thing that was not
  read, with why;
- a smoke test that did not run, with its reason;
- anything that could not be established, named rather than omitted
  ([`§ 11`](../../config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish));
- anything that needs the person running this, asked with the options
  ([`§ Nothing is deferred`](../../config/schema/03-the-loop.md#nothing-is-deferred)).

## What this carrier is

```yaml
# carrier: check_and_fix
```

Read from this file and declared nowhere else, by
[`§ Whether a project can adopt`](../../config/schema/64-whether-a-project-can-adopt-this.md#whether-a-project-can-adopt-this-procedure-at-all-and-the-check-that-answers-it).
