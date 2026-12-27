## 61. The review of what Mjolnir recorded

```yaml
context:
  review:
    every_days: 7          # default; how many days pass before the next review is due
    every_landings: 10     # default; how many landed changes pass before it is due
    # absent_reason: <why this project runs no review, in place of the two above>
```

Mjolnir records how its work went, and a record nobody reads changes nothing. So the starting role
reads the records of its own project from time to time, unasked, and puts what crossed a limit to
the person: at most three findings, each accepted or declined. The review changes no code, no
setting and no guard. What it leads to goes through the ordinary route of an issue.

### When a review is due, and when it is skipped

One is due once **both** have passed since the last review, or since the log's first record where
there was none: `every_days` days, and `every_landings` landed changes. A landing is read on every
branch a change lands on
([§ 2](05-s2-code-host.md#how-a-pull-request-lands)), in the clone as it stands, so the question
costs no request.

| what is read | what the start does |
|---|---|
| due, and nobody else has it | runs the review before it chooses an item |
| not due, or `absent_reason` stated | goes on, and says nothing of it |
| the session holds an item or has landed one | goes on: a pick would file nothing there ([§ The loop](03-the-loop.md#what-holds-found-work-to-its-item)) |
| nobody typed a prompt in this session | goes on: nobody could answer |
| another session has the review | goes on. One session at a time has it, for an hour, so two that start together do not both ask |
| a record cannot be read | names the record, and goes on. It is never read as nothing wrong |

A review is done once its last finding is answered and each accepted one with a tracker to go to is
filed, or said to be filed nowhere. It is done as well where it found nothing. One cut short stays
due, and so does one over a run log that does not read at all.

**A drafted issue about Mjolnir waits for no review.** In Mjolnir's own repository `decide` lists
each kept draft nobody has filed or declined, with `due: false` where no review is due, and
whatever the interval and `absent_reason` say. The rows on an item held, on a prompt nobody typed
and on another session apply to it as well. One whose fault did not show here is not listed again.

Both numbers are positive whole numbers. `absent_reason` stands in their place, and is refused
beside either and where it is blank. A project that states none of the three has the defaults.

### What becomes a finding

| reading | becomes a finding when |
|---|---|
| a guard's refusals, or one kind of `Stop` hand-back | there are 20 or more, and over half of ten sampled cases were wrong |
| a script's failures | it was called 20 times or more, and at least one call in ten failed |
| how long a script or hook took, tokens, a performance figure, a deploy figure | it is a quarter worse than at the last review. Where calls or sessions are counted, there are 20 or more on both sides |

- ⛔ **A refusal is not a fault.** A guard that refuses often may be doing its job, so only judged
  cases make one a finding.
- ⛔ **Waiting is not slowness.** A wait on the host, on a deploy, on the person or on an agent is
  counted beside the findings and compared with nothing.
- **An exit status that is an answer is no failure.** Only a call that broke is.
- **The first review reports the first two rows only.** It keeps the figures the next one compares
  with.
- Each review reads what was recorded since the last one, a session that was already open then
  included. Calls that name no issue are counted, and a finding says how many they were.
- Tokens are compared only where both periods ran on the same models, before and after a fix too. A
  performance or deploy figure is compared only where its stated bound says which way is worse.
- At most three findings are shown, with the number left over. The next review puts those first.
  Guards come first, then failures, then what got worse, and within each the one that cost most.

### How a sample is drawn and judged

At most three guards are sampled in one review: those whose fix is waiting to be read, then those
not sampled for the longest, then those that refused most. A guard left without a place is named.
The period is closed first, then the cases are
ordered by a hash of the session, the record's number and the period's end, and the first ten are
taken, so nobody picks them. A case whose transcript is gone gives way to the next. A guard with
fewer than ten cases left to read is named unread and is no finding.

The critic judges them, by
[§ 45](48-s45-the-critic-and-the-reader-that-judges.md#a-sample-of-cases-judged-for-the-review). It is
handed each case as a transcript's path and a line, and returns a verdict and a cause for each.
⛔ No log line and no transcript text reaches the session that runs the review.

### What each cause leads to

| the cause | an accepted finding |
|---|---|
| the project | is filed as an issue in that project's tracker, by the filing role |
| its configuration | the same, with the lines of `.claude/mjolnir.yaml` it proposes. Where the records do not say which value is right, the issue shows the setting as it stands |
| Mjolnir | in Mjolnir's own repository, is filed there. In any other project the finding is kept as a lead on this machine, and nothing is filed or sent |

What may leave a project, how a lead is kept and what turns one into an issue are
[§ 14](17-s14-what-a-role-holds-and-what-may-cross-the.md#no-figure-and-no-description-of-another-project-leaves-its-machine)'s.
A kept finding is refused whole where one of its fields is not of the fixed ones. With no checkout
of Mjolnir's on the machine, the answer is the same and no request is made.

**Mjolnir's own review shows the open leads beside its findings**, at most three of both together,
each by name, reason and version. One that was filed or declined is shown again only when a
version it was not answered for met it.

### Whether a fix worked

The review keeps the figure an accepted finding was made on, so its issue closes when it lands and
is not held for an after figure. The next review with 20 or more calls in sessions begun since the
landing states both figures, and says better or worse by a quarter, or unchanged. With fewer it says
there are too few yet. A finding kept for Mjolnir is read over the calls other versions of it made.

A landing is a commit whose message closes the issue, or whose title, or that of a commit squashed
into it, ends on the issue's number. A merge the run log holds for the issue is one too. A commit
that only mentions the issue is none.

A declined finding is not asked again while its figure holds. It returns once the figure is a
quarter worse than the one it was declined at.

### The review's carrier, and what it holds

`plugins/mjolnir/scripts/retro.py` is the one carrier. It reads no tracker and no host. It writes
under `retro` in the clone's record store
([§ 11](14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe)), and the verdict on
a sampled hand-back into the log of `Stop` hand-backs. A lead's file is `leads.py`'s.

| command | what it does |
|---|---|
| `decide` | whether a review is due, and which drafted issues wait. Exit 0 one of the two, and this session has it; 3 nothing to say; 4 a record is unread, and named |
| `collect` | reads the records, reads whether earlier fixes worked, and draws the sample |
| `form` | the brief the critic is handed with the sample |
| `judged` | takes the critic's kept report and prints the findings, with the question for each |
| `answer`, `filed` | keep what the person answered, and the issue it was filed as, or that none was; for a lead too, by its id |
| `findings --mjolnir` | the findings kept for Mjolnir, as one list |

What it does not hold: whether a verdict is right, which is the critic's reading; whether a figure
that got worse did so because of a change; and a call made where the log could not be written.
