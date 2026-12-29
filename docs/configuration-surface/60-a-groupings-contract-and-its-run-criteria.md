## A grouping's contract and its run: criteria agreed first, items started as a set

A contract is cut per version, milestone or sprint, as a parameter. Two outside sources shape the
rest. Anthropic's *Harness design for long-running apps* agrees what done means before any code
exists, and finds that a planner expanding the request into a full specification prevents
under-scoping. The workflows documentation states that a workflow takes no input once it runs. The
rule is [`schema.md §
51`](../../plugins/mjolnir/config/schema/54-s51-a-groupings-contract-and-the-run-that.md#51-a-groupings-contract-and-the-run-that-takes-its-items-as-a-set).

- **Off by default, at every key**, at [`schema.md § 51 → The
  settings`](../../plugins/mjolnir/config/schema/54-s51-a-groupings-contract-and-the-run-that.md#the-settings-and-a-project-stating-none).
  `contract.scope` and `orchestration.milestone` carry no `# unread` mark in § 46's fence, because
  the roles read them. The width's default of one runs one item at a time, which is what the loop
  does without the key. `contract.scope: item` is read too, rather than left marked for one value: §
  46's mark is per key, and the item's own contract is the ledger § 44 states.
- **The agreement is bound to the criteria as answered**, at
  [`schema.md § 51 → The grouping's contract`](../../plugins/mjolnir/config/schema/54-s51-a-groupings-contract-and-the-run-that.md#the-groupings-contract-agreed-before-its-items-are-filed).
  A contract the person agreed to and the route then reworded would read as agreed while saying
  something else. So the record keeps a digest of the criteria beside the answer, and a rewrite
  drops both the answer and every QA reading. The giver's name is held to `approach.py`'s test for a
  route recording its own answer, which already rules out the same act on § 43's ask.
- **A chain of workflows rather than one**, at
  [`schema.md § 51 → The run`](../../plugins/mjolnir/config/schema/54-s51-a-groupings-contract-and-the-run-that.md#the-run-a-chain-of-workflows-split-at-every-ask).
  A merge ask, a question or a stop cannot be answered inside a workflow, so each link ends where
  every item it carries reaches its first ask, and the session puts the asks before the next link.
  The link's script is item.js's own pipeline function, copied byte for byte, because a workflow
  script imports nothing. `orchestrate.py --self-test` fails where the two copies differ. The width
  is held at more than one point, which § 51 names: many sessions running at once can drain the
  host's hourly request limit, so no single point is the only guard on it. The ordering is read for
  every link rather than once per run, so a link never starts an item an earlier link landed.
- **The grouping's QA is its own record, not a ledger**, at
  [`schema.md § 51 → The grouping's QA`](../../plugins/mjolnir/config/schema/54-s51-a-groupings-contract-and-the-run-that.md#the-groupings-qa).
  A ledger is keyed by an item, and a grouping is not one: a ledger written for a pseudo-item would
  be read by the `Stop` hook's goal arm for no item at all. So the readings are kept in the
  grouping's record, under § 44's binding and § 48's live-environment refusal, and `qa-read`
  reports every criterion. One with neither evidence nor reason is open, never omitted.
- **Deploy, release and acceptance stay the person's**, at
  [`schema.md § 51 → What stays the person's`](../../plugins/mjolnir/config/schema/54-s51-a-groupings-contract-and-the-run-that.md#what-stays-the-persons).
  Each is a role that asks its own go. A run reaching any of them would be a run deciding when a
  release ships. The plan lays them out carried by nobody, and the suite fails on a link script
  naming any of their skills.
- **What the carrier holds**, at
  [`schema.md § 51 → What the milestone carrier holds`](../../plugins/mjolnir/config/schema/54-s51-a-groupings-contract-and-the-run-that.md#what-the-milestone-carrier-holds-and-what-it-never-decides).
  The criteria's wording is the person's and the contract critic's, and an item's done is its own
  pipeline's. So `milestone.py` writes none of either.

### What this does not establish

How a grouping's run behaves against a real tracker, whether the harness starts the workflow
`mjolnir-orchestration:milestone`, and how a contract reads to a person are not established. The
link's script is held under node with a planted agent only.
