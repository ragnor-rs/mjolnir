## 19. A command that spends, and the supervision it is refused without

```yaml
spend_guard:
  deny:                      # the calls that spend; required
    - command: "<the script or binary whose invocation spends>"
      args_match: "<the pattern the arguments carry, where the command alone does not decide>"
      reason: "<what the call costs, in the project's own terms>"
  approval: per_invocation | denied   # default: per_invocation
  resume_bar_usd: 0.25       # the price a resume is reported above; absent prices none
```

What spends is a project's fact and what refuses it is procedure. ⛔ The denied commands, their
costs and every budget stay in the project; the toolkit carries the command position, the match, the
decision and the report. A spend reached from an ordinary shell command reaches no role, so nothing
a skill states can hold it: this is the rail half of the division
[§ 7](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads) draws between procedure a session can argue its
way around and a guard that denies the call.

`deny: []` is the stated absence and means no command here spends. A reader reports it as
unavailable, and the guard is then installed and silent, as
[§ 7](10-s7-carrier.md#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it) states of a project with
no exclusive resource.

**The keys of an entry.** `command` and `reason` are written on every entry and `args_match` is
legitimately absent — stated in prose rather than by the `# required` marker, for the reason
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts) gives: a member of a list
sits at no path a marker or a condition can reach.

- `command` is what stands in the command position, which the subsection below resolves; it is never
  searched for in the text of the call. It is compared as a path: one command is spelled absolutely,
  relatively and bare, so what matches is equality or a suffix at a path separator in either
  direction. A name that merely ends in the configured one is a different command.
- `args_match` is the pattern the arguments carry. Where one runner runs a project's cheap suites
  and its paid tier alike, the binary decides nothing and the arguments decide everything. It is
  searched against the arguments joined by single spaces — the one shape that can state a flag
  together with its value — and the arguments are the shell's own parse, so a quoted one is matched
  without its quotes. Absent, the command alone decides. ⚠️ The join starts at the first argument,
  so a pattern anchored with `^` matches only the call whose paid argument comes first: a global
  flag written before it moves it off the anchor. ⚠️ A pattern with no word boundary matches across
  the join, one argument's end running into the next one's start — so a narrowing that has to hold
  is written with `\b` or `(^| )`.
- `reason` is what the call costs, in the project's own terms, and it is stated, not derived. It is
  what a refusal names; a refusal that cannot say what the call would have cost leaves whoever meets
  it to guess — the argument [§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)
  makes for `proves`.

⛔ A guard here reads the call and the list the project wrote, and nothing else. That is
[§ 7](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads)'s rule: what a guard may not read is the *work*,
and a command a session is about to run is the act being guarded, not the work.

### The command position, and why the whole call is not one

⛔ A call is split on the shell's own separators, each segment's command position is resolved, and
the match is against that position's token — never against the text of the call. Searching the raw
command refuses a text edit whose prose happens to contain a denied script's path, and a guard that
blocks honest work is a guard somebody turns off.

Leading environment assignments and a wrapper are stripped, and every command position a call has
is matched, not only the outermost one. A wrapper that elevates, times, detaches or sets the
environment leaves the command one token further right, and its own flags leave it further right
— so a flag's own value is never read as the command: dropping every word that opens with a dash and
reading the next one puts a flag's value where the command stands, and the guard then holds nothing.
Matching every position also settles the case where a project's own paid command is spelled like a
wrapper, which a strip-then-match would leave unguardable.

A compound call is refused on the segment that matched, and the refusal names it. The act the
harness offers is the whole call, so naming the segment makes the refusal legible, not narrower:
*this call spends* against four semicolons does not say which was meant.

