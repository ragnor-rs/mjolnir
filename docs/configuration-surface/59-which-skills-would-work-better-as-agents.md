## Which skills would work better as agents, and why none is moved

Ruling
[100](../divergences-and-rulings/10-4-the-rulings-part-7.md#100-where-each-skill-runs-in-the-session-or-as-an-agent)
keeps every skill where it runs. These are the reasons.

- **A skill is a candidate only where its result can be handed back or read from a record**, it adds
  enough to the window to be worth moving, and it asks at most about one question a run. `start` is
  none, since its result is the session holding the claim. Neither is `finish`, which writes to the
  host, `save`, which writes what only the session knows, or `file-work-item`, which asks the person
  more than that.
- **A skill moves only on a gain in cost or in quality with no loss in the other.** It moves where
  agents cost less over several issues taken together and on two in three of them, with neither the
  defects nor the checks turned red higher. It also moves where one of those two counts is lower,
  the other is no higher, and the cost is no higher.
- **An agent leaves the session a smaller window and is not cheaper by that alone.** `implement` as
  agents costs about what it costs in the session, with no fewer checks turned red. `review` as
  agents costs more. `load` as agents hands back a reply that leaves out more of the facts.

### What this does not establish

- **What a question costs an agent**: returning it, asking it and starting a fresh agent.
- **What moving `implement` and `review` together costs.**
- **What the smaller window is worth to the skill that runs next.**
- **An adopting project, another model or another effort.**
