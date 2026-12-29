## The specification corpus, read at a ref rather than out of the tree

The checks in the parts before this one read the **index** — the files in the tree now. This one
reads a ref: which copy of a project's specification governs an item is the copy on the branch for
*that item's version*, a different set of bytes from the one any index carries
([`schema.md § 39`](../../plugins/mjolnir/config/schema/42-s39-the-specification-corpus-and-which-copy.md#39-the-specification-corpus-and-which-copy-of-it-governs)).
`plugins/mjolnir/scripts/spec_corpus.py` is the one implementation, and the globs, the part read
whole and the grouping the ref is named after are a project's configuration.

One run, not two: this repository's `spec_corpus` names its own configuration surface, and no run on
the host reads it through this carrier. What `Spec corpus` holds is each outcome against
repositories the suite builds — a branch per version, a dirty tree on a third branch, and a
single-branch clone:
| Name | Check | Kind |
|---|---|---|
| the copy read is the version's own | the ref composed from the grouping's prefix, and the text read at it | computed |
| nothing is checked out | the branch, the head, the porcelain status and a corpus file's uncommitted text, digested before and after the read | computed |
| a version with no branch falls back and says so | the integration branch read instead, and the report naming the ref it actually read | computed |
| a ref the remote has and this clone does not is unread | the third outcome, reported as itself rather than as the fallback | computed |
| a keyword is held to a word boundary | the match that reports a hit inside a longer word | computed |
| a project with no corpus has no subject | the absent case, and the report that says so rather than that nothing contradicts | computed |
| a working role the project does not name reads nothing | the *not asked* answer, worded as neither the absent subject nor a verdict | computed |
| a working role's narrowing only narrows | a document matching the narrowing and not the corpus stays unloaded, and the filing role's read is not narrowed | computed |
| a document that is not text is reported, never read or raised on | a blob that does not decode and one carrying a NUL, in each half of the corpus, listed by path with the reason; a `\r\n` document reads as the text-mode read gave it | computed |

Which roles read the corpus and what narrows their read are the project's `while_working` block,
refused at load in every shape that reads as a role or a narrowing while being neither
([`schema.md § 39 → The roles that read it while the work is
done`](../../plugins/mjolnir/config/schema/42-s39-the-specification-corpus-and-which-copy.md#the-roles-that-read-it-while-the-work-is-done-and-what-narrows-their-read)).

*No corpus is configured* is the absence of a subject and *no contradiction was found* is a verdict,
so the suite asserts the first and asserts that the second does not appear
([`schema.md § 39 → the absent
case`](../../plugins/mjolnir/config/schema/42-s39-the-specification-corpus-and-which-copy.md#carrier-none-and-the-two-answers-it-must-not-collapse-into-one)).

### What this check deliberately does not hold

- **Whether the request contradicts the corpus.** That is a reading of prose and the filing role's
  to make. The carrier answers `None` rather than `False` so that a caller rendering it cannot
  print *none found*
  ([`schema.md § 39 → the absent
case`](../../plugins/mjolnir/config/schema/42-s39-the-specification-corpus-and-which-copy.md#carrier-none-and-the-two-answers-it-must-not-collapse-into-one)).
- **Anything about the corpus's content.** Not a section list, not a heading, not a document's
  shape — the first of those is § 38's subject and the rest are nobody's here
  ([`schema.md § 39`](../../plugins/mjolnir/config/schema/42-s39-the-specification-corpus-and-which-copy.md#39-the-specification-corpus-and-which-copy-of-it-governs)).
- **Whether the grouping named is the right one.** `kind` is not read, so a `ref_prefix` on a
  time box gets the corpus read at an iteration's branch and nothing refuses it. What rules that
  out is the project's own statement of which grouping carries the corpus
  ([`schema.md § 39 → The ref is the grouping's`](../../plugins/mjolnir/config/schema/42-s39-the-specification-corpus-and-which-copy.md#the-ref-is-the-groupings-and-this-facet-declares-none)).
- **A version nobody has fetched.** The read opens objects out of the clone, so the third outcome
  is reported with the one command that would fetch it rather than fetched — a fetch being the
  role's call and not the carrier's.
- **Whether this repository's own corpus is read.** The facet here names the configuration surface,
  and every arm above runs against a fixture, so no run on the host reads a real project's
  specification — a gap [the documents pair](53-the-documents-against-the-graph-the.md#the-documents-against-the-graph-the-forbidden-list-and-their-own-blocks) does not have.
