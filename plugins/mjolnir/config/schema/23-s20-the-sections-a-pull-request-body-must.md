## 20. The sections a pull request body must carry

```yaml
body_sections:              # the sections a body states, beyond what § 6 already rules; required
  - heading: "<the heading text, as a body spells it, in the repository's language (§ 8)>"
    read_by: "<what collects this section out of the change>"
    nothing_needed: "<the answer the section carries where the change needs nothing of it>"
    when: before            # where the step falls against the collecting role's own act
    answered_by: human      # whether the collecting role performs the step, or asks for it
```

The vocabulary an entry draws on, stated under the key it belongs to — the device
[§ 32](35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards) and [§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes)
already use, because a member of a list sits at no path a marker can reach:

```yaml
body_sections:
    heading:        "<the heading text, as a body spells it, in the repository's language (§ 8)>"
    read_by:        "<what collects this section out of the change>"
    nothing_needed: "<the answer that closes the section with nothing in it>"
    when:           before | after
    answered_by:    human | procedure
```

**A section belongs here when another role reads it.** [§ 6](09-s6-commit-behaviour.md#the-pull-request-title-and-body)
rules the body a summary and the change's own plan and leaves the closing reference to
[§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does); this facet adds a section one role
**writes** and a second **collects**, out of every change a batch carries, and then acts on. ⛔ That
is the only test for membership: a heading a project merely likes is a convention, and a convention
enforced by a gate is this surface's own defect class arriving as continuous integration. The
measured instance is a deployment's own preparation — what a change needs done to an environment
before it can ship — collected by the role that deploys a batch and performed where `when` puts it;
the section was enforced by a gate and stated on no surface
([the measurement](../../../../docs/configuration-surface.md#a-section-one-role-writes-and-another-runs)).

`[]` is the stated absence and means no section beyond § 6's. A reader reports it as unavailable
and no gate is installed for it — a gate that holds nothing would report green while asserting
nothing.

**The keys.** Every key the fence states is written on every entry, stated in prose rather than by
the `# required` marker, for the reason
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts) gives: a member of a list
sits at no path a marker or a condition can reach. A key this section does not declare is refused
with its own name, by the rule [§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#the-three-shapes-a-target-is-reached-by) states for a
target's entry.

- `heading` is the text and not the level. Which level a body puts a section at, and how it cases
  the words, are formatting, so a body setting them as `h2` or `h4` has stated the section either
  way. It is written in the repository's language and register
  ([§ 8](11-s8-language-register-audience--per-artifact.md#8-language-register-audience--per-artifact-not-per-project)), which may differ from the
  tracker's: the body is the artifact, so the body's language decides, and a heading transliterated
  out of the tracker's matches nothing a body carries. ⛔ Two entries stating one heading are
  refused — the collector reads the section by that text.
- `read_by` is what collects the section, stated, not inferred. It is the membership test above
  written down on the entry: an entry that cannot name what reads it is a convention. It is also
  what a refusal names, so the author knows who was waiting on the missing heading.
- `nothing_needed` is the answer that closes the section with nothing in it, and every entry states
  one. Without it a required section's only passing form is content, and every change needing
  nothing would have to invent some. ⛔ The answer is the whole of the section or it is not the
  answer — a section stating it and then something else has said both.
- `when` is where the step falls against the act the collecting role exists to perform, and
  `answered_by` is whether that role performs the step or asks for it. Both are read by whatever
  `read_by` names, both are required of every entry, and
  [`When a collected step is performed`](#when-a-collected-step-is-performed-and-who-answers-it)
  below states what each value does and what an unanswered step holds.

⛔ The open-items section is not one of these, and it is not stated here.
[§ Nothing is deferred](03-the-loop.md#nothing-is-deferred) requires it of every body and no key turns that off,
while an entry of this facet is one a project may stop stating. Its heading is procedure's and is
held by the gate that reads it. The `Evidence` section is not one of these either. It is rendered
for every change from the records kept on this machine, and the opening command and the merge ask
each compare it with them. All of that is procedure's, stated at
[§ 48 → The section the change's body carries](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-section-the-changes-body-carries-and-the-merge-ask-it-holds).

**What reads this facet.** The verdict is produced by a checker shipped with this surface, run as a
host check like any other ([§ 2](05-s2-code-host.md#2-code-host)) and by the local caller the same entry's `mirrors`
names — one implementation and two callers, so a gate and a local run cannot disagree about a body.
The run is started by the event and not by a push, so a body corrected in place is re-read with no
new commit; that is why the check is a run of its own, not a job inside a suite whose triggers do
not carry the edit event.

### When a collected step is performed, and who answers it

The step is carried by the change and by nothing else. A step a change owes an environment is
discovered while the change is written, and the other places each hold it worse: an item's body is
written before the work and states a prediction, a facet of the item ([§ 4](07-s4-work-item-facets.md#4-work-item-facets)) is
written through `set_field`, which [§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does) reports
unavailable on a measured tracker, and [§ 4.8](07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)'s
grouping is a *set* and cannot say which change owes what
([the measurement](../../../../docs/configuration-surface.md#a-section-one-role-writes-and-another-runs)).

**`when`, and what each value holds.** The act named is the collecting role's own — the one
`read_by` exists to name — so this key is read without this section knowing what that act is:

| `when` | the step is performed | and an unperformed one holds |
|---|---|---|
| `before` | before the act | **the act**, which does not happen |
| `after` | after the act | **whatever rests on the act**, which has already happened |

⛔ Required of every entry, not defaulted — [§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#which-target-and-what-makes-one-live)'s
argument for `not_live`: a step whose timing nobody stated is one the collector performs wherever is
convenient, and the convenient place is after the act. The step this facet was extracted from is a
pair of schema changes that must reach a live database *before* the image carrying the code which
reads them, and the role collecting it ran it after the invocation.

**`answered_by`, and the ask.** `procedure` means the collecting role performs what the section
states; `human` means it does not, and asks. Silence is not a yes
([§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)), so a `human` step nothing
answered is an unperformed step and holds whatever its `when` says it holds.

Required, not derived from `when`. The two measured steps are one `before`/`human` and one
`after`/`procedure` — a correlation across two observations, not one axis collapsing into the other.
The key is load-bearing because of the first: the procedure holds no credential for the database
that step is about, so without it the measured instance is expressible only as a step the collector
would try to run itself.

⛔ An answered step is recorded with the answer, and never inferred from the act having succeeded.
The collecting role reports the step, the change it was collected out of, and the answer as it came
back — and no guard reads that record. A deploy is not an event
[§ 7](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads)'s hooks are addressed by, so this facet installs
nothing that refuses one; by the rule § 7 states about its own merge guard's reach, a mechanism
credited with a guarantee it does not have is one nobody checks.

`body_sections: []` is the whole-project absence and `nothing_needed` is the per-change one, so a
project with no steps writes neither, sees no prompt and pays no round trip. This facet adds no
third way of saying nothing.
