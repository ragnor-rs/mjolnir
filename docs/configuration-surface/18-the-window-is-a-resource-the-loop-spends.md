## The window is a resource the loop spends

[`schema.md § 11`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#11-session-context) is
the only section of the surface derived from published measurements as well as from this
repository's own.

### What the published measurements establish

- Input length alone degrades performance. Eighteen frontier models, 194,480 calls, task
  complexity held constant and length varied: every model degraded, and not at the window's
  limit — a single irrelevant passage beside the relevant one measurably costs recall, and four
  compound it. Their impact is not uniform, in the source's own word; it does not measure
  similarity, so nothing here reads the cost off how alike the passages look. A coherent haystack
  is worse than a shuffled one, and the source declines to explain it.
  <https://www.trychroma.com/research/context-rot>
- The vendor's own framing is an attention budget — a finite resource every token draws on —
  with three techniques for spending it: summarising a window and restarting from the summary,
  writing notes outside the window, and spending a separate window on a sub-task. The first is
  lossy, which is why § 11 has what crosses a boundary written down rather than summarised.
  <https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents>
- The published practice this loop's shape is closest to keeps a window at 40–60 % of its
  capacity — a figure it says depends on the problem's complexity — separates research from
  planning from implementation into different windows, writes each phase's output to a file that
  is the real handoff, and spends human review on the plan rather than on the diff — *a bad line
  of a plan leads to hundreds of bad lines of code; a bad line of research, thousands*. Its ranking
  of what hurts is why § 11 is about what enters and what crosses a boundary rather than about
  token counts: incorrect beats missing beats noisy.
  <https://github.com/humanlayer/advanced-context-engineering-for-coding-agents>

### What this repository measures about itself

No count of this tree's own files is written here: a number copied out of the tree drifts the
moment the tree changes, silently and green. The gate prints each file's footprint in its own
run's output instead, as of [#91](https://github.com/ragnor-rs/mjolnir/issues/91).

A single role runs to thousands of tokens and carries dozens of ⛔ and ⚠️ markers, and there is
one per leg the loop names ([`schema.md § The loop`](../../plugins/mjolnir/config/schema/03-the-loop.md#the-loop)).
A window largely spent on procedure before a line of anyone's code is read is what § 11 exists to
notice, and the harness vendor's own guidance is that an over-long instructions file is not read
selectively — it is ignored wholesale. <https://code.claude.com/docs/en/best-practices>

A role's body is loaded only when the role runs; only its frontmatter — a name and a description —
is always resident. A role that cites the surface to settle one sentence resolves the whole of it,
which is the argument for a citation naming the narrowest section that states the fact. Since
[#91](https://github.com/ragnor-rs/mjolnir/issues/91), every heading of the surface is held to
being motivated by a document whatever its level, and a citation resolving to a `##` section with
no text of its own is refused by name; the coarser case stays a count rather than a verdict, as
[`single-source-of-truth.md`](../single-source-of-truth/03-what-the-run-reports-rather-than-holds.md#what-the-granularity-check-deliberately-does-not-hold)
records.

A narrow citation is still the whole file to a reader holding nothing that turns a link into the
text under it: a role either opened the surface whole, which no window holds once the surface runs
to hundreds of thousands of tokens, or grepped a heading and read a slice whose length it guessed —
cutting the rule off or running into the next one. Since
[#666](https://github.com/ragnor-rs/mjolnir/issues/666) a citation is followed through the
surface's reader, which
[`schema.md § 11`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-citation-of-this-surface-is-read-through-its-reader)
states. Its index run is where the surface's size is read, rather than a figure written here.

A reader without that reader still opened one file of about 275k tokens for any citation, and so
did a person reading it on the code host. Since
[#677](https://github.com/ragnor-rs/mjolnir/issues/677) the surface is an index, `schema.md`, over
one part file per section under `schema/`, and a citation names the part that holds its heading:
opening a citation's target opens that section rather than the whole. The index lists each part
with its subsections and states no rule, and no size: a size computed from a part moved with every
edit to it, so every change to the surface rewrote the index, which
[§ The loop](../../plugins/mjolnir/config/schema/03-the-loop.md#a-figure-computed-from-the-repositorys-own-files-is-read-when-wanted-never-kept)
now refuses; every script reads the parts back as one
text, which is how the derivations that read the surface came out the same across the split.

### How many calls a request carries

Every request a session makes carries its whole window again, so a reading taken alone costs the
window once more. [`schema.md § 11`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#reads-that-do-not-depend-on-each-other-go-in-one-request)
states which calls go together and which stay apart, and `session_figures.py` reads two figures of
it off a project's transcripts:

- **the share of requests carrying one tool call**, over every request;
- **the share of window tokens spent on lone consecutive reads**: requests holding one read and
  nothing else, straight after another such request. It is an upper bound on what joining saves,
  since some of those reads needed the answer before them.

Before the rule, over sessions begun from 2026-12-19 17:30 UTC to 2026-12-22 14:00 UTC, in this
repository:

| sessions | requests | one call, all requests | one call, median session | lone consecutive reads, of window tokens |
|---|---|---|---|---|
| 63 | 6,055 | 78.4 % | 75.0 % | 8.6 % |

The share depends on the model. A later figure is therefore compared model by model, which
`pooled_percent_by_model` gives.

The rule was then tried against the text before it, in headless sessions on 2026-12-22 with Claude
Code 2.1.355 at medium effort: five sessions in each cell, each in a clone of its own. *Load* asks
for the restoring role, and *question* asks what runs each of seven scripts and what each reports.

| model | prompt | requests, before → after | one call, before → after | window tokens, before → after |
|---|---|---|---|---|
| Opus 5.5 | load | 64 → 51 | 54.7 % → 51.0 % | 4.05 M → 2.83 M |
| Opus 5.5 | question | 18 → 10 | 5.6 % → 0 % | 1.35 M → 1.07 M |
| Opus 5.6 | load | 44 → 48 | 2.3 % → 27.1 % | 3.22 M → 3.36 M |
| Opus 5.6 | question | 25 → 24 | 8.0 % → 4.2 % | 2.00 M → 1.76 M |

- **On Opus 5.5 both prompts took fewer requests and fewer tokens.**
- **On Opus 5.6 the restoring role took slightly more.** That model already read together. Of the
  13 requests with one call after the rule, 9 were the role's closing pair, a file written and then
  the command that records it. Before the rule three sessions issued that pair in one request; the
  rule keeps a write apart from what rests on it. The other 4 read back a result the harness had
  saved to a file.
- **Five sessions a cell is a small sample**, and the copy with the rule also delivers four tables
  the harness had been withholding
  ([`single-source-of-truth.md`](../single-source-of-truth.md)), so the difference is not the rule's
  alone.

### The threshold the window is read against

The test a key must pass is whether there is a run-time reading to enforce it against: a number
nothing could check at the moment it is exceeded is a convention, which this repository calls a
defect. § 11's own in-tree rule passes it on three keys the reader already holds.

The window's threshold failed it until 2026-12-19, on the premise that the harness exposes a
window's utilization at one moment only. Of its hook events, only the one that fires when a session
is resumed or forked is documented to carry a token count — alongside the time since the last
response, whether the prompt cache has likely expired, and the estimated cost of rewriting it — and
the event that fires immediately before a window is summarised carries no count and no threshold.
<https://code.claude.com/docs/en/hooks>

That premise was measured wrong (#788). Every assistant record a session's transcript carries holds
its request's `message.usage`: input, cache read and cache creation sum to the window that request
was sent with, and every hook is handed `transcript_path`. Almost all of a request's input is a
cache read, and a session's window can grow to several hundred thousand tokens with nobody told. So
the window passes the test, and
[`schema § 11 → The window a session spends, read while it fills`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#the-window-a-session-spends-read-while-it-fills)
states `context.window.save_at`: the number in a project's configuration, the hook carrying none
(ruling 90, reversing ruling 79's window half).

A reading of that kind over a project's sessions is taken with
`plugins/mjolnir/scripts/session_figures.py read`, which prints the first request's window, how it
grew, tool-result sizes, the share of steps carrying text, the share of requests making one tool
call, the token share of lone consecutive reads and how often a session opened the toolkit's own
text by hand, each beside its session and request counts. What the sessions' subagents were sent
is printed apart, by the agent's type and the model. `by_skill` gives one row for each shipped
skill: its runs, the tokens sent while it was in force in the session and in the agents it
started, the window it opened at and what it added, and the questions it put.
[`schema § 11 → A token item is held until its after figure is read`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-token-item-is-held-until-its-after-figure-is-read)
states what such a figure is for.

A key nobody is asked for is a reading that runs nowhere (#860). Measured over main sessions of this
repository, from 2026-12-19 17:30 UTC to 2026-12-22, in tokens:

| | this repository |
|---|---|
| average window a request was sent with | 213k |
| share of input tokens in requests over 200k | 74 % |
| share of input tokens in requests over 400k | 9 % |
| `context.window.save_at` | 400000 |

So the absent case is told where it stands. The adoption check alone would not reach it, since
nobody runs that check in a project already adopted; a session's start is the one event every
project passes through. The person's line is a `systemMessage`, and the session's is one sentence
or two of `additionalContext`, against a window of about 200k tokens. Setup asks for the key and
suggests 200000, and this repository's own 400000 was lowered to that figure: about 65 % of its
input tokens fell between the two, where nothing was said.

A threshold at or above the size a session is compacted at is never crossed. The harness documents
that size as about 367k tokens by default for a model with a 1M window, and as the window's own
boundary for one of 200k, so 200000 is not crossed there; a setting moves either.
<https://code.claude.com/docs/en/model-config.md> The last share in the table shows sessions here
passing 400k all the same, so the documented default does not say where a given session compacts.
No hook is handed that size, so the question says this rather than deriving the figure.

Past the threshold the session saves and goes on in the same turn (#903). It was told until
2026-12-23 to have the person run `/compact`, so a session ended its turn with an item half done
and stood idle until the person wrote. The compaction needs no person. Read off this repository's
transcripts, by what the session was doing when the harness compacted it:

| The window was compacted | Times | What followed |
|---|---|---|
| inside a turn, between tool calls (Claude Code 2.1.355, 2026-12-22) | 13 | the turn went on by itself, its next record 2 to 15 seconds later |
| about 55 minutes after a turn had ended, by the harness's idle compaction | 6 | nothing by itself: 5 waited for the person, and 1 for a background agent it had started |

So an idle compaction starts no turn, and one inside a turn ends none. How soon after the save the
window is compacted is each person's own setting, `/autocompact` with a size above `save_at`; left
alone, it is the harness's default above.

The age past which a save artifact no longer covers work no item holds passes the same test, at a
different event (#808). A stop hands every hook its working directory, so the tree's state, the
branch checked out there, the claims the session took and the age of every artifact in the store are
each read at the moment a session would leave work no save covers. So
[`schema § 11 → A stop that leaves work no save covers`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-stop-that-leaves-work-no-save-covers)
states `context.artifacts.max_age_minutes`, again the number in a project's configuration and the
hook carrying none. It blocks, where the window's reading only tells, because the stop is the
moment the work is left: a block holds the session until the save is taken, where a message leaves
taking it to whatever the session does next.

What a stop cannot say is that the session is over: the event runs at the end of every turn, one
that ends to wait for a background agent included. <https://code.claude.com/docs/en/hooks> So an
item in work is asked for nothing (#898). The reading asks after a landing, which the clone shows by
the claim's tree being gone, and over work no item holds, which no landing will ever save.

The money a session spends still fails the test: no event hands over a command's cost or a running
total, so no key states a spend budget. The one price the harness volunteers goes where something
already reads it — the spend guard's own bar at
[`schema § 19 → What an approval is per`](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#what-an-approval-is-per-and-the-one-price-stated-before-a-turn-runs),
which reports a resume priced above it and reports no figure where the harness gave none — and
[`schema § 24 → The window's own reading`](../../plugins/mjolnir/config/schema/27-s24-session-restore--the-readings-a-pass-is.md#the-windows-own-reading)
reads the context half of the same payload on a resume. Both arms are written around that payload
carrying nothing, for [the reason measured there](19-the-window-is-a-resource-the-loop-spends.md#what-a-resumed-session-is-actually-handed).

A budget on the **files** a window is filled from passes the test too: every size is read from the
tree at build time, where nothing is missing. The documents facet holds that budget where a project
states one
([`schema § 38`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#a-documents-size-held-against-a-budget-the-configuration-states)),
with the number in the configuration and the check carrying none. It was measured as needed on
2026-12-15, when the surface was 1,098,017 bytes (about 275k tokens) and seven SKILL.md bodies
were past 500 lines.

A rules file passes it at two moments (#857): its size is read from the checkout when a session
opens and from the base's tip when an item is started, so
[`schema § 38 → A rules file over its ceiling`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#a-rules-file-over-its-ceiling-and-the-split-that-brings-it-back)
states `rules_files.ceiling` and `rules_files.on_demand`. Both are in characters, the unit the
harness states its limit in, and both are defaulted, so a configuration written before them is held.
The harness's limit follows the model's window, and its documentation, read on 2026-12-22, gives
40,000 characters a file on a 200K window and 150,000 on a 1M one.
<https://code.claude.com/docs/en/memory>

The two defaults take different figures because their errors cost differently. A ceiling set too low
stops every start in a project whose harness says nothing, so its default is the higher figure. An
on-demand limit set too high passes a file the harness then cuts, which loses instructions, and one
set too low only asks for two files in place of one, so its default is the lower figure. What that
leaves is a project on the smaller window stating nothing: no payload carries the window, so a
session's start says that the lower limit exists and names the key.

### What a session starts with, and what switches it off

Every connector, other MCP server and plugin enabled for the person is part of the first request,
and every later request carries it again. Measured on fresh sessions of this repository on
2026-12-22, by the window of the first request ([#862](https://github.com/ragnor-rs/mjolnir/issues/862)):

| The session | Tokens |
|---|---|
| As configured | 39.2k |
| Account connectors off | 32.6k |
| Account connectors and one uncalled plugin off | 27.0k |

The two took 12.2k of the 39.2k start, and no stored transcript of this repository showed a
connector called. What switches each off was tried on Claude Code 2.1.355:

| Where | Setting | Worked |
|---|---|---|
| `.claude/settings.local.json` | `disableClaudeAiConnectors: true` | Yes |
| `.claude/settings.local.json` | `deniedMcpServers` with one account connector's display name as `serverName` | Yes: that one was gone from the next session and the others stayed |
| `.claude/settings.local.json` | `enabledPlugins: {"<plugin>@<marketplace>": false}` | Yes |
| A project settings file's `env` | `ENABLE_CLAUDEAI_MCP_SERVERS` | No, though it works through `--settings` |

So
[`schema § What a session starts with`](../../plugins/mjolnir/config/schema/63-what-a-project-is-asked-and-the-one-file.md#what-a-session-starts-with-shown-beside-the-configuration)
has setup and the adoption check name them. Its own command was measured in a disposable clone of
this repository, on the same version: 34,022 tokens in the first request before, 20,798 after it
switched off every account connector and the one uncalled plugin.

- **A print-mode session sends its first request before its servers connect.** Run plainly, its
  first request held 23,619 tokens and listed every server as still connecting. Both figures above
  were taken with a `SessionStart` hook that waits 25 seconds, passed by `--settings` to both runs.
  The transcript names each server still connecting, so the reading lists it with no cost.
- **The cost is a floor.** Text listed for a server and a plugin was estimated at 7.4k tokens where
  the two sessions differ by 13.2k: a transcript holds no tool's schema.
- **The reading takes seconds**: 6.1 s over 1.4 GB of stored transcripts.
- **The harness keeps a count of plugin use of its own, and it is not read.** It is machine-wide,
  so it counts uses no transcript of this repository shows, and no definition of it was found.
- **What a person's organisation forces on or off is not read**, so such a server or plugin can be
  proposed where the setting would not hold. The reading of a later session says so where it does
  not. A hook's record names no plugin, which is why a plugin with hooks is never proposed.

### A computer that sleeps, and a connection that drops, each end a turn

Counted on 2026-12-29 over this repository's interactive sessions (#996): 38 turns ended on a
connection error, 27 of them because the computer slept in the middle of a response, and after those
27 the sessions stood still for about 104 hours in all. The harness retries many failures itself,
and none once part of an answer has arrived. So
[`schema § 11 → A session at work is kept awake`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-session-at-work-is-kept-awake-and-resumed-after-a-lost-connection)
states two settings, each off where it is absent.

What was measured on Claude Code 2.1.355, against a stand-in for the API on the same machine:

| Asked | Read |
|---|---|
| Does an `asyncRewake` hook on `StopFailure` that ends with exit code 2 wake the session? | Yes, in every run. The documentation says that a `StopFailure` hook's exit code is ignored, and does not say that this one is not |
| How many times in a row, with every turn failing? | 16 of 16. An earlier run stopped after 8, so `attempts` is held to 7 and the message that gives the reason is the eighth |
| What does a lost connection look like to the hook? | `error: server_error` and a sentence naming the fault. An error the server answers with carries the same `error`, so the sentence decides |
| Does the person see the message that wakes the session? | No, only *Stop hook feedback*. A `UserPromptSubmit` hook's `systemMessage` is shown, so that hook says why the session went on or stopped |
| Does the woken turn read as typed? | No. Its record's `origin` is `task-notification` |

What the self-test holds, and what it does not, is in
[the checks' own document](../single-source-of-truth/66-a-session-kept-awake-and-resumed.md#a-session-kept-awake-and-resumed-after-a-lost-connection).