A substitution's body is a command text of its own, read wherever the shell would expand it and
nowhere else. ⛔ That includes a here-document's body, by its delimiter's rule: under a quoted
delimiter (`'EOF'`, `"EOF"`, `\EOF`) the body is literal and nothing in it is a call, and under an
unquoted one each substitution in it is, with neither quote character quoting anything there. A
body read as text and never as lines of commands is the same either way; what differs is only the
substitutions. Reading a quoted body for them refused a script that quoted a denied command in
Markdown backticks, which the shell never runs.

⚠️ What it does not reach: a paid command invoked through an interpreter stands in no command
position of its own — the interpreter does, and the paid script is its argument — so a project that
invokes one that way lists it as a launcher, by
[the subsection below](#the-launchers-a-project-lists-and-what-each-one-runs), or states that
spelling as an entry of its own. The toolkit names no interpreter, by
[§ What the procedure models](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls).

⛔ A configuration that is there and does not resolve leaves the call held to nothing, and the answer
says so. This is the one case [§ 7](10-s7-carrier.md#which-direction-a-guard-fails-in)'s table does not settle by
itself: a broken configuration cannot say whether this call is a spend at all, and the refusing arm
would refuse *every* call in the project, the edit that repairs the configuration included. A
configuration that is absent is silent instead, by
[§ 7](10-s7-carrier.md#a-hook-in-a-project-that-states-no-configuration).

The answer carries the reader's own stop. The guard has just asked the reader and the reader named
the key; a message saying *could not be read* with that fact discarded is the silence [§ 1](04-s1-roots.md#the-surface-is-resolved-beside-the-configuration)
states. It is the first refusal and not a diagnosis — a configuration with several faults answers
with whichever was reached first — so the answer carries it as the reader's stop and never as *the*
repair. It is cut to a length, because a refusal interpolates the project's own stated value; the
cut takes the explanation, not the key at the head of it. How often that answer is sent is the
subsection below, and it is not *every call*.

### The launchers a project lists, and what each one runs

```yaml
command_position:            # absent, or an empty list, where the project lists no launcher
  launchers:
    - command: "<a command that runs what it is handed as a command>"
      string_flags: ["<a flag of it whose value is a command text>"]
      valued_flags: ["<a flag of it whose value is a separate word and no command>"]
      operands: command | string   # absent where its plain words are neither
```

A listed launcher's command text is read as a call of its own, and every guard that reads a command
position reads it. The separators, wrappers, substitutions and launchers inside it are resolved by
the subsection above, so a refusal names the inner command, and a string that only prints or
searches for a command is still no call of it. A project that lists none is read exactly as the
subsection above states, and the toolkit lists none on anybody's behalf.

- `command` is what stands in the command position, compared as a deny entry's own `command` is. It
  is written on every entry, and so is at least one of `string_flags` and `operands` — an entry
  stating neither launches nothing. One command is listed once.
- `string_flags` names each flag whose value is a command text, as it is written in a call. A
  cluster is a flag of its own: a shell's option joined to its login option is another word, and a
  project that writes both lists both. A flag standing between this one and the text is stepped
  over.
- `valued_flags` names the flags whose value is a separate word, so that value is never read as
  what the launcher runs.
- `operands` states what the plain words are where no string flag is given: `command` where they
  are a command and its arguments — a script file, a command a tool runs — and `string` where they
  are joined by single spaces and read as a command text, which is what an evaluator does.

A launcher inside a launcher is read, to sixteen deep, and nothing below that is. ⚠️ Out of reach: a
text the shell would resolve and this parse cannot — an expansion handed to a launcher — a text
arriving on standard input, and the commands *inside* a script file, whose position is read and
whose body is not. A call whose inner text cannot be parsed is an unparseable call, in the direction
each guard already takes for one.

### How often a configuration that does not resolve is reported

The answer above is sent once for the session, and not again on the next call. The subsection above
and [§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish) require that the answer *says so*; neither
states a cadence. It is the cadence [§ 7](10-s7-carrier.md#a-hook-in-a-project-that-states-no-configuration) gives
the neighbouring state — one message, as the session opens, for a project that states no
configuration — for the same reason: a message on every call is one somebody stops reading.

One answer covers every guard that reads the configuration, and it names that set without listing
it. All of them stop on the same key, so a message each would be near-identical sentences for one
fact. A list of guards written here would be a
list the next guard is missing from, with nothing to report the omission.

What makes it one is a claim on a per-session store, taken by whichever arm speaks: one hook process
runs per call and the guards on one event run concurrently, so none of them can see what the others
answered. A store that cannot be written to is spoken past, not silently obeyed.

A different stop later in the same session is a different fact, and it is sent: a required key
written and the reader then stopping on the *next* one is news, so what is said once is each stop,
not the first stop only.

An event carrying no session is not silenced either, there being nothing to key the claim on; this
is a property of the session, not of the process.

### What an approval is per, and the one price stated before a turn runs

⛔ `per_invocation` puts the call to the person every time, and nothing is remembered between
calls. The legitimate uses of a paid command are frequent — the same command may run, differently
scoped, several times a week — so an approval that outlived its call would be a go for calls nobody
saw. What an unanswered ask becomes is the harness's: a session nobody is watching gets no answer
and the call does not run, which is where *unsupervised* is decided — [§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s rule about an
ask nothing answered, arriving at a call.

⛔ `denied` refuses the call outright, for a spend no approval inside a session should be able to
release: the remedy a refusal names is then a person running the command themselves, outside every
loop. It is the stricter value and not the default, a guard nobody can satisfy being one somebody
edits.

What a role does on meeting each value, so that its pass neither ends on the refusal nor asks
twice, is
[§ The loop → A go is asked for in the pass](03-the-loop.md#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out).

A performance target's command is started by a carrier, where no command position shows it, so
the carrier runs none that spends unless its call names that target under `--spends`. The guard
reads that name back to the command and answers the call as the command itself
([§ 60](67-s60-the-performance-a-project-holds-a-change-to.md#how-a-target-is-measured-and-what-each-reading-does-to-the-merge)). ⛔ A name it
cannot read back is answered as a call that spends.

A paid end-to-end suite is run the same way, by a call of `scenarios.py run` naming it under
`--spends` and each scenario under `--scenario`, with the change's radius under `--radius` where the
project reads one
([§ 31](34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened)).
The guard answers that call from the names in it alone, under this facet's `approval`, and so
answers it where the project lists no command here: a suite can state that it needs `money`.
A release's paid suites are asked about the same way, in one question for all of them, by a call of
`release_runs.py run` naming each under `--spends`
([§ 56](59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases)).

`resume_bar_usd` is the one price the harness states before a turn runs, and a session priced above
it is reported with the figure. Resuming a long session after a gap pays to rewrite the prompt
cache, and the amount is handed to the event that opens the session, not inferred — the only cost
the harness volunteers
([the measurement](../../../../docs/configuration-surface/18-the-window-is-a-resource-the-loop-spends.md#the-threshold-the-window-is-read-against)).
The unit is the figure's own, which is why the key names it. A resume is not the only case the
figure arrives on — a forked session is priced too, and a session carrying the figure is compared
against the bar whatever the harness calls it, so a source the harness starts pricing needs no key
and no edit. Beside the figure the report carries whatever the same event stated about the cache —
whether it had likely expired — and nothing that was not stated.

⛔ A resume the harness gave no figure for is reported as *no figure*, and never as free: § 2's
absence-of-signal rule arriving at a price. An unset bar prices no resume at all, and this arm then
says nothing — a legitimately unset key, by [§ The file itself](02-the-file-itself.md#the-file-itself).

It does not generalise into a spend meter, and no key here states a budget. It prices one event, and
a command's own cost is not a figure anything hands over — which is why the rest of this facet is a
list a project writes
([the measurement](../../../../docs/configuration-surface/18-the-window-is-a-resource-the-loop-spends.md#the-threshold-the-window-is-read-against)).
