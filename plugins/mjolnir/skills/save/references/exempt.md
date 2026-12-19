# Save: an exempt change, with no work item in hand, step 6

This is the one role that acts on an exempt change
([`§ 30`](../../../config/schema/33-s30-the-changes-that-do-not-go-through-the.md#where-an-exempt-change-goes-and-the-one-role-it-runs)),
and only where step 3 established that there is no work item in hand.

A session holding an item does not ask: that change is in the loop because the item exists, and the
verdict would instead name a branch off the one the claim was taken on. Under a project carrying a
documentation class with a stated destination, two `docs/` paths staged mid-item answered `exempt`
onto that branch. The question for this step is step 3's first row, not the diff.

Where there is no item, once the staged paths are known and before the commit:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --exempt-for <the staged paths> [--of-kind <kind>]
```

- The paths handed over are the staged ones, quoted, repository-relative, and not a count of them:
  § 30's axis is what a change is, and this role reads the verdict.
- **`exempt`** ⇒ the change is committed to the branch the verdict names, and the reply states which
  class and why, which makes the bypass auditable. A null destination is the integration branch,
  not a missing value — § 30 states it is derived, and the derivation is the claim carrier's:
  `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/claim.py" integration-branch --repo-root <code-root>`.
- **`through_the_loop`** ⇒ nothing changes here, and the reason is read from the verdict, which
  names which of § 30's three it is — paths outside every class, a kind no class covers, or paths
  covered between classes and by none of them.
- **`ask`** ⇒ the question is asked, with the class and the kinds it would accept named, and
  `asked_of` says who answers: a person, or this session where the project configured that.
  Silence is not a yes
  ([`§ Nothing is deferred`](../../../config/schema/03-the-loop.md#nothing-is-deferred)).
- A refusal is a stop and never an exemption. A run handed no path, a path that is not
  repository-relative, or a kind the surface does not publish each refuses; none of those reads as
  *not exempt*.
