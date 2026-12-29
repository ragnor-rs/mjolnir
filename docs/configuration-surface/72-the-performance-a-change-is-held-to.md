## The performance a change is held to

**A check that answers whether a change works does not answer how well.** A change that makes a
product several times slower passes the gate, the review and the criteria where a project has
nowhere to state the figure. The facet is [`schema.md §
60`](../../plugins/mjolnir/config/schema/67-s60-the-performance-a-project-holds-a-change-to.md#60-the-performance-a-project-holds-a-change-to).

- **The project states the command and the limit**, at
  [`schema.md § 60 → The keys`](../../plugins/mjolnir/config/schema/67-s60-the-performance-a-project-holds-a-change-to.md#the-keys-of-a-target-and-what-is-refused-when-they-are-read).
  A limit the toolkit proposed would be a number about nobody's product, so setup asks for one and
  suggests none.
- **A miss is reported unless the project asks for a hold.** A figure taken on a busy machine moves
  by itself, and a hold on by default would stop changes that made nothing slower. A performance
  budget is commonly given two levels for that reason,
  [a warning and a harmful one](https://developer.mozilla.org/en-US/docs/Web/Performance/Guides/Performance_budgets).
- **The starting commit is measured in the same pass, on the same machine**, at [`schema.md § 60 →
  How a target is
  measured`](../../plugins/mjolnir/config/schema/67-s60-the-performance-a-project-holds-a-change-to.md#how-a-target-is-measured-and-what-each-reading-does-to-the-merge).
  A stored figure from another machine or another day says nothing about the change, which is [the
  practice for a noisy environment](https://bencher.dev/docs/how-to/track-benchmarks/). It is taken
  only on a miss, since a met target needs no second figure.
- **A miss is not measured away.** Running again until the figure passes picks the luckiest run,
  which [a benchmark's statistics warn against](https://pkg.go.dev/golang.org/x/perf/cmd/benchstat).
  A project whose figure is noisy takes its repeats inside its own command, which prints the one
  figure to judge.
- **Moving the limit is the other way to meet a target**, and the configuration is a file the change
  may edit, so the ask names it at
  [`schema.md § 60 → A change that loosens a target`](../../plugins/mjolnir/config/schema/67-s60-the-performance-a-project-holds-a-change-to.md#a-change-that-loosens-a-target-says-so-in-the-merge-ask).
  Such a change is not refused: a limit set too low is corrected in the same way.
- **What the carrier holds** is at [`schema.md § 60 → The performance
  carrier`](../../plugins/mjolnir/config/schema/67-s60-the-performance-a-project-holds-a-change-to.md#the-performance-carrier-and-what-it-holds).
  Its suite works over commands, trees and a host it plants, so its behaviour on a real project's
  targets is not established.
