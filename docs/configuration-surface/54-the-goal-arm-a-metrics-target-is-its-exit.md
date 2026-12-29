## The goal arm: a metric's target is its exit status, and every hand-back is a return

The `Stop` hook's goal arm reads `goal.source`, `goal.metric` and `goal.budget`. The rule is
[`schema.md § The
loop`](../../plugins/mjolnir/config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s
third reading that makes a return, with the keys in [`§
46`](../../plugins/mjolnir/config/schema/49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps).

- **A metric is short while its command exits non-zero.** A command printing a figure with no target
  cannot be short of anything. A key for the target would be one more key for setup and every
  example, plus a rule for parsing whatever a command prints. The exit status puts the target in the
  command, the one place that already knows what the figure means. The figure is relayed as printed,
  and a command the shell cannot run (exit 126 or 127) reads as unread rather than short.
- **Every goal-arm hand-back spends one return.** A read-only arm would hand the turn back once a
  turn for as long as a criterion stayed open, and the budget would never stop it. The budget is the
  loop's one bound, so the hook's hand-backs join § The loop's returns in the ledger's count rather
  than a second count of their own.
- **A question for the person is asked through the harness's question tool.** A reply ending on a
  question is handed back and spends a return, so three questions spend a budget of three with no
  failed reading behind them. Exempting a reply that ends in a question mark would let any reply
  slip the goal by ending in one, and handing it back uncounted would go on without the answer. The
  question tool waits for the answer without ending the turn, so it takes no stop at all.

### What this does not establish

The arm's suite holds it over planted ledgers and metrics only, which does not establish how it
behaves in a live session. In a session on an item that keeps no ledger, the arm answers with
nothing under a condition goal, and under a metric goal it reports on every stop on that item's
branch that no ledger keeps the count. The record of what it holds and what it does not is
[`docs/single-source-of-truth.md`](../single-source-of-truth/15-the-reply-defers-nothing-held-in-the.md#the-goal-arm-read-from-the-ledger-never-from-the-reply).
