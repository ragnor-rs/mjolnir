## The live half: a session put to somebody, and the names that clear one

`plugins/mjolnir/scripts/live.py --self-test` runs in the `Live guard` workflow, with no credential
and no network. The rules are
[schema § 21](../../plugins/mjolnir/config/schema/24-s21-a-command-that-could-open-a-session-on-a.md#21-a-command-that-could-open-a-session-on-a-live-machine),
[schema § 21 → Which verdict](../../plugins/mjolnir/config/schema/24-s21-a-command-that-could-open-a-session-on-a.md#which-verdict-and-who-would-answer-the-prompt),
[schema § 21 → The machines named](../../plugins/mjolnir/config/schema/24-s21-a-command-that-could-open-a-session-on-a.md#the-machines-named-are-the-ones-that-are-not-live)
and
[schema § 21 → The four ways it fails closed](../../plugins/mjolnir/config/schema/24-s21-a-command-that-could-open-a-session-on-a.md#the-four-ways-it-fails-closed),
and the table below names the arm that carries them.

| arm | what it reads | kind | what it does |
|---|---|---|---|
| `guard` (`PreToolUse`) | whether the project states a configuration at all; then a `Bash` command's own command positions, the entries the project wrote, the file those entries name and the mode the event arrived in | **forbidding** | puts the call to the person, refuses it, or says nothing |

The command position is the sibling guard's, imported
([schema § 19 → The command position](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#the-command-position-and-why-the-whole-call-is-not-one)).
There is one parse, one set of lexer settings, one answer about which token is the command. The
suite's own position shapes are asserted here as well, since what this carrier could get wrong is
the use of the parse. With the import replaced by a match on the raw text, fourteen assertions
redden — the shapes where the command is named and not called.

Every green plant reddens when the mechanism it names is broken. With the allowlist never read,
forty-three assertions redden. A call whose machine sits behind a flag the entry states takes a
separate word passes; its plant points at an **allowlisted** machine behind such a flag, since a
flag's value in no list is held exactly as a live machine is.

The mode table is asserted per member and in both groups: with the session-answered arm answering
like a person-answered one, five assertions redden; with an unrecognised mode read as
person-answered, two. The table is the harness's vocabulary, so a mode the harness adds is read as
unrecognised and refused until somebody classifies it.

### What this check deliberately does not hold

- **A machine that is not the call's first plain word.** The reading is positional:
  [schema § 21](../../plugins/mjolnir/config/schema/24-s21-a-command-that-could-open-a-session-on-a.md#21-a-command-that-could-open-a-session-on-a-live-machine)
  states it and states the direction it is wrong in. A command that takes its target second — a copy
  whose source is local and whose destination is remote — has its *first* word read as the machine,
  which is in no list, so the call is put to a person. Resolving it per command would need a target
  grammar per tool in the toolkit.
- **A name spelled another way.** The comparison is lexical and whole-word: the same machine
  reached by an address rather than by the name the list carries, or by a second alias nobody
  added, is not the name in the file. For a live machine that is the safe direction; the unnamed
  alias of a *cleared* machine gets a prompt.
- **A session opened through a launcher the project does not list, or a wrapper script of its
  own.** The spend half's residue, for the same reason: the thing in the command position is the
  launcher, and no list of interpreters may live here.
- **Whether the machine behind an allowlisted name is still not live.** A name left in the file
  after that machine became live answers this check exactly as a correct one does.
- **A session that is not a shell command.** The guard reads a `Bash` call; a connection made by a
  tool of its own, by an editor action, or by something a workflow starts on the host reaches no
  event here.
- **Whether a person in fact answered.** The ask holds the call until it is answered; the refusal
  makes the answer something asked for in the conversation. Who answers, and whether they knew which
  machine it was, is the decidable end
  [schema § 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads)
  takes for the review question.
- **A mode the harness renames.** The vocabulary is read from the payload, so a renamed mode is an
  unrecognised one and is refused. The gate catches a *dropped* arm and not a renamed mode: the
  carrier's own table is asserted for shape and disjointness only.
- **Whether a project's `valued_flags` is complete.** A flag nobody listed consumes nothing, so its
  value stands where the machine would and the call is held — a false prompt rather than a silent
  pass.
- **A call that cannot be parsed and only *mentions* a session command.** The positional rule is
  suspended there, by
  [schema § 21 → The four ways it fails closed](../../plugins/mjolnir/config/schema/24-s21-a-command-that-could-open-a-session-on-a.md#the-four-ways-it-fails-closed),
  so an unclosed quote around prose naming the command is held, and the report names the whole call,
  there being no segments to count.
