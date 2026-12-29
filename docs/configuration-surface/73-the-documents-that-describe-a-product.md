## The documents that describe a product, kept true by the change that alters them

**A change that makes a README or a guide wrong is found late where only the review reads for it**,
since the change is open by then, and no other key says which documents to read. The facet is
[`schema.md §
62`](../../plugins/mjolnir/config/schema/69-s62-the-documents-that-describe-what-a-project-does.md#62-the-documents-that-describe-what-a-project-does-kept-true-by-the-change-that-alters-them).

- **It is a facet of its own and no key of `documents`.** That one holds a document's form, and a
  project may want its README kept true without stating a graph for it. The two lists also differ: a
  record of past decisions is held to its form and is not corrected when behaviour changes.
- **A project stating no list still gets the step.** Skipping it there would leave out most
  projects, so the change searches for its documents and says where it looked.
- **The correction is made in the same change**, which is
  [the published practice](https://google.github.io/styleguide/docguide/best_practices.html): a
  document changed later is changed by somebody who no longer has the change in front of them.
- **A split document is read as its list and the parts the change concerns.** Reading a long
  document whole on every change costs more than most changes do, and splitting it saves nothing
  where every part is still read. The choice is the reader's, so it is stated and made twice. No key
  says a document is split: the directory of its name and a link into it are what a reader sees too.
- **The result is bound to content and to no commit.** It is written before the commit exists, and a
  binding to the commit would put it out of date the moment it was committed.
- **Setup proposes `none` and shows what it found.** A README is found by its name, and whether it
  states what the product does now is the person's to say.
- **What the carrier leaves to two readers** is at [`schema.md § 62 → The
  carrier`](../../plugins/mjolnir/config/schema/69-s62-the-documents-that-describe-what-a-project-does.md#the-carrier-and-what-it-does-not-hold).
