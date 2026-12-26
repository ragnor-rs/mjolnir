## The live half: one guard, and the two lists that are not interchangeable

The guard stands in front of a shell command that could open a session on a machine that is live, as
a hook of its own with a test matrix beside it. The matrix matters because the verdict rule, the
inversion and the four closed directions are each a line that answers a failure.

**What the verdict depends on is not the command but who would answer the prompt**
([`schema § 21 → Which verdict`](../../plugins/mjolnir/config/schema/24-s21-a-command-that-could-open-a-session-on-a.md#which-verdict-and-who-would-answer-the-prompt)):
a mode a person answers gets an ask, a mode that answers its own prompts gets a refusal, and an
unrecognised mode is read as the second. A guard that always asks enforces nothing in a run nobody
is watching, and a guard that always denies is one somebody turns off.

| the part | does a role or a guard read it to decide what to do next | where it lands |
|---|---|---|
| which commands open a session elsewhere | yes | `session_tools`, a key. Two projects' session commands have nothing in common but being commands |
| which flags of such a command take a separate word | yes: without them the flag's value stands where the machine should | `valued_flags`, per entry, because the command is the project's |
| which machines are not live | yes | the file `allowlist` names, **outside every working tree** |
| which names reach nothing | yes | `local_names`, a key, a loopback name being nobody's identity |
| which machine is live | no: it is every machine no list names | nowhere, which is the inversion |
| who would answer the prompt | no: it is the harness's own state | procedure, and the line this guard exists for |
| where the command is in a call | no: it is the same parse everywhere | procedure, and `schema § 19`'s already |

**Why the two lists are not one key.** The allowlist is a file on a machine and `local_names` is a
line in a repository, and the test that decides which a name belongs in is whether the name
identifies *another* machine: a loopback name does not, and everything else does
([`schema § 21 → The machines named`](../../plugins/mjolnir/config/schema/24-s21-a-command-that-could-open-a-session-on-a.md#the-machines-named-are-the-ones-that-are-not-live)).
Collapsing them into one configured list would put somebody's infrastructure into a repository
anybody can clone, which is the one thing this facet is organised to prevent; collapsing them
the other way — a file for both — would make a loopback name a per-machine fact that every new
checkout has to be told.

**Why the absence of the file makes the guard stricter rather than quieter.** A machine where
nobody has written the list yet is one where every name that list would have cleared reads as live,
so a half-set-up machine is safe by default and the remedy is visible in the refusal
([`schema § 21 → The four ways it fails closed`](../../plugins/mjolnir/config/schema/24-s21-a-command-that-could-open-a-session-on-a.md#the-four-ways-it-fails-closed)).
That is the opposite of how a missing configuration file usually reads.
