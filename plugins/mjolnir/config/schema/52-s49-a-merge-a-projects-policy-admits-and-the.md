## 49. A merge a project's policy admits, and the record it writes

`merge.mode: auto_when_proven` ([§ 46](49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps))
is the one setting [§ The loop → The merge ask is the default](03-the-loop.md#the-merge-ask-is-the-default) admits
in the merge ask's place. This section states what it admits, what it reads to admit it, and the
record it writes. ⛔ **A project stating `ask`, or nothing, reads none of it**: the finishing role
asks, exactly as § The loop states, and the carrier below exits before it reads anything.

```yaml
merge:
  mode: auto_when_proven
  tiers:
    - name: "<the name a record carries>"
      paths: ["<a glob every path the change touches matches>"]
      max_changed_lines: <lines added plus lines deleted, across the change>
      max_deleted_lines: <lines deleted, across the change>
```

A tier is a deterministic rule over the change as the host lists it. A path is read from the
repository's top; `*` and `?` stay within one directory and `**` crosses any number of them. A
renamed file's old path is held to the tier as well as its new one, and a removed file's lines count
as deleted. ⛔ **A file the host lists with no line added and none deleted is unmeasured, not zero**:
a binary or a mode change has a size no line bound reads, and a rename is no exception, since the
host lists a rename whose content changed the same way. A change carrying one is asked about.
⛔ **The reader refuses at load** a policy stating no tier, a tier with no name or a name stated
twice, one with no glob, and a bound that is not a whole number of zero or more.

### What the policy reads

Five readings, each taken about the change at its head on the host. ⛔ **Every one is taken whatever
another answers**, so a change the policy does not admit is asked about with every reason named:

| reading | admits where | read from |
|---|---|---|
| `tier` | one tier, the first in the order stated, holds every path the change touches and both of its bounds | the host's list of the change's files, read whole: a list shorter than the host's own count is unread |
| `bundle` | the bundle is the evidence of an item in the change's own repository that the host says the change closes, it holds at the tree's state now ([§ 48](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#48-the-qa-reading-and-the-evidence-bundle-a-person-is-handed)) with no finding its QA pass carries to the merge ask or keeps answered by a decision given after the first edit, and the tree stands at the change's head on the host | the change's closing references, and `qa.py`'s reading |
| `critic` | the bundle's QA pass names the critic's agent, and the harness recorded that agent ending as `mjolnir:critic`, at the pass's head, answering in its `qa` use with what the pass records | the record below |
| `done` | every check [§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)'s list stands before `merged` is `gate_green`, or a `performance` check the host answers, the change loosens no performance target ([§ 60](67-s60-the-performance-a-project-holds-a-change-to.md#a-change-that-loosens-a-target-says-so-in-the-merge-ask)), `host.checks` is not empty, every workflow it states that a change's own event starts is reported at the head, and every check reported there finished and none failed | the host's checks at the head |
| `threads` | no review thread on the change is unresolved | the host's review threads, read whole |

⛔ **The host's checks are read whatever `done` states.** The setting admits only what the gate has
read passing at the head, so a `done` list naming no `gate_green`, or none at all, does not make the
gate's verdict unnecessary. ⚠️ A workflow whose path filter keeps it off a change is still expected:
a run the host did not report is unread, and the policy falls back rather than read its absence as a
pass.

⛔ **A reading that could not be taken admits nothing**: a host that did not answer, a change that is
not open or is a draft, a host the carrier does not read. Each falls back to the ask, which is
§ The loop's rule for anything the setting does not admit — never a refusal and never a merge.

A `done:` check a person answers, or a gate whose verdict is local, is not answered by the host, so a
project carrying either is asked about every merge: the policy stands in for the person only where
everything it reads is a record somebody other than this route wrote.

### The critic is not the implementing session

The QA critic's findings are written down by the role that dispatched it, which may be the session
that implemented the item, so the file alone cannot say whether a critic wrote it. The harness can:
it reports each subagent's end to the `SubagentStop` hook, with the agent's id and type, and the
carrier records an ending of type `mjolnir:critic` in
[§ 11](14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe)'s record store
under `critics/`. The record carries the head the tree stood at, and the use and
[§ 45](48-s45-the-critic-and-the-reader-that-judges.md#a-finding-counts-only-where-it-was-reproduced)'s digest of the findings document the critic
ended on — as text, or inside a tool call it handed its answer back through — so the critic's own
answer and the file the role kept of it answer the same digest.

The dispatching role writes the id the harness returned into the findings as `agent`
([§ 45](48-s45-the-critic-and-the-reader-that-judges.md#a-finding-counts-only-where-it-was-reproduced)), and the QA pass carries the id and the
same digest ([§ 48](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-qa-critics-pass)). ⛔ **A pass naming no agent, or naming one no record shows
ending as a critic at the pass's head in its `qa` use with the findings the pass records, is a pass
the session wrote itself**, and the change is asked about. A critic dispatched for the diff or for a
test cannot stand in for the QA critic, and nor can findings the session wrote under a real critic's
id.

⚠️ What this holds is the shape, never authorship, as § 44 states for the ledger: a record written
into the store by hand with the right type, head, use and digest is a consistent record. Where the
harness hands the hook the critic's answer — the transcript's text, a tool call's input, the
payload's last message — is unmeasured, so all three are read. ⛔ Only the transcript's final
answering entry is read — its last assistant line carrying text or a tool call, blank or not — being
the one place that records what the critic ended on. A draft before it is not its answer, nor is the
input of a tool it reads with, and an ending that is no findings document, a blank one included,
yields none rather than reaching back to one. The payload's message is read only where the
transcript holds no answering entry at all. An answer none of them yields leaves the
record with no use and no digest, which admits nothing. And it holds the QA pass alone. The diff
critic's and the test critics' passes are not read here.

### The record the policy writes

Where every reading admits, the carrier writes
[§ 7](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads)'s `merge_now` record through § 7's own writer:
verdict `approved`, at the head the readings were taken at, `answered by` the policy's name —
`policy merge.mode auto_when_proven`, never a person — and the answer naming the tier, the bundle's
digest and the critic's agent. The finishing role then merges without asking, and the guard holds
the record as § 7 states. Where any reading does not admit, nothing is written and the finishing
role asks, quoting the reasons the carrier printed.

⚠️ What is compared is the head when the readings were taken and when the guard reads it, as § 7
states for every approval: a push landing between the guard's read and the host's merge is not seen.

### What the policy's carrier holds, and what it never decides

`plugins/mjolnir/scripts/merge_policy.py` is the one carrier. `decide` takes the five readings and
says whether they admit the change, and writes nothing. `admit` takes them again and writes the
record where they admit. `critic-ran` is the `SubagentStop` hook, which never stops a subagent:
whatever it cannot read, it records nothing. An ending that names its report kept by § 45's
hand-back is read off the kept file, and only while that file answers its recorded digest. `form`
prints the format. Whether a tier is a wise one is the project's, stated by stating it. Whether the
readings in the bundle exercise their criteria is the QA critic's. The carrier holds the readings,
the fall-back and the record.
