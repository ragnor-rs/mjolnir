## 9. Day log

```yaml
day_log:                       # private_block
  day_start: "05:00"           # default
  round_to: 0.5                # default
  round_ties: down | up        # default: down
  enforce_grid: true           # default
  streams: [sessions, commits, chat, meetings, host_activity]
  attribute_to: null           # default; private
  ritual_retired: []           # default
  exclusions: [contractual, other_projects, log_upkeep, rework, overhead]   # default
  extra_exclusions:
    - { name: "…", rule: "…" }
  sections: billed_only | billed_and_not_billed
  evidence:
    chat:
      kind: telegram_export | none    # required
      path: "<the archive>"  # required_when: day_log.evidence.chat.kind = telegram_export; private
      patterns: []           # private
      exclude: []            # private
      mixed: []              # private
    calendars: []            # private
```

**Where the entry lands is not a key here.** This section states how a day is measured and what the
entry says; the store it is recorded in is a port of its own, with its own kind, per-kind block and
operation list: [§ 26](29-s26-the-day-logs-destination-port.md#26-the-day-logs-destination-port). A project that states no destination
gets § 26's default, the `file` kind, under which the directory key now sits.

- `round_to` and `enforce_grid` are **separate** settings, each with its own default marked
  above. Three positions were observed: a half hour with the grid asserted, a half hour with ties
  going the other way, and one decimal with no grid assertion at all.
- `exclusions` is an **ordered list of named exclusions** drawn from a shared library, which a
  project may extend through `extra_exclusions`. Its default is a decision — the log measures
  delivered work, so rework and overhead leave the hours as well as the wording — not the only
  possible set.
- `attribute_to` is marked absent above. Set it where the repository has more than one committer
  and the log is one person's: an author filter belongs in the script, never a subtraction by
  hand.
- `host_activity` is available only where the code host has an API for it. On a project whose
  review work happens almost entirely on the host and leaves no other trace, omitting it
  under-measures the day.

**The chat stream names a stream, and its source names a kind.** `streams` carries `chat`, and
which implementation that stream reads is `evidence.chat.kind` — the division
[§ 3](06-s3-tracker-port.md#3-tracker-port) has for the tracker, so the procedure names neither the vendor nor the file.
The archive's own address is a key, `evidence.chat.path`: it is a path on whoever's machine keeps
the log, so a role reads it from configuration, and no file in this repository names one.

- `kind` is **required of every project**, the way [§ 3](06-s3-tracker-port.md#3-tracker-port)'s `tracker.kind` is and
  for the same reason: a project with no chat evidence at all states `none` and is reported as
  unavailable by name, while an unset key and a decided absence read identically.
- `path` is required under `telegram_export` and meaningless under `none`, which is what the
  marker's condition states. It names one archive, not a directory of them — the exported file the
  stream reads, whose newest message is the horizon the role is told to watch.
- `patterns`, `exclude` and `mixed` are facets of that one source and sit under it: the chats
  read, the chats left out, and the chats carrying this project's work alongside something else.
- **`streams` and `kind` have to agree, in both directions.** `chat` in `streams` under
  `kind: none` is a stream with no source to read, and a `kind` other than `none` with no `chat`
  in `streams` is an archive nothing ever opens. Each is refused with a key named; the first reads
  from the configuration exactly like a stream being measured.

Which of this section's values a repository may not be able to hold is the `# private` marks above;
[§ 28](31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold) states what the class is, what the marker
means and what a project does about it. The stream's own `kind` cannot be marked — the marker is
refused on a `kind`, by § 28 — while `streams` carries no mark: the agreement rule above is read
from both of them.

```yaml
# retired: day_log.evidence.chat_patterns
# retired: day_log.evidence.chat_exclude
# retired: day_log.evidence.mixed_chats
```

**Those three are retired, and a configuration still declaring one is refused with the key
named.** They described a source this surface never named, whose archive had no key at all. The
facts live at `evidence.chat.patterns`, `evidence.chat.exclude` and `evidence.chat.mixed`, under the
`kind` that says what reads them.

The stream's retired name `telegram` is not a key, and is refused by the list instead: `# retired:`
acts on the key paths a configuration carries and cannot reach a list member. A member of `streams`
outside the list this section shows is refused with `streams` named and the members it allows
stated.

**`ritual_retired` is this project's own history, and it is names, not patterns.** The bookkeeping
deduction is a closed list in the shared script — the harness's own commands, the two bookkeeping
roles, and this one — and what no shared list can hold is a command *this* project used to have. A
retired name stays matched for as long as it is in the transcripts a day can be backfilled from, so
it is stated per project:

```yaml
day_log:
  ritual_retired:
    - { command: "<the retired command's name>", title: "<the body it injected>" }
```

- **A name, never an expression.** The anchoring is the script's and only the word is the
  project's, so this key cannot widen the deduction onto real work: a pattern catching one real
  instruction removes a working hour and nothing reports it.
- `title` is the title the command's own body arrived under, where it had one, and is `null`
  otherwise. It is not derivable from the name — it is whatever the command file's heading said.
- Namespacing is not this key's business: the shared script matches the bare and the namespaced
  (`<plugin>:<name>`) form of every name on its own list; what is retired is a command that no
  longer exists under any spelling.

```yaml
# retired: day_log.script
```

**`script` is retired, and a configuration still declaring it is refused with the key named.**
The evidence script is the plugin's, one copy, taking every value this section states from
configuration. There is no key in its place: the role names the shared script the way it names the
shared reader and the port.
