## What a project's sessions spent, read as numbers

`plugins/mjolnir/scripts/session_figures.py --self-test`, mirrored by the `Session figures` run
that [`.claude/mjolnir.yaml`](../../.claude/mjolnir.yaml) states and
[`.github/workflows/session-and-guard-checks.yml`](../../.github/workflows/session-and-guard-checks.yml) defines. The
rule it serves is
[`schema.md § 11 → A token item is held until its after figure is read`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-token-item-is-held-until-its-after-figure-is-read).
The suite plants its own transcripts and holds each figure to a value worked out by hand, a request
written as several records to one count, a transcript that could not be read to its identifier and a
fixed reason, a second run to the same bytes, and every exit to printing nothing a transcript says.
A subagent's transcript is held to its own count, by the type the harness wrote beside it and the
model, and a request a fork copied from its session is counted once.
The rows by skill are held to the request that called a skill counting under the skill before it,
to the questions an answered call put, to what a branched copy adds, and to one row for each skill
the plugin ships, a newly added one included. A subagent's requests are held to the skill it
entered, and before that to the skill in force at the call that started it, an agent started by an
agent included. The rows sum to every request and every token.
It also holds which shell commands count as reading, for the share of lone consecutive reads: a
command is one only where every part of it is in a list of what reads, and a redirection into a file
ends it.
Which role reads a criterion held on sessions is `held.py`'s, in the `Held criteria carrier` run.

### What this check deliberately does not hold

- **Whether an item is a token item.** That is read from its text, by the filing and the finishing
  roles, and an item neither recognises is held by nothing.
- **Whether a before reading was taken, or its range fairly chosen.** The criterion states both, and
  nothing compares them with the command's output.
- **That a held figure is ever read where the tracker keeps a status.** Nothing offers such an item
  again, so the reading waits on a person naming it, which the merge ask says.
- **What moved a figure.** Sessions differ in their work, so a pass says that the figure moved.
- **That a lone read could have been joined.** The figure counts single reads straight after
  another, and a transcript does not say which of them needed the answer before it, so it is an
  upper bound.
- **What was spent where no transcript is.** A session on another machine, or one whose transcript
  the harness has deleted, is in no figure, and neither are its subagents.
- **A question written in a reply.** Only the questions put through the harness's question tool
  are counted, so the questions of a skill are a lower bound.
- **Where a skill's work ended.** A skill is in force until the next one is entered, so the last
  one of a session also collects what was talked about after it. Its row says how much came after
  a later prompt of the person's.
- **What an issue cost.** Subagents are counted by type and model over a range. The issues landed in
  it are counted at the tracker, by whoever divides the one by the other.
