## The spend half: a call put to somebody, and the one price stated beforehand

`plugins/mjolnir/scripts/spend.py --self-test` runs in the `Spend guard` workflow, with no
credential and no network. The rules are
[schema § 19](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without),
[schema § 19 → What an approval is per](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#what-an-approval-is-per-and-the-one-price-stated-before-a-turn-runs),
and
[schema § 19 → The command position](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#the-command-position-and-why-the-whole-call-is-not-one)
— the last being the hundred lines of lesson, about where a command *is* in a call, that the header
of the guard this one is extracted from carries. **It is extracted, not written from the idea**,
since a rewrite from the idea reproduces the defect, so the suite's two halves are the shapes that
must be refused and the shapes that must not, planted beside each other.

| arm | what it reads | kind | what it does |
|---|---|---|---|
| `guard` (`PreToolUse`) | whether the project states a configuration at all; then a `Bash` command's own command positions, and the list the project wrote | **forbidding** | puts the call to the person, or refuses it |
| `price` (`SessionStart`) | the figure the harness states for rewriting a resumed session's prompt cache, and the project's bar | **computed** | reports a price above the bar, or reports that there was no figure |

Both arms answer nothing at all in a project that states no configuration, by
[schema § 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-hook-in-a-project-that-states-no-configuration),
and a project whose configuration does not *resolve* gets the other answer: the call proceeds and
the guard says it held nothing — the one case the fail-direction table does not settle by itself,
argued at
[schema § 19 → The command position](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#the-command-position-and-why-the-whole-call-is-not-one)
— and a project that states nothing also fails to load, so the suite asserts the predicate itself
beside both silences, or an arm with its configuration gate gone would pass.

The call shapes are enumerated by hand: the suite runs the denied command through each shape it
arrives in, in four families — the way it is spelled, what stands in front of it, what it is nested
inside, and what follows it — and the complement is the same path standing where it is **not** a
call: in another command's prose, as an argument, as a redirection's target, inside a
here-document's body — a substitution's spelling included, where the delimiter is quoted — inside
single quotes, and as a longer name merely ending in it
([schema § 19 → The command position](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#the-command-position-and-why-the-whole-call-is-not-one)).
The run prints the count of each family.

Each runner has a call shape of its own in the suite, written out rather than generated from the
runner table — a plant derived from the table would assert whatever the table said. The shapes carry
each runner's own arguments, because a runner that takes a duration or a lock file before the
command is one a bare `<runner> <command>` plant passes without reaching. The tables themselves are
asserted row by row: a mistyped runner, a flag written without its dash, or two shapes joined by a
missing comma matches nothing the parse ever produces, and every other assertion stays green.

Every green plant reddens when the mechanism it names is broken. A redirection's target stands in no
command position, so whether `> <path>` is read as an *argument* has a plant of its own; so do the
price arm's event gate, the quoting plants, the cache-state clause and the two comparison arms of
the surface check.

The decision vocabulary is read out of the surface, so a value the surface states and this carrier
decides nothing for reddens the run, and so does one it decides for that the surface stopped stating
([schema § 19 → What an approval is per](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#what-an-approval-is-per-and-the-one-price-stated-before-a-turn-runs)).

The price arm can be wrong only about a report. The harness states the figure for some sources and
not others; a payload carrying one is priced whatever its source says, and the set of sources is
read only to decide whether a *missing* figure is reported as missing. So a source the harness
starts pricing is handled with no edit here, and the suite asserts that direction directly.

### What this check deliberately does not hold

- **A spend reached through a launcher the project does not list.** A paid script handed to an
  interpreter, or a multi-word string handed to a shell's flag, stands in no command position of its
  own. A project invoking one that way lists the launcher
  ([schema § 19 → The launchers a project lists](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#the-launchers-a-project-lists-and-what-each-one-runs))
  or states that spelling itself, and
  [schema § 19 → The command position](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#the-command-position-and-why-the-whole-call-is-not-one)
  says why no list of interpreters may live here.
- **A spend that runs on another machine.** A call that reaches a remote shell is a command whose
  payload is an argument here, so the guard sees the remote client and not what it was asked to run.
  A project that spends that way states the client and the pattern its arguments carry, which is
  what `args_match` is for.
- **A path spelled another way.** The command comparison is lexical, so the same executable reached
  through a symlinked directory, or spelled in another case on a filesystem that ignores case, is
  not the configured command. A hook that stats the filesystem for every entry on every call is the
  costlier answer.
- **An `args_match` whose anchor is narrower than the calls it meant to catch.** A pattern anchored
  with `^` holds only the call whose paid argument comes first, which
  [schema § 19](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without)
  states at the key — the suite plants both sides of it, and nothing here can tell a narrowing
  somebody wanted from one they did not.
- **A spend that is not a shell command.** The guard reads a `Bash` call; a paid request made by a
  tool of its own, by an editor action, or by something a workflow starts on the host reaches no
  event here.
- **Whether an `args_match` matches the right calls.** The reader refuses a pattern that does not
  compile, since one matching nothing is a paid command that reads as denied and is never refused;
  a pattern that compiles and matches the wrong invocations is a project's own statement about its
  own commands.
- **What a denied command actually costs.** `reason` is prose a project wrote; a figure that is
  stale or wrong answers this check exactly as a correct one does, and
  [schema § 19](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without)
  keeps every cost and every budget in the project.
- **Whether anybody was in fact watching.** The ask holds the call until it is answered; who answers
  it, and whether they read the cost, is the decidable end
  [schema § 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads)
  takes for the review question.
- **An approval remembered across calls.** Nothing is stored, so two identical paid calls are two
  asks. That is the rule, not a limit.
- **What the figure says about any command.** The price arm reads one event's own cost. It is not a
  meter: nothing here knows what a session has spent, and no key states a budget.
