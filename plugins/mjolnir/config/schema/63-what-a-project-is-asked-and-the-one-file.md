## What a project is asked, and the one file the answers are written into

The step above writes the artifacts; this one writes the configuration. The two are separable
because the install waits on no answer, and this is the half that asks. It replaces hand-writing the
file: a board id, a status word or a label prefix mistyped there fails much later and somewhere
else, with the mistake nowhere near the failure.

⛔ **The question set is this surface's own key inventory, read when the step runs.** It is not a
list in the step and never a list here: a facet this surface states and the step never asks about is
a bug in the step, and the step's own suite says so — a facet added below after the step shipped
reddens it until a question reaches the facet. What the step holds per key is which of three things
answers it — a reading it takes, a question it puts, or a stated decision not to ask — and
nothing else: the menu, the requiredness, the condition, the default and whether a facet may be
absent are each read from the markers [§ The file itself](02-the-file-itself.md#the-file-itself) already declares.

This is procedure and declares no key, by the device [§ An artifact states what is true
now](03-the-loop.md#an-artifact-states-what-is-true-now) and the install's own section each use: a project that
could configure its own interrogation is a project that can turn off the questions it is worst at
answering.

```yaml
# procedure: setup
```

**The five properties of asking, each of which is this step's own rather than any facet's:**

| | |
|---|---|
| **Ask rather than infer where a wrong guess is quiet** | A code root that is its own repository under another owner reads exactly like a directory of this one, and a nested repository ([§ 1](04-s1-roots.md#1-roots)) cannot be guessed — each fails having done something plausible first. ⛔ **Whose answer it is decides this and not how hard the reading would be** |
| **Detect what is detectable, and read nothing twice** | A tracker's own vocabularies are read rather than asked, through [§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s `read_vocabulary`; a reading that answered is not then put as a question with its own answer beside it, there being nothing a person could check it against. ⛔ **A reading that did not answer is reported as unestablished and the key is asked** — never filled in, which is § 2's absence-of-signal rule arriving where a guess would be cheapest |
| **A vocabulary is a candidate set and not an answer** | What a tracker publishes becomes the **menu** of the question it answers, and the question is still put: a label set is every label anybody has used, and which of them is this project's convention is a person's to say |
| **The writer question is a person's, always** | Statuses can be enumerated from a tracker; ⛔ **nothing in any tracker records who is allowed to set one** ([§ 4.2](07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer)), so that half is asked wherever the words were read. The same class is a target that publishes ([§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes)) and what a local verdict proves ([§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)) |
| **A menu, never a free-text field, wherever this surface names a shared vocabulary** | The readiness predicates ([§ 5](08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)), the `done:` checks ([§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)) and the day log's exclusions ([§ 9](12-s9-day-log.md#9-day-log)) are each a closed set this file states, so a value added there reaches the question without the step changing |

⛔ **What a person is shown first is a whole configuration, and what they are asked is what it
could not infer.** The step builds the proposal from four places and every value says which: what
it read, what the configured project beside this one states, this surface's own default, and what
the person or the project's own file has already answered, which wins over the rest. The key count
is the step's workload and never the person's: what is asked is counted in **decisions**, a block
nobody has addressed being one decision however many keys it carries, and a key this surface marks
a default for being shown once among the defaults and not asked.

⛔ **A key marked `# suggested` is asked although it is optional**, on a first setup and of a
project configured before the key was marked. Every other optional key left out is shown among what
is left unset and confirmed with it; this one's absence leaves something unread that nobody would
notice, so confirming it in a group is not deciding it. The suggested value is put with the
question, silence takes nothing, and an `absent_reason` in the key's block answers it for good.
The two are one decision, so an answer that changes it later takes the other's place in the file.
**The write refuses a configuration that leaves it undecided**, naming both keys, and the shared
reader does not, so a configuration already written keeps every role running until it is written
again.

⛔ **A proposed value is offered and never taken.** It is shown with where it came from and written
only once the person hands the proposal back, which makes it their decision as much as an answer
they typed. What this step may not do is the silent half — state a value no report names. The
readings are no exception to the second property above: a key a reading answers is never proposed
from anywhere else, so a slug that could not be read is asked and not filled in from a sibling.

**The sibling is the configured project whose makeup matches this tree's best, and then whose host
does**, read from the directory this project sits in or from one the invocation names — an
argument and never a key, by this section's own rule. Which sibling was read, and why, is reported.
What it states about how it works is proposed; ⛔ **what it states that names something outside any
repository — a board, a deploy target, a document — is offered with the question and never
proposed**, the first property above arriving where a sibling's value is most plausible. So is
what it answered for a `# suggested` key, which each project decides for itself. ⛔ **Its `merge`
block is neither offered nor proposed**: who merges is each project's own decision, so the default,
that the person is asked, is what is proposed whatever the sibling states. A key the sibling
leaves unset under a block it states is its own stated absence, proposed with the block and named.

⛔ **Every answer is held to the reader before the next question is put, and never first at the
write.** The reader is the one statement of what a configuration may hold, so the step asks it and
states none of those rules again: a value it refuses is taken back out and its question put again
with the reader's reason, a key an answer makes necessary becomes a question in the same pass, and
an option the reader would refuse given what is already answered is dropped from its menu.

⛔ **A question the answers have already decided is not put again**, and the decision is read off
what they state, or what this surface's own default states for them, never off a block they merely
leave out. A key inside a list is answered by the list's entries, and by `[]` where there are none;
a key under a facet answered `none` is unreachable; a key under a single value addresses a shape the
project did not choose; a key only one kind's block carries stands only under that kind, the default
counting as the kind where the answers state none, and a key marked `# required` with no condition
being every kind's; a key every named root states for itself is not asked of the project; and a key
[§ 28](31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)'s list names has its value in the private
layer. What stands is narrowed and what is covered is not: the step's own suite still holds every
facet this surface states to a question, and a block nobody has addressed is still asked. So is a
block that states its carrier and nothing else: it has answered which carrier and none of what that
carrier reads, so a priority answered `label` still owes its prefix, its values and its writer.

⛔ **An absence is captured as a decision and never left unset.** A facet answered as absent carries
`absent_reason`, and the step refuses to write a `carrier` of `none` without one. The trigger is
asked for and not refused on: whether a facet *has* a `revisit_when` to state is a judgement about
the project, so the question puts it and nothing here reddens on an answer of none.

⛔ **Its questions write nothing to the tracker or to the code host. Once the file is written, it
prepares the project the file describes.** Adopting a project changes it, and a configuration
whose labels do not exist or whose private file sits one `git add` from being tracked has not been
adopted. So the step reads the configuration it wrote and computes a **preparation**:

- each label the configuration names and the tracker lacks, created through
  [§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s `create_label`. These are the
  labels of every facet carried on labels (§ 4.1, § 4.3, § 4.6, § 4.7, § 4.9, and § 4.8's values
  where `default_map` names them), a route's label and a `label_absent` gate's label;
- each path that must stay untracked and is not ignored, added to the ignore file of the repository
  the path sits in, written so it matches that path and nothing else:
  [§ 28](31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)'s private file, each root's `tree_dir`
  inside a repository, and an artifact store inside one that is not committed. A path naming a
  variable the shell does not set is reported, and never read as a path inside the tree;
- each facet check that is red on the tree the file was written for, reported with its cause and
  a proposed fix.

⛔ **The whole change set is shown once and applied on one confirmation**, and never one change at
a time. What is applied is the plan that was shown: it is computed again at the apply, and a plan
that moved while the person read it applies nothing and is shown again. A dry run reports it and
changes nothing, and a second run over a prepared project changes nothing. A label the tracker
holds under another case alone is neither created nor read as present: which spelling is the
project's is the person's choice. A label the tracker could not be read for is reported unread and
never created blind, and a tracker with no `create_label` is reported with the port's fallback.
What only the person can settle (a file already tracked, a label's spelling, a red check whose fix
is a judgement about the document) is named with why. It is never handed to the person as a list of
things to do that the step could have done.

⛔ **A value this surface marks `# private` is routed to
[§ 28](31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)'s own file, or it is not collected at
all.** It is never written into the tracked one, and a value with no private layer stated is a
refusal naming the key rather than a value written where it fits.

⛔ **One thing it writes is not the project's**, and only on a yes of its own: a switch in the
person's own harness settings,
[below](#what-a-session-starts-with-shown-beside-the-configuration).

The configuration is edited and never re-rendered, by the install's own rule for the same file. Only
the keys the answers change are touched, and a second run leaves the tree byte-identical. A file
that is not there is rendered whole instead, there being no comments to keep.

⚠️ **A key whose value is a list is replaced whole, so a comment written *inside* that list does not
survive an edit of it.** An entry's position carries meaning several facets state — the ordering of
`statuses`, of `readiness` and of `done` each do — so an editor that reached inside a list would be
choosing which entry a key names. A comment anywhere else does survive.

The edit is read back on two conditions, as the install's section states: a file that stops loading
is not written, and neither is one that loads and does not carry the change. A key the project
resolves through § 28 is not read back here — the tracked file states its shape and the value comes
from a file this step has not written yet — and a key the reader cannot resolve at all is reported
as unread rather than as wrong, the write being an act that can be made again.

⛔ **A key a file that already exists does not state yet is placed where its absence is verifiable,
and reported everywhere else.** Verifiable means the file's text states the parent block and not the
child, the parsed file holds a mapping there with no such child, and the parent's own line opens a
block rather than a flow mapping or a scalar. The child then goes at the end of that block, at the
indent its existing children use, and a top-level block the file does not have at all goes at the
end of the file — provided the file it leaves parses to the old document with that one key added and
nothing else moved, since the read-back above compares only the keys that changed. This lets a
person come back to setup to answer a question the first run left open. Every other shape is
reported and never appended — a parent in flow style, a parent stating a scalar or a list, a parent
with no child to read an indent from: a key appended blind is a key stated twice, so what comes back
names the keys for whoever edits the file, with nothing written.

The marker is the generation's and not the file's. A file this step rendered carries a generated-by
marker at its head, so the generation is discoverable later and so it can be unpicked when a plugin
is retired. Nothing in it moves between runs: a head line that moved would be the record of a pass
[§ An artifact states what is true now](03-the-loop.md#an-artifact-states-what-is-true-now) forbids an artifact
outright, and it would make every run a change. ⛔ **What is removable is the marker and not the
file** — removing a project's configuration is removing its adoption, which is a person's act — and
a file a person wrote carries no marker at all: it is edited key by key.

### What a session starts with, shown beside the configuration

Every connector, other MCP server and plugin enabled for the person is text that each request of
every session here carries again, whether or not anything calls it. So setup lists the ones no
stored transcript of the project shows called, and says what switches each off. The adoption check
lists the same, by
[§ Whether a project can adopt](64-whether-a-project-can-adopt-this.md#whether-a-project-can-adopt-this-procedure-at-all-and-the-check-that-answers-it).

⛔ **It is a finding beside the configuration and never a key of it.** The setting is the harness's
and the person's own: a colleague on the same project may use what this person never called. It goes
into `.claude/settings.local.json` of the main checkout, which is where a linked tree's session reads
it from too. A tracked settings file is never written and never proposed, and where git tracks the
local one nothing is proposed.

⛔ **Nothing is switched off without the person's yes, given by exact id.** The write computes the
proposals again and refuses whole where one id is not among them. It changes the keys those ids
name, keeps every other key and entry, and a refusal costs nothing and is not asked again in the
pass.

| What was read | What is said |
|---|---|
| No call in the stored sessions | *No call found in N sessions since a date*, and never *unused*: transcripts cover a limited time and one machine |
| No stored session | *Unread*, with nothing proposed |
| A transcript, a settings file or the project's configuration that could not be read | What was found, with every proposal withheld and why |
| A plugin that ships a part whose use no transcript attributes to it, a hook above all | *Its use is not readable*, and it is never proposed |
| A server a configured role may need: `day_log.evidence.calendars` names a calendar | Kept, with the reason and never the calendar's name. Where no server is recognised as the one that answers it, no server is proposed |
| A connector called in any stored session, whether or not a recent one lists it | Every other uncalled connector is proposed alone. The one switch for all of them is not, since it would turn that one off too |
| No recent session that stored which servers it was handed | *Went unread*, in place of a count of none |
| A listed server whose exact name was not read | Listed with no setting, since a denial matches the exact name |
| The cost | A floor, from the names and instructions the session was handed. A transcript holds no tool's schema, so only a fresh session measures it |

⛔ **Only names and counts leave a transcript**, never a call's arguments or its result. The names
are the person's own, so they stay out of anything written to the tracker or to the code host.

The setting names are the harness's and can change under this step. The carrier holds each one in a
single table with the version it was tried on, says so where the newest session ran another, and
says where a session started since still lists what a setting switches off.
