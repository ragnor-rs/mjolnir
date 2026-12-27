## The documents that describe a product, read against the change that alters it

`plugins/mjolnir/scripts/_product_documents_suite.py --self-test` runs as the `Product documents
carrier` workflow and holds `product_documents.py` to
[schema § 62](../../plugins/mjolnir/config/schema/69-s62-the-documents-that-describe-what-a-project-does.md#62-the-documents-that-describe-what-a-project-does-kept-true-by-the-change-that-alters-them)'s
rule. The setting is held by `_config_suite.py --self-test`, the refusal at the open by
`_open_change_suite.py --self-test`, and the ones at the merge ask, the merge offer and a merge a policy
admits by `_qa_suite.py --self-test`, `_merge_offer_suite.py --self-test` and
`_merge_policy_suite.py --self-test`.

This repository is a subject of the rule. `product_documents.files` in `.claude/mjolnir.yaml` lists
its documents, the list of these parts among them, so an item's change here is read against each of
them before its pull request opens and again in the review, with the parts of a split one that the
change concerns.

### What this check deliberately does not hold

- **Whether a reading was right.** A result naming a document as unaffected is held to have named
  it, not to be correct. The implementing role reads, and the review reads again.
- **That the right parts of a split document were chosen.** Each choice states its reason, and the
  review chooses again. Only a part the branch itself changed is held to be among them.
- **That a search with no list looked everywhere.** The result states where it looked and for what,
  and the review reads that.
- **A change merged on the host, or one carrying no item.** Neither passes these refusals.
