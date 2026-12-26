## 62. The documents that describe what a project does, kept true by the change that alters them

```yaml
product_documents:              # optional; a project stating none still gets the step
  files: ["README.md", "docs/**/*.md"]   # globs from the code root, or `none`
```

A change that alters what a product does can leave its README or its guides describing how it used
to work. [§ 38](41-s38-the-documents-a-project-holds-to-a.md#38-the-documents-a-project-holds-to-a-checkable-property)
holds a document's form, so a README with working links and wrong instructions passes it. A review
that finds the wrong document finds it after the change is open. So the documents are read against
the change by the leg that makes it, corrected on the same branch, and read again by the review.

This is a facet of its own and no key of `documents`: a project may want its README kept true
without holding its form to anything. What it lists are the documents that say what the product
does now. A record of past decisions, a changelog and a specification corpus
([§ 39](42-s39-the-specification-corpus-and-which-copy.md#39-the-specification-corpus-and-which-copy-of-it-governs))
are not these.

| `files` | what the step reads |
|---|---|
| a list of globs, `*` staying within a directory and `**` crossing them | every file it matches |
| `none`, or no facet | the documents a search of the project finds: its README files and its documentation folders first, then wherever the changed behaviour is named |

⛔ An empty list, a glob that is absolute or leaves the tree, and an entry that is no text are each
refused when the configuration is read.

### A document split into parts

A listed document is an index where a directory of its own name stands beside it, `guide/` beside
`guide.md`, and it links a file in there with its own extension. The files of that extension in the
directory are its parts. An index is read whole, and then each part the change concerns, so a long
document costs a change its list and a few parts and never all of it.

⛔ Which parts those are is an answer and never an assumption: the result and the review each state,
for every index, the parts read and what they were chosen by, and an empty choice says why none is
concerned. A part the branch changes is always one of them. The review chooses again, and a part the
result left out and the change concerns is a finding. A part a pattern lists itself is a listed
document, read whole with the others.

### The step, and what it answers

The implementing role takes it once the work is done and before the hand-over
([§ 47](50-s47-an-items-research-and-the-read-only.md#the-implementing-leg-starts-from-the-documents)). It reads each document whole against the change, an
[index](#a-document-split-into-parts) with the parts the change concerns, corrects on the branch what
the change made wrong or incomplete, keeps the result, and says it in its reply:

| what it found | what the result and the reply state |
|---|---|
| a document describes behaviour that changed | the document, what was wrong in it and what it says now |
| new behaviour that no document describes | the document that now describes it, or why none needs to |
| no document is wrong or incomplete | that none is affected, and which documents were read |
| a listed document that no text can be read from | the document and why. The step goes on, and it is never counted as agreeing. ⛔ One that can be read is never accepted here |
| a pattern that matches no file | the pattern. The step stops until it is corrected |
| no list is stated | that none is stated, and what was searched and for what |
| no list, and the search found no document | that, as an answer of its own: never that none is affected |

⛔ **A missing answer is never read as none affected.** The result states each part, an empty one
included. A change that carries several items keeps one result, and one review of it, for each.

### What the result is bound to

The result is bound to the content of the files the change touches since its base and of the
documents read. Committing that content leaves the result standing. Any later change to it, a fix
made in the review included, puts the result out of date, and the documents are read again.
Taking in a base that touched none of those files does not, and one that touched any of them does. A
document that is a link is bound to the file it leads to as well. The base is part of the binding: a
result read against another base than the change's is no answer.

The tree's files are what is bound, uncommitted ones included. Where a file stays out of the commit
on the person's word, both readings are kept for the commit instead, with `--commit <the commit>`.

### The review reads the documents again

The reviewing role reads the same documents as they stand on the change's own branch, beside the
result, and keeps its own reading on the same binding and on that result: a result kept again is
reviewed again. A document that is still wrong, new behaviour the result leaves out and a result
that is missing are each a finding against the change, fixed on the branch. ⛔ A finding once kept
stays in every later reading: open, fixed with how, or dismissed with why it is none. Where the
project maps no reviewing role, the finishing role takes this reading itself, before it asks for
the merge.

### What is refused while an answer is missing

| the act | refused where |
|---|---|
| opening an item's change ([§ 7](10-s7-carrier.md#a-change-opened-outside-the-finishing-roles-command-held-at-the-call)) | no result is kept, or the one kept does not hold at the pushed commit |
| the merge ask, and the merge offer ([§ 48](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-section-the-changes-body-carries-and-the-merge-ask-it-holds)) | the same at the head, or no review of the documents is kept there, or a finding in it is open |
| a merge the project's policy admits ([§ 49](52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes)) | the same, and the merge is asked for instead |

A change that carries no item keeps neither reading. It is opened with a note saying so, and its
review reads the documents and names what is wrong as any other finding.

### What setup and the adoption check say about it

Setup looks for a README and a documentation folder and shows them as a suggestion. It writes
`files: none` until the person agrees to a list, and never copies one from another project. The
adoption check says how many patterns are stated, or that none is, and holds no adoption on it.

### The carrier, and what it does not hold

`plugins/mjolnir/scripts/product_documents.py` is the one carrier: `decide` prints the documents or
where to search, `form` the fields, `keep` and `review` hold and store the two readings in the
clone's record store ([§ 11](14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe)),
and `read` says whether what is kept still holds.

⛔ **It does not hold whether a reading was right.** It holds that each document was named, that
one said to be read can be and one said to be unread cannot, that one said to be updated was
changed on the branch, that every index has its choice of parts, and that nothing moved since.
Whether a sentence still describes the old behaviour, and whether the right parts were chosen, is
read by the implementing role and then by the review. A person who merges on the host
passes neither refusal.
