## 30. The changes that do not go through the loop

```yaml
loop_exempt:
  classes:                        # [] where every change goes through the loop; required
    - name: "…"                   # what a run report names the class by
      paths: ["docs/*", "*.md"]   # every changed path matches one of these globs
      kinds: [documentation, comment, ignore_file, factual_correction, tooling]
  borderline: ask | session       # default: ask
  destination: "<the branch an exempt change is committed to>"   # null — § 10's integration branch
# procedure: max_lines
# procedure: lines_changed
```

Which changes never enter [§ The loop](03-the-loop.md#the-loop) at all — no work item, no gate, no branch of
their own, no change opened and no review — and which branch the ones that skip it are committed to
instead.

`classes: []` is the absence: a project stating that every change it makes goes through the loop.
⛔ An unstated class is never an exemption a role grants itself: this facet may not become a rail a
session can reason its way past, so the decision below is a lookup against stated classes, not a
judgement with a configured hint.

Two projects were measured and neither stated the fact: a commit with no work item is otherwise
indistinguishable from one that skipped the process by accident, so the gate in each cannot tell a
deliberate bypass from a missed item. The measurement is
[`docs/configuration-surface.md`](../../../../docs/configuration-surface.md#the-changes-that-never-entered-the-loop-and-the-rule-nobody-had-written)'s
— the four-word refusal, the convention a repository's own log already carried, the cost of a
branch for a one-line fix, and the release whose unticketed work was the larger half — by
[§ 6](09-s6-commit-behaviour.md#the-pull-request-title-and-body)'s rule that every measurement on this surface lives there.

### Why the axis is kind and never size

⛔ Size is not a property this facet reads, and no key states one. *Small* is not a measurable
property of a change, both measured projects' own tests are about what a change **is**, and the
measurement records the release where keying on the diff would have exempted the wrong half of it.

⚠️ The two markers above hold two spellings and not the rule. `max_lines` and `lines_changed` are
refused wherever a configuration writes them, and a third spelling would get past them. What holds
the rule is that **nothing on this route is ever handed a count**: the decision takes the changed
paths and a kind, so a change wholly inside a class is exempt at one line and at two hundred files
alike, and a change outside one is not exempt at either size.

### What a class is, and the conjunction that makes it one

A class is a **name** and at least one of two facets. ⛔ The name is required, carries no
surrounding whitespace and is unique across the classes, because a run report identifies the
exemption by it. ⛔ A class stating neither facet is refused — it would exempt every change this
project ever makes.

| facet | what it holds | answered by |
|---|---|---|
| `paths` | the globs the change's files are held to | the changed-path list alone |
| `kinds` | which of the published kinds this class covers | `borderline` below |

⛔ Where a class states both, a change is exempt only where both hold. The two measured projects
divided the same question differently — one by the files a change touches, the other by whether a
user sees the result — so neither division is this surface's ruling, and a project states whichever
it can decide. A project stating both facets on one class has narrowed it, not widened it.

⛔ A change touching an exempt path and a non-exempt one is not exempt, and the paths that fell
outside every class are named. A documentation edit with one line of code in it reads as
documentation to every rule that asks *does this change touch the docs*, and waves the code through
under cover of it. So the test is `every` changed path and never `any`. `every` is over the files,
not the mentions of them — a path named twice is one file, so the decision deduplicates before it
compares.

A `paths`-only class is the project asserting that those paths carry no behavioural change, the
widest thing this facet can be asked to say. Nothing holds a glob to that assertion, because what a
directory contains is the project's own fact. ⚠️ The glob is wider than it reads: it is matched
against the **repository-relative** path with `*` **crossing a directory separator**, so `docs/*`
covers that subtree whole, and `*.md` reaches every such file in the repository including the ones
that *are* its behaviour. A project whose prose is its product states the narrowest globs it can,
or states `kinds` beside them.

⛔ Three glob forms are refused rather than read. A glob of nothing but stars, because `*` already
crosses a separator and a class so written exempts every change. The two-star form, because it is
the habit every other tool teaches and would mean nothing different here, and a glob quietly
matching less than its author meant sends a change through the loop that should not have been in
it. And a blank one, which matches nothing. ⛔ A path handed to the decision is refused on the same
rule: one that is absolute, climbs out of the tree or carries a step the repository's own spelling
does not is a path no class can be asked about, and the answer it would otherwise get is *exempt*.

**The kinds are a closed set, published in the fence above and nowhere else on this surface.**
Unlike [§ 27](30-s27-the-role-to-person-map.md#27-the-role-to-person-map)'s role names they are publishable: what a change *is* was
answered the same way by both projects measured. ⛔ Behavioural change is not among them and no
class may name it: code, configuration defaults, prompts and schema migrations are where the review
pass earns its keep, and the test for a hard case is *could a reviewer disagree about correctness* —
a factual correction has nothing to disagree with. ⛔ A kind handed to the decision is held to the
same set, and a spelling outside it is refused rather than answered *not exempt*, which would drop
the exemption the project configured with nothing said.

### Who decides a case the paths do not settle

`borderline` is the one facet about the decision rather than about the classes, and it carries two
values because the two measured projects would answer it differently.

| `borderline` | a class whose `kinds` the changed paths do not settle |
|---|---|
| `ask` | the question goes to a person, with the class and the kinds it would accept named |
| `session` | the session answers it, and the run report states the kind it read |

⛔ `ask` is the default and silence under it is not a yes —
[§ Nothing is deferred](03-the-loop.md#nothing-is-deferred)'s rule, where the act being licensed is a commit that
skipped every check the loop owns. A class stating `paths` alone reaches neither arm: its question
is answered by the changed-path list, so `borderline` decides nothing for a project whose classes
are all of that shape.

The decision answers one of three things, and the third is why `borderline` exists:

| | |
|---|---|
| **exempt** | one class covers the whole change; the report names which, and the branch it is committed to |
| **through the loop** | no class does, and the report names why — the paths that fell outside every class, the kind no class covers, or that the paths are covered *between* classes and by none of them |
| **unanswered** | a class's `kinds` are not settled by the changed paths and nobody has stated the kind; `borderline` says who answers |

⛔ The third is not folded into either of the others. Read as *through the loop* it drops the
exemption the project configured with nothing said; read as *exempt* it commits a change nobody
classified. So a project carrying a `kinds`-only class is asked about changes a `paths` class would
have settled silently — the cost of an axis no file tree expresses, and the reason
`borderline: session` exists beside `ask`.

⛔ Every answer names the class and why in the run report, which is what makes an exempt commit
auditable: the day log, the session summary and the hours breakdown read commits, and a configured
bypass lets a reader tell it from an ad hoc one.

### Where an exempt change goes, and the one role it runs

`destination` is the branch an exempt change is committed to. Null is an answer and the common one:
the integration branch, derived the way [§ 10](13-s10-branch-model.md#the-claim-on-a-work-item) derives the branch a claim
is cut from — this surface carries no key naming it, so it is read from what the remote advertises
as its default. A project states a value where that is not where its exempt changes go, which is the
second measured case: a release branch carrying a release's tooling work.

⛔ It is a branch and never a working directory. Which working directory an exempt change is
committed in is [§ 10 → Where the work happens](13-s10-branch-model.md#where-the-work-happens)'s.

⛔ One role *acts on* an exempt change:
[§ 23](26-s23-session-bookkeeping--which-thirds-a.md#23-session-bookkeeping--which-thirds-a-project-runs)'s commit third. Nothing is filed, no
gate runs, no claim is taken and no change is opened, and a route that entered any of those roles
would be the loop the change was exempted from. The tracker third is unaffected: it brings current
whatever the tracker already holds, and an exempt change adds nothing to it.

Reading this facet is a different act from acting on the change, and two roles do it. The filing
role asks before an item exists — a unit this facet exempts is a unit it does not file — which is
the one place the question can be asked early enough, since an item filed for an exempt change is
one the loop then runs whole. The commit third asks about a change already in hand. ⛔ No other role
reads it, and a role holding a work item does not read it at all: the change is in the loop by the
item's existence, and the answer would be a branch to divert that work onto.

Nothing here moves the change after the commit. Whether the destination branch is pushed and what
the host does with it are stated in [§ 2](05-s2-code-host.md#how-a-pull-request-lands) for a change that lands as a
pull request and in § 10 for the refs a role may publish.
