## 13. What counts as done — an ordered check list, and who answers each check

```yaml
done:                                        # required
  - { check: gate_green,         answered_by: procedure, stop: "…" }
  - { check: local,              answered_by: procedure, stop: "…" }
  - { check: type_check,         answered_by: procedure, stop: "…" }
  - { check: performance,        answered_by: procedure, stop: "…" }
  - { check: human_verification, answered_by: human,     stop: "…" }
  - { check: checklist_ticked,   answered_by: human,     stop: "…" }
  - { check: merged,             answered_by: procedure, stop: "…" }
```

```yaml
# retired: done.run
```

**`run` is retired, and a `done:` entry still declaring it is refused with the key named.** A
command written into a check said nothing about what its pass *established*, what defeated a cached
one, what it needed before it could run, or when its verdict was the one to read.
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts) states all five, so a `local`
check reads that facet for its source and this list carries no commands at all.

What **done** means is the project's statement, in § 5's shape at the other end of the item: an
ordered list of named checks drawn from a shared library, each with its own stop message. That gate
asks whether an item may start and is answered off the item and the tracker; this one asks whether
the work is finished and is answered off the change, the host's runs and — the part no other facet
has — **a person**.

**A green gate is not a definition of done**, and projects split that rule differently enough that
one could not be configured as another — hence a list with an answerer per check rather than a flag
([the reasons](../../../../docs/configuration-surface/07-what-is-an-ordered-list-of-named-checks.md#a-green-gate-is-not-a-definition-of-done)). A procedure that demanded a person everywhere would be the check somebody turns
off, the reasoning [§ 19](22-s19-a-command-that-spends-and-the.md#what-an-approval-is-per-and-the-one-price-stated-before-a-turn-runs)'s spend guard rests on.

The two vocabularies an entry draws on, written under the key they belong to rather than bare,
because § 5's `check` is a different library and one name cannot state both:

```yaml
done:
    check:       gate_green | local | type_check | performance | human_verification | checklist_ticked | merged
    answered_by: procedure | human
```

- **The list runs whole**, as § 5's does: every check is asked, every verdict is reported, and a
  change failing two of them hears about both. A check that could not be answered is reported as
  unanswered and never as passed — [§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)'s rule: a
  check nobody could ask reads exactly like a check that passed.
- **The order states what each check blocks: every check after it.** So `merged` is a member of the
  list, not the frame around it — a check written before it is a check the merge waits on, and one
  written after it is answered once the change is in. A project moves the boundary by moving the
  entry, and nothing in the procedure decides it. A list carrying no `merged` entry is read as
  entirely pre-merge, not as a misconfiguration.
- ⛔ **`answered_by` is stated on every check and is never defaulted.** A default would have to be
  `procedure`, and the configuration it silently produces is indistinguishable from success: a check
  only a person can answer, answered by reasoning about it. A check that names its own answerer is
  bound to it, in both directions, since requiring the key to be *stated* does not stop that failure
  being what is stated:

  | the check | answered by | and the other way round |
  |---|---|---|
  | `gate_green`, `merged` | `procedure` | a machine reading handed to a person is the check somebody turns off |
  | `local` | `procedure` | a command is the procedure's to run (§ 17) |
  | `type_check` | `procedure` | a checker's verdict is the procedure's to read ([§ 54](57-s54-the-static-type-check-the-code-mjolnir.md#54-the-static-type-check-the-code-mjolnir-runs-is-held-to)) |
  | `performance` | `procedure` | a measured figure is the procedure's to read against its limit ([§ 60](67-s60-the-performance-a-project-holds-a-change-to.md#60-the-performance-a-project-holds-a-change-to)) |
  | `human_verification` | `human` | a person's verification answered by reasoning about it |
  | `checklist_ticked` | **either**, and the project says which | — |

  `checklist_ticked` is not bound: ticking a checklist is a person's act, but reading *whether* it
  is ticked can be a machine's wherever the host or the tracker reports it — § 3's `checklist_read`
  is that capability — so binding it would refuse one of two correct configurations.
- ⛔ **`answered_by: human` is not satisfiable by the procedure, and no amount of reading the diff
  satisfies it.** The answer is **recorded** where something else can read it and the record says
  **who** answered — by the division [§ The loop](03-the-loop.md#the-loop) states, procedure produces a record and
  enforcement reads it, so the record is written whether or not a hook refuses the merge on it. A
  verdict that exists only in a role's reply is a verdict the next role cannot read, by
  [§ 11](14-s11-session-context.md#a-role-boundary-is-a-window-boundary-and-the-artifact-is-what-crosses-it).
- **What `human_verification` is handed with is
  [§ 53](56-s53-the-running-change-a-persons.md#53-the-running-change-a-persons-verification-is-handed-with)'s**: where the project names
  a target for it, the procedure exercises the running change before the person is asked, and the
  person's test follows the procedure's own.
- **A `local` check is run, not handed over**, and its verdict is reported with the command that
  produced it and the tree that produced it ([§ 10](13-s10-branch-model.md#which-tree-a-verdict-belongs-to)). The command
  and the conditions under which its pass counts are
  [§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s. The finishing role runs
  it, not the reviewing one, whose own local-check rule is about the change's plan rather than this
  list.
- **A check names what it asks about and never its own preconditions.** What a check needs before it
  can run at all — a deployment, a credential, indexed material, money — is
  [§ 31](34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all)'s axis, and what it reports
  when it ran only in part is
  [§ 16](19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)'s. § 31 reads
  whether a check on this list is answered by a person as the second half of its own derivation, and
  declares no answerer key of its own: two facets describing one unrunnable tier in two vocabularies
  must not happen. What a *local* command needs before it can run is stated beside that command, as
  its `requires` ([§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)), not in an
  entry of this list.

**`gate_green` on a project whose host runs nothing reads its source from
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts), never from nothing at all.**
`checks: []` is § 2's one legitimate absence and **means every verdict is local**, so the green this
check asks about is the local verdicts. Where neither facet states anything the check is unanswered
and is reported so: the reader refuses neither pairing, a project without workflows today being a
project that may carry them tomorrow. On such a project `gate_green` and `local` have one source,
and each verdict is reported once with the command that produced it, not twice under two names.

**`done: []` is the stated absence**: completion is the merge and the host's own runs, and no
further check is asked for. The absence is `[]` and not an unset key: without that statement a
decision and an oversight read identically.

**The role that walks this is the finishing one**, at [`skills/finish/`](../../skills/finish/), and it
is that role that **writes** the record a person's answer leaves. The list is not the reviewing
role's to define: that role records the verdicts it produced and the answers it gave about its own
pass — the depth it read at, and what became of the plan — which are not checks on this list, and a
role that decided for itself what any of it added up to would be the gate and the record at once.

How thoroughly the change was read is not a check on this list. The reviewing leg settles that about
itself and records it, by [§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask), so
a project configuring it here could turn a route's own thoroughness down. What belongs here is a
check a machine *cannot* answer about the work itself.

**Nor is the merge ask a check on this list**: an entry here would let a configuration answer the
one question that licenses the irreversible act. What may stand in the ask's place is
[§ The loop's merge setting](03-the-loop.md#the-merge-ask-is-the-default) or
[an approval the person gives in advance](03-the-loop.md#an-approval-the-person-gives-in-advance), each held to
what its subsection states, and never an entry here.

### In progress is not done, and a role that stops mid-list says what is left

The near misses each read as finished to whoever just did it: **fixed locally**, **the suites pass
locally**, **it runs on the local stack**, **it is committed to a branch**. Each is *in progress*.

**A role that cannot walk the list to the end says what is left**, naming the checks rather than
reporting a stop — the shape [§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish) requires of every
report, so that a thing that did not happen is never reported as a thing that did.
