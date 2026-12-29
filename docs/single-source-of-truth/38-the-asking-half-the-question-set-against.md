## The asking half: the question set against the surface it is derived from

`plugins/mjolnir/scripts/_configure_suite.py --self-test` runs in the `Setup questions` workflow,
with no credential and no network. The rule is
[schema § What a project is asked](../../plugins/mjolnir/config/schema/63-what-a-project-is-asked-and-the-one-file.md#what-a-project-is-asked-and-the-one-file-the-answers-are-written-into)
and the question set is derived from it: the surface's own key inventory, read at run time. What
is written by hand is, per key, which of three things answers it — a reading, a question, or a
stated decision not to ask. The coverage arm compares the two sets **both ways**: a key the step
answers and the surface no longer declares is a question about a facet that is gone, which a project
answers into a configuration the reader then refuses.

The shared reader skips a `- key:` line, an entry not being a key, so the first key of every list
entry the surface shows — the workflow a check names, the tier a test tier is, the command a local
check runs, among others — is invisible to a walk taken off its key inventory. The step reads those
in one pass with the ordinary keys: document order is what the questions are put in, and two walks
concatenated would ask which command a check mirrors before asking whether the project has any
checks at all.

A facet added to the surface reddens the coverage arm until a question reaches it, which is the
facet-added arm. Its plant goes into a copy of the surface, never into the file: version control's
own checkout of the file cannot tell the break from any other uncommitted edit to it.

**What else it holds**: every question carrying what the surface states about its key and nothing
the step decided — the alternation as a menu, the requiredness, the condition, the default, the
private mark, the facet whose carrier may be absent; a key the interrogation answered not asked
again; a tracker's own vocabulary becoming the **menu** of the question it answers while the
question is still put; the shortfall naming every key at once rather than one per round trip, in
each of the four ways a configuration can be short; a private-marked value routed out of the
tracked block and a private value with no layer stated refusing the write with nothing written;
every shipped example written into a fresh tree and accepted by the reader; a second write leaving
the file byte-identical; a configured project's own comment surviving an edit of one key; a key
the surface marks `# suggested` asked with its value, of an unconfigured project and of one
configured earlier, a sibling's answer offered beside it, a declined one asked of nobody, the
write refused while it is undecided, and an answer changed later taking the other key's place; a
project beside one that merges proven changes without asking still proposed `ask`; no path filter
proposed where the host requires a check, by a protected branch or by a rule, or where that could
not be read, and a sibling's own setting never carried over, with what a filter does to a required
check said first; and the head marker at the head alone, carrying nothing that moves, removable, and
absent from a file a person wrote.

The two read-back conditions need two fixtures. A file that stops loading is the first; a file that
**loads and does not carry the change** is the second, and the two come apart only where a
configuration states a key twice. The plant is a duplicate inside one block: a second block
appended at the end replaces the whole block and is then refused for the keys it drops, which is
the *first* condition firing.

Two spellings this step shares with other files: the placeholder form the private-value sweep reads,
and the three words a vocabulary read answers with, which are the port's. The port's are imported —
it ships in the plugin beside the step — while the sweep's is stated in the step and asserted equal
here, that file living with this repository's own tools and not in the plugin, where no adopter has
it. The arm is skipped rather than failed in a tree without that file, which is an adopter's.

The editor finds a key only inside its own block: a child search that stopped only at column zero
would run on into a **sibling** block and edit a key of that name there, while holding on every file
whose blocks happen to be in a helpful order. The plant is two sibling blocks at one depth, each
holding a key the other does not. The one thing an edit does not keep is a comment inside a list, a
list being replaced whole because an entry's position carries meaning the facets state; that is
asserted as a bound.

### What this check deliberately does not hold

- **Whether a question is a good question.** The coverage arm holds that every facet is *reached*;
  nothing reads whether what is asked about it is the right question, or whether its wording would
  get a correct answer out of a person — the *quoting* kind of check.
- **Whether a detected value is right.** A reading is asserted to be taken, reported, and turned
  into a question where it fails; whether the slug a remote names is the repository somebody meant
  is a fact only they hold, which is why the step reports every reading.
- **A tracker's own interrogation against a real tracker.** Each adapter's `read_vocabulary` is held
  by that adapter's own suite against a substituted transport, which is where the decisions are —
  an archived list left out, a nameless label left out, one tracker's statuses flattened across its
  issue types, another's left unestablished because the field is a project's to name. No run here
  reaches a tracker, so what a live instance answers is unestablished by this gate.
- **That a configuration the step writes is one an adopter wants.** The reader accepting it is what
  is asserted; whether the project then runs is every other check's subject.
- **Whatever is not committed**, and **issues and pull requests**.
