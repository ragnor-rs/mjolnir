## The filter a workflow states in the inverse, and the sense the key could not carry

A workflow can filter on the paths it *ignores* and on nothing else — run on everything except a
list — where `paths` stated only the including form. Such an entry could not carry its filter, and
every consumer read it as running on every change. The rule is
[`schema.md § 2 → The two senses a path filter states`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#the-two-senses-a-path-filter-states-and-why-they-are-one-key);
what is here is the reason.

The error was in the safe direction. An entry with no filter reads as covering every change, so the
coverage reading never reported a run as covering a change the host skipped — it waited for a run
that would not come. The one reading that lost a verdict is the guard that refuses a local check
the host has already run: it could decline a local run the host skipped, and nothing but the escape
— since restricted to a planted-defect probe — would have let the command run.

The drift check could not see any of it. It compared `paths` in both directions against the
workflow's own `paths:` key; a file stating the inverse key has no `paths:` for either side, so an
entry with no filter and a file with an inverse one agreed — a dimension reported as agreeing where
nothing had been compared, which
[ruling 18](../divergences-and-rulings/04-4-the-rulings.md#4-the-rulings) forbids. The key sat in that check's list of
keys no entry has a form for, the one entry of that list a project could act on: the others name
refs the facet cannot enumerate.

The settled questions — that it is one key and not two, that the host's spellings stay off this
surface, and that the two senses are not mirror images — are argued in that subsection. Two
findings the surface does not carry:

- **No translation at the point the filter is written is possible.** The complement of a glob list
  is not a glob list, so converting the filter where it is stated and keeping one form on the
  surface had nothing to convert it into; the facet carries the sense.
- **The asymmetry was reproduced.** The deciding case is a change touching one excluded path and
  one outside the list: read as the watching sense's mirror image it is *out of scope*, and the
  host runs that workflow.

The reader normalises the sense once, so neither consumer reads the value's shape: a filter arrives
as its sense and its globs, and a walk that dropped the sense would hand both a filter pointing the
other way — which is why the record and not the load is what this project's suites assert. The
coverage reading answers *out of scope* for a change whose every path an excluding filter names.
The drift check compares the sense before the globs, because two filters listing the same globs in
opposite senses agree on every character and cover complementary sets of changes.

Two shapes stay unestablished rather than compared, both on
[`schema.md § 2 → The facet against the host's own definitions`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#the-facet-against-the-hosts-own-definitions)'s
own list of what leaves a dimension unestablished. An event block stating both of the host's path
keys: the host rejects such a file itself, so the entry beside it may correctly state a run that
never starts, which key the project meant is not a comparison's to pick, and reading the half the
facet can spell would report drift on the strength of what was not read. And a path key carrying no
glob: read as a filter naming nothing, it is drift no edit clears, because the entry that would
agree with such a file states an empty list and the reader refuses that at the key in either sense.

No workflow here filters on paths at all, so the sense is exercised by the reader's planted
violations, by the drift check's planted definitions in each direction, and by the example that
illustrates the form, and by no configuration this project runs on.

An entry whose workflow excludes paths and which does not state the filter describes its run as
covering every change, until the project writes the filter into its own configuration.
