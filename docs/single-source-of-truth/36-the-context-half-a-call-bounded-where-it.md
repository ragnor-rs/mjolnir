## The context half: a call bounded where it is made, and what comes back

`plugins/mjolnir/scripts/context.py --self-test` runs in the `Context guard` workflow, with no
credential and no network. The rules are
[schema § 22](../../plugins/mjolnir/config/schema/25-s22-what-enters-the-window-bounded-where-the.md#22-what-enters-the-window-bounded-where-the-call-is-made),
[schema § 22 → The three arms](../../plugins/mjolnir/config/schema/25-s22-what-enters-the-window-bounded-where-the.md#the-three-arms-and-the-one-that-rewrites-rather-than-refuses),
[schema § 22 → A read this session has already made](../../plugins/mjolnir/config/schema/25-s22-what-enters-the-window-bounded-where-the.md#a-read-this-session-has-already-made),
[schema § 22 → The commands a project names as never bounded](../../plugins/mjolnir/config/schema/25-s22-what-enters-the-window-bounded-where-the.md#the-commands-a-project-names-as-never-bounded)
and
[schema § 22 → Why every unestablished fact here proceeds](../../plugins/mjolnir/config/schema/25-s22-what-enters-the-window-bounded-where-the.md#why-every-unestablished-fact-here-proceeds),
and the table below names the arms that carry them.

| arm | what it reads | kind | what it does |
|---|---|---|---|
| `guard` (`PreToolUse`) | whether the project states a configuration at all; then, for a command, its own command positions and the entries the project wrote; for a read, the path and range the call states and the file's own size and modification time | **forbidding** | refuses the call, rewrites its arguments, or says nothing |
| `result` (`PostToolUse`) | the command the result came from, the result's own text, the stated limit and the directory a full text goes to — and, for a read, the path and range it was made over | **computed**, then forbidding | replaces a result with a path, a head and a tail; or records the read the arm above compares against |

The command position is the spend guard's, imported
([schema § 19 → The command position](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#the-command-position-and-why-the-whole-call-is-not-one)).
The suite's own position shapes are asserted here as well. With the entries matched against the raw
text of the call instead of its positions, twenty-five assertions redden — the shapes where the
command is named and not called.

Every green reddens when the mechanism it names is broken, by these counts: with the exemption never
read, four; with a call that already carries its own bound no longer recognised, seven; with the
bounded form a refusal names no longer recognised as a route, three; with every call treated as one
command so that every rewrite is attempted, seventeen; with none treated as one so that nothing is
rewritten, twenty; with a file's signature frozen, the one assertion that a changed file is readable
again; with the ledger forgetting, eight; with the session not told of a rewrite, five; with a
replacement made whether or not it is shorter, eighteen; with the sidecar reported written without
being read back, eight; with a command compared as a word rather than as a path, two; with no text
read out of a structured response, two. A read-back of a path naming no file reports what it could
not read instead of killing the suite.

What the arms do, each against a failure a reading of them would not catch:

- The replacement takes the shape the response arrived in. The harness validates a replacement
  against the tool's own output schema — for the command tool, a block of fields — and on a mismatch
  discards it, keeps the original and adds an error beside it.
- A rewrite answers with the whole input, since the harness assigns a hook's answer over the input
  wholesale: an answer carrying the command alone would bring a backgrounded call to the foreground
  and drop a stated timeout.
- The exemption is read per command, so appending a chained exempt command spares nothing in front
  of it.
- The sidecar's write and read-back do not translate line endings, so a result carrying a carriage
  return is not reported unwritable.
- A bound stated as `--flag=N` is recognised, so the project's bound is not appended over one the
  session already chose.
- A rewrite is not appended past a comment or past the end-of-flags marker, where the shell reads no
  flag at all and the dump would run unbounded while the session was told it was bounded.
- The ledger is a file per read, the lease carrier's shape: a whole-file read-modify-write lost six
  of eight entries of a parallel read batch.

The one arm that acts on a call rather than refusing it is asserted on what it produced. A rewrite
answers with no decision at all, so *nothing* is what a passing call and a dead rewrite arm both
look like: each shape is asserted on the rewritten command carrying the project's own bound, and so
are the two shapes where a longer flag or a named-but-not-called exemption could be misread.

### What this check deliberately does not hold

- **Whether the command accepted the bound.** The flag is the project's statement about its own
  command, added to the arguments as text; nothing here runs the command to find out whether it
  takes that flag, or whether the value means what the project thought. A guard that validated flags
  would carry a table of every project's tooling, which
  [schema § 22](../../plugins/mjolnir/config/schema/25-s22-what-enters-the-window-bounded-where-the.md#22-what-enters-the-window-bounded-where-the-call-is-made)
  keeps out by naming none. A wrong bound is a call that fails loudly on its own next run.
- **Whether a replacement the harness accepted is the one a model read.** What the harness does with
  the field is no longer unestablished: read out of the installed client (the reference states
  none of it), it validates a
  non-external tool's replacement against that tool's own output schema. No run here can confirm
  that the accepted replacement is what reached a window, the plugin's hooks being served from the
  installed checkout rather than from a tree under work
  ([what a session serves](../working-on-the-toolkit.md#what-a-session-actually-serves)).
- **A narrower re-read of a file already read whole.** The key is the path and the range as the call
  states them, so a read of part of a file this session read in full passes. That is also what
  releases a refusal from inside the session, by
  [schema § 22 → A read this session has already made](../../plugins/mjolnir/config/schema/25-s22-what-enters-the-window-bounded-where-the.md#a-read-this-session-has-already-made),
  so narrowing it would close the only route past the arm a session has.
- **Which window a session's reads were read into.** The ledger is keyed by the session the event
  names, and whether a subagent's calls arrive under their own session or under the one that
  launched them is **unestablished**, for the same reason. If they arrive under the parent's, a
  subagent can be refused a read whose content its own window does not hold, and what releases it is
  the same route a summarised window takes: a different range.
- **Whether what a read put in the window is what the ledger recorded.** The signature is taken when
  the read has already happened, so a file written by something outside the session between the read
  and the event is recorded as the content read. The refusal that follows is a false refusal with a
  stated route out.
- **Whether what a session read is still in its window.** The ledger records that a read happened,
  and a window is summarised without being asked. A refusal after that names a file that is no
  longer there to read, which is why the escape above exists.
- **A read that is not the read tool's, or a command that is not the command tool's.** Both arms
  read the two tools the matcher names. A file pulled into the window by something else — another
  tool, an editor action, a subagent's own transcript — reaches no event here.
- **How much of a window anything has left.** That reading is `window.py`'s, against the threshold
  a project states
  ([the measurement](../configuration-surface/18-the-window-is-a-resource-the-loop-spends.md#the-threshold-the-window-is-read-against)); every
  reading here is of the call: a command's arguments, a result's length, a file's own timestamps.
  A result inside the limit and a window at its last thousand tokens are the same answer here.
- **A result already on its way.** The replacement happens after the command ran, so the time and
  the output were spent whichever way this arm answers; what it buys is the window. The arm that
  saves the run is the refusing one, configured command by command.
- **Whether a project's exemption is still true.** A command left in `never_bound` after the role
  that forbade truncating its output stopped existing answers this check exactly as a correct one
  does.
