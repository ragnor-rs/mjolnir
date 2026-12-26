# Finish: an item routed to the person, steps 3 to 5

`claim.py route --item <the item>` exited 0, so the project gives this item's work to the person,
by hand, or 4, so whether it does went unread. [`§ 7 → An item routed to the person`](../../../config/schema/10-s7-carrier.md#an-item-routed-to-the-person)
states the rule; what is this role's is below.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/claim.py" route --item <the item> --skills-root <skills-root>
```

Exit 0 is the person's route, 3 is not, and 4 is a route that went unread, which is a stop naming
what the command printed: a commit this role makes on the person's work cannot be taken back once
pushed.

- ⛔ **This role writes no commit of its own** on such an item, whatever its staging entry says.
- Read what the tree holds uncommitted:

  ```bash
  git -C <work-root> status --porcelain
  ```

  Anything listed ⇒ name every path in the reply and ask the person, through the harness's
  question tool, to commit them. The answer comes back as a commit in the tree, read again by the
  same command; nothing is pushed until it reads clean. A path the person says to leave out stays
  uncommitted and is named in the reply.
- Nothing listed ⇒ the tests, the checks a push starts and the scenarios run over the person's
  commits as for any item, by [`open-the-change.md`](open-the-change.md). ⛔ A result that fails, or
  one its table sends back to the implementing role, goes to the person as a question naming the
  test and what it printed: this role writes no fix and the implementing role is not entered. Their
  commit is read by the command above, and the results are taken again at it.
- Then step 4's push and step 5's pull request run as for any item, over the person's
  commits. The upstream check of step 4 is unchanged.
- ⛔ The documents that describe the product are read by this role before step 5, since no
  implementing role ran, by
  [`product-documents.md`](../../implement/references/product-documents.md) and
  [`§ 62`](../../../config/schema/69-s62-the-documents-that-describe-what-a-project-does.md#62-the-documents-that-describe-what-a-project-does-kept-true-by-the-change-that-alters-them).
  It corrects none of them: each wrong document is named to the person with what is wrong, through
  the same question, and the result is kept once their commit corrects it. Where a path stays
  uncommitted on their word, it is kept with `--commit <their commit>`.

The reply names the route and says no commit of this role's is in the change.
