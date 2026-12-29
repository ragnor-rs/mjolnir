## The filter a workflow states in the inverse, and the sense the key carries

A workflow can filter on the paths it *ignores* and on nothing else — run on everything except a
list — and a key stating only the including form could not carry that filter: every consumer would
read the entry as running on every change. The rule is
[`schema.md § 2 → The two senses a path filter states`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#the-two-senses-a-path-filter-states-and-why-they-are-one-key);
what is here is the reason.

An entry whose workflow excludes paths and which does not state the filter describes its run as
covering every change, until the project writes the filter into its own configuration. For the
coverage reading that error is in the safe direction: it never reports a run as covering a change
the host skipped, and waits for a run that does not come. The one reading that loses a verdict is
the guard that refuses a local check the host has already run: it can decline a local run the host
skipped, and nothing but the escape, which admits a planted-defect probe alone, would let the
command run.

The drift check has to read the sense as well. Compared in both directions against the workflow's
own `paths:` key alone, a file stating the inverse key has no `paths:` for either side, so an entry
with no filter and a file with an inverse one would agree — a dimension reported as agreeing where
nothing had been compared, which
[ruling 18](../divergences-and-rulings/04-4-the-rulings.md#4-the-rulings) forbids.

That it is one key and not two, that the host's spellings stay off this surface, and that the two
senses are not mirror images are argued in that subsection. Two reasons the surface does not carry:

- **No translation at the point the filter is written is possible.** The complement of a glob list
  is not a glob list, so converting the filter where it is stated and keeping one form on the
  surface has nothing to convert it into; the facet carries the sense.
- **One change shows that the senses are not mirror images.** It is a change touching one excluded
  path and one outside the list: read as the watching sense's mirror image it would be *out of
  scope*, and the host runs that workflow.

The reader normalises the sense once, so neither consumer reads the value's shape: a filter arrives
as its sense and its globs, and a walk dropping the sense would hand both a filter pointing the
other way — which is why the record and not the load is what this project's suites assert. The
coverage reading answers *out of scope* for a change whose every path an excluding filter names. The
drift check compares the sense before the globs, because two filters listing the same globs in
opposite senses agree on every character and cover complementary sets of changes.

Two shapes stay unestablished rather than compared, both on
[`schema.md § 2 → The facet against the host's own definitions`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#the-facet-against-the-hosts-own-definitions)'s
own list of what leaves a dimension unestablished. An event block stating both of the host's path
keys: the host rejects such a file itself, so the entry beside it may correctly state a run that
never starts, which key the project meant is not a comparison's to pick, and reading the half the
facet can spell would report drift on the strength of what was not read. And a path key carrying no
glob: read as a filter naming nothing, it is drift no edit clears, because the entry that would
agree with such a file states an empty list and the reader refuses that at the key in either sense.

The filters here are all in the watching sense, written under `pull_request` from what each check
watches, so the excluding sense is held by the reader's planted violations, by the drift check's
planted definitions in each direction, and by the example that illustrates the form, and by no
configuration this project runs on.

