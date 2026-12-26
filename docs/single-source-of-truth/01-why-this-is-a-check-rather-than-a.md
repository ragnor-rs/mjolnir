## Why this is a check rather than a convention

The procedure is described in the schema, in the README, in the documents under `docs/`, in each
shipped skill, and in the issue bodies, and only the schema is an authority. A rule restated in a
document, a section nothing motivates, a ruling pointing at a home its outcome has left: each
reads as fine in review, and each is the defect this repository exists to call a defect.

Instances the check exists for:

- `version` was in every configuration and declared nowhere in the schema. Read by nothing, it is
  **retired** at [schema § The file itself](../../plugins/mjolnir/config/schema/02-the-file-itself.md#the-file-itself).
- A ruling's outcome lived in the README, which stated the rule citing no schema section. It is
  [schema § 7 → Invocation](../../plugins/mjolnir/config/schema/10-s7-carrier.md#invocation), which the README
  cites. It is a subsection of the carrier axis rather than a numbered section, because every
  numbered section is a configuration facet opening with a `yaml` block and this is procedure —
  the same placement the authorship rule has under § 6.
- A ruling naming "the filing role's work item" or "the deploy role's work item" with no number
  leaves nothing able to resolve whether the outcome has moved. Numbered (#7, #13), both outcomes
  are now in sections of the surface.
