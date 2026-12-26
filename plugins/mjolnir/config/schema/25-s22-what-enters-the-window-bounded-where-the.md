## 22. What enters the window, bounded where the call is made

```yaml
context_guard:
  unbounded:                 # required
    - command: "<the command whose output nothing bounds>"
      args_match: "<the pattern the arguments carry, where the command alone does not decide>"
      bound: "<the flag and value that bounds it, added to the arguments>"
      instead: "<the bounded form to run, where no flag bounds this one>"
      reason: "<what the unbounded call would put in the window, in the project's own terms>"
  never_bound:               # required
    - command: "<a command this guard neither bounds nor replaces a result of>"
      args_match: "<the pattern the arguments carry, where the command alone does not decide>"
  result_limit_chars: 20000  # the size a result is replaced above; absent replaces none
  sidecar_dir: "<the directory a replaced result's full text is written to>"
  reread: refuse | allow     # default: refuse
```

The act is a call whose result enters the window, and it is bounded where the call is made, not
summarised afterwards. ⛔ The toolkit carries the command position, the size of a result, the
replacement and where its full text goes, the ledger of what this session has read, the decision
and the report; the project carries which of its commands produce output nothing bounds, what
bounds each, which commands are never bounded, and the size above which a result is replaced. What a
summary of a window costs is
[§ 11](14-s11-session-context.md#a-role-boundary-is-a-window-boundary-and-the-artifact-is-what-crosses-it)'s to state; what
follows from it is this facet's — a mechanism acting after a summary acts on what survived it, so
the only lever that is not lossy is what enters.

It holds none of § 11's rules: that facet says where a role's durable state lives and that the
artifact is the handoff across a boundary; this one holds the calls a window is spent on before any
boundary is reached. It is not the window's threshold, which
[§ 11](14-s11-session-context.md#the-window-a-session-spends-read-while-it-fills) states and reads:
every reading below is of the **call** — a command's own arguments, a result's own length, a file's
own modification time
([the measurement](../../../../docs/configuration-surface/18-the-window-is-a-resource-the-loop-spends.md#the-threshold-the-window-is-read-against)).

`unbounded: []` is the stated absence and means no command here produces output nothing bounds. A
reader reports it as unavailable, and the guard is then installed and silent on that arm, as
[§ 7](10-s7-carrier.md#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it) states of a project with
no exclusive resource. `never_bound: []` is reported by nothing, being the ordinary configuration —
the reading [§ 18](21-s18-the-guard-on-a-command-the-host-has.md#what-may-be-guarded-and-the-two-ways-a-refusal-stands-down) gives its own
exemption list.

**The keys of an entry.** `command` and `reason` are written on every entry, exactly one of `bound`
and `instead` is, and `args_match` is legitimately absent — stated in prose, for the reason
[§ 19](22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without) gives.

- `command` is what stands in the command position, resolved by
  [§ 19 → The command position](22-s19-a-command-that-spends-and-the.md#the-command-position-and-why-the-whole-call-is-not-one), never
  searched for in the text of the call, and compared as a path as § 19 compares it.
- `args_match` is § 19's key at its own facet, for the command that is unbounded in one spelling
  and bounded in another — a log read whole against the same log read for one commit. What it is
  matched against, and the two hazards of matching it that way, are
  [§ 19's](22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without).
- `bound` is the flag and value that bounds *this* command's output, and an entry stating one is
  rewritten, not refused. It is per entry and in the project because the flag is the command's: the
  toolkit names no command's flags, by
  [§ What the procedure models](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls). A call
  already carrying the flag is already bounded and passes untouched, whatever value it carries: how
  large a bound a session chose for its own call is a judgement.
- `instead` is the bounded form to run, for the command no flag of its own bounds, and it is what
  the refusal names: a refusal that states only that it refused leaves editing the guard as the
  route past it ([§ 7](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads)). It is a form, not a rewrite:
  a pipeline or a different command, which a reader of the arguments cannot derive. A call that
  *is* that form passes, compared as the whole call with its runs of whitespace normalised: the
  common form of a bounded one carries the very command it is the remedy for. ⚠️ Equality, not
  containment — a call carrying the form *and other things* is refused — so this compares a call
  against a form a project wrote and never becomes the match on the text of a call that
  [§ 19 → The command position](22-s19-a-command-that-spends-and-the.md#the-command-position-and-why-the-whole-call-is-not-one) replaces.
  ⛔ The bounded form of reading this surface is its reader, which
  [§ 11](14-s11-session-context.md#a-citation-of-this-surface-is-read-through-its-reader) states: an entry refusing a read of
  the whole surface names the reader's index — `surface.py` with no anchor — as its `instead`.
- `reason` is what the call would put in the window, in the project's own terms, stated, not
  derived — the argument [§ 19](22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without)
  makes at its own `reason`.

`result_limit_chars` is a length and the key names its unit, for the reason
[§ 19](22-s19-a-command-that-spends-and-the.md#what-an-approval-is-per-and-the-one-price-stated-before-a-turn-runs)'s price key names its
own. Absent, no result is replaced — a legitimately unset key
([§ The file itself](02-the-file-itself.md#the-file-itself)), reported as unavailable rather than read as a project with
nothing to replace.

⛔ `sidecar_dir` is written wherever `result_limit_chars` is, and a guard expands the variables in
it itself. [§ 11](14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe) has the reader store a path as
written because a role's own command expands it; no command stands between this event and this
write, and a path left unexpanded is a directory named `$TMPDIR` created inside whatever tree the
session is standing in — under [§ 10](13-s10-branch-model.md#10-branch-model)'s worktree model, inside the thing being
torn down. It is outside every working tree for the same reason, and a store under a system temp
directory does not survive a reboot.

### The three arms, and the one that rewrites rather than refuses

Three arms, on two events, and each one's reach is what its matcher fires on, not anything about
the role the call was made under
([§ 7](10-s7-carrier.md#what-a-hook-can-establish-about-the-role-it-is-running-under)):

| arm | the event | what it does |
|---|---|---|
| the bound | before a shell command | refuses the unbounded call naming `instead`, or **rewrites the arguments** where `bound` states a flag |
| the result | after a shell command | replaces a result longer than `result_limit_chars` with the path its full text was written to, a head and a tail |
| the read | before and after a file is read | refuses a read this session has already made, and records each one it did not |

⛔ A read's own result is never replaced, however long it is. The two arms divide by what they read:
a file a session asked for by path is a read it chose the extent of, while a command's output is the
thing nothing bounded — and a role told to redirect a measurement to a file and read the file would
otherwise meet a head and a tail in place of the one thing it was told not to truncate
(`never_bound`, below). A file read *through a shell command* is not the read arm's at all: that is
a command whose output nothing bounds, which the first arm states, and the two never answer about
one call.

⛔ The rewriting arm replaces the arguments and tells the session it did. A bound the session is not
told about is a bounded result read as complete. The channel is the one that reaches the session's
own next request, not the one that reaches a person
([the measurement](../../../../docs/configuration-surface/20-bounding-the-window-at-the-call-and-what.md#what-a-hook-may-tell-the-session-rather-than-the-person)).

A rewrite is made on a call that is one command and on no other. A compound call's arguments cannot
be rewritten without re-rendering a parse of it, and a re-rendered call's quoting is this toolkit's,
not the person's. A compound call carrying an unbounded command is refused instead, naming the bound
to add — [§ 7](10-s7-carrier.md#which-direction-a-guard-fails-in)'s safe direction.

⛔ A call carrying a comment is refused rather than rewritten, because a bound appended behind one is
a bound the shell never reads: the call would run unbounded *and* the session be told its result was
bounded. A quoted word that merely opens with the comment character is refused with it — the parse
strips the quotes, so the two cannot be told apart.

⛔ A result is replaced only once its full text is on disk, read back from the path the replacement
names. A replacement whose sidecar was not written is a result lost, so a write that failed leaves
the result whole and says so. A replacement that would not be shorter than what it replaces is not
made: a limit set low enough for the path and the head and the tail to outweigh the result would
break the arm's promise that less enters the window.

### A read this session has already made

⛔ A read is refused where this session has already read that path, over that range, with the file
unchanged since — each a fact about the call and the file, not a reading of the work
([§ 7](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads)). The day-log role counts re-reading what an
earlier block already read as overhead and cuts the hours for it after the fact
([§ 9](12-s9-day-log.md#9-day-log)); this is the same judgement made before the tokens are spent.

The ledger is per session, derived, and configured by nothing. It is not an artifact a role hands
the next one — [§ 11](14-s11-session-context.md#11-session-context)'s store is for that — and a project that could
state where it lives would be stating a path for a record only one session ever reads.

Changed is read from the file and not from the window: a path whose size or modification time
differs from the recorded read is new content, whoever changed it, which is what keeps an edited
file readable. A range is compared as the call states it, so a read of a different part of the same
file is a different read and passes — which is also what releases a refusal from inside the
session, when a window was summarised after the read and no longer holds it. A refusal names that
route, and no variable stands this arm down: a file read carries no environment for a session to set
one in, unlike the escape [§ 18](21-s18-the-guard-on-a-command-the-host-has.md#what-may-be-guarded-and-the-two-ways-a-refusal-stands-down)
states for a command.

`reread: allow` is a project's statement that this arm holds nothing there, for a project whose
files are written under it by something outside the session often enough that the file's own
timestamps are not the question. The arm reads nothing a project knows, so it is defaulted, not
required.

### The commands a project names as never bounded

⛔ `never_bound` is read by the bound arm and the result arm, and a command named there is neither
refused, nor rewritten, nor replaced on the way back. It does not reach the read arm, which is keyed
on a path and a range and whose own route past a refusal is stated above.

The measured case is a role of this toolkit's own: the day-log role forbids truncating its evidence
output, and [§ 9](12-s9-day-log.md#9-day-log) carries both the rule and why. That role redirects the measurement to
a file and reads the file, so the result of its command carries nothing to replace and the read arm
replaces no read. The exemption covers the project whose evidence comes back in a result instead,
and it is configured and stated the way [§ 2](05-s2-code-host.md#2-code-host) states a mirrored command, not carried
as a special case inside a hook.

An entry's keys are `unbounded`'s two, matched the same way — the command at a command position,
the pattern against the arguments joined by single spaces. `args_match` is what makes that case
configurable: a script invoked through an interpreter stands in no command position of its own
([§ 19 → The command position](22-s19-a-command-that-spends-and-the.md#the-command-position-and-why-the-whole-call-is-not-one)), so the only command an exemption could name is the interpreter,
which would exempt every call of it. The pattern narrows the interpreter back down to the one
script; an entry stating a bare interpreter is a project exempting a language.

⛔ It names commands and never paths. A guard that exempted paths would be deciding which of a
project's files are allowed to be large.

⛔ The two arms read it at different widths. The refusing arm reads it **per command position**:
what spares an unbounded command is that command being exempt, never another command beside it in
the same call — read per call, appending a chained exempt command would spare everything in front
of it. The replacing arm reads it **per call**, because what it would replace is one result carrying
every command's output, so truncating it truncates the exempt command's own. A call the replacing
arm cannot parse is treated as exempt wherever a project states any exemption at all — an
unestablished command position is [§ 7](10-s7-carrier.md#which-direction-a-guard-fails-in)'s proceeding side here.

### Why every unestablished fact here proceeds

⛔ Every fact this guard cannot establish leaves the call alone, and the answer says the call was
held to nothing. That is [§ 7](10-s7-carrier.md#which-direction-a-guard-fails-in)'s table applied: each act here is
a read that can be made again, so none of them is on the refusing side — the inverse of
[§ 21](24-s21-a-command-that-could-open-a-session-on-a.md#the-four-ways-it-fails-closed), where a session opened on a live machine is not undone.

| what could not be established | what happens |
|---|---|
| the call cannot be parsed | it proceeds: a call the lexer cannot read has no reliable command position in it, and reading one out of a parse that did not happen is how a text search gets refused for naming a command |
| the configuration is there and does not resolve | it proceeds, reported, by [§ 19](22-s19-a-command-that-spends-and-the.md#the-command-position-and-why-the-whole-call-is-not-one)'s settled case: what a broken configuration cannot say is whether this call is bounded at all, and the refusing arm would refuse the edit that repairs it |
| the result's own text could not be read | it passes whole: a result replaced on a reading that failed is content lost to a guess |
| the sidecar could not be written | it passes whole, reported, by the rule at that arm |
| the file a read names could not be read | it proceeds: a read whose target cannot be stated is one the ledger has nothing to compare, and the read itself is about to answer better than this guard could |

A configuration that is absent is silent rather than reported, by
[§ 7](10-s7-carrier.md#a-hook-in-a-project-that-states-no-configuration).
