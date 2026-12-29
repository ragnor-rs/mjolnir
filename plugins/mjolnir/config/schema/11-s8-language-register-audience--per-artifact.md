## 8. Language, register, audience — per artifact, not per project

```yaml
language:
  work_item: ru                              # required
  repo: en                                   # required
  prose_width: 100           # columns, for files in the repository; absent means no wrapping
  artifacts:
    day_log:         { language: en, register: business,  audience: "…" }   # private_block
    session_summary: { language: ru, register: business,  audience: "…" }
    billing_report:  { language: ru, register: technical, audience: "…" }
    hours_breakdown: { language: ru, register: business,  audience: "…", duration: { resolution: minute, hours: "ч", minutes: "мин" } }
    work_item:       { language: ru, register: business,  audience: "…", exempt: [plan] }
```

A project may write its cards in one language and its repository in another, split by audience; a
branch slug there would have to be a **translation** of the item title, never a transliteration, and
two sessions translate one title two ways, so its branch names carry the item's number alone —
[§ 10 → The branch name a claim is taken on](13-s10-branch-model.md#the-branch-name-a-claim-is-taken-on).
A day log may be written in a technical register for the project itself, or in a business register
for someone outside the build. These are three settings, not one.

The three roles one name used to cover are three keys here, each with its own reader.
[§ The loop](03-the-loop.md#the-loop) names the roles apart and this is where each one's audience is stated: the
session summary's is somebody outside the build, the billing report's is whoever pays the invoice,
and the hours breakdown's is whoever is being told where a period's hours went. Each carries its own
triple even where a project gives two of them the same three values, so a project that later moves
one reader and not the others has nothing to split.

**How a duration is written is the artifact's too**, so the hours breakdown's triple carries
`duration`. Its `resolution` is the one unit every part is a whole number of, and the carrier states
it nowhere else. A total finer than the resolution is rounded to it, half up, and the artifact
states the total as handed over beside the rounded figure; that is the only adjustment made to a
total the role was given ([§ The loop](03-the-loop.md#the-loop)). The form follows from the resolution: a
hundredth of an hour is written as decimal hours, which is the default, and a minute — which is no
finite decimal fraction of an hour — as hours and minutes in the triple's own unit words, a zero
component dropped (`120ч 29мин`, `45мин`, `3ч`). Unit words stated under the hundredth resolution
are a stop rather than ignored, and so is a resolution outside the two.

### Who a work item is written for

**`language.work_item` states the language an item is written in and nothing about its reader.**
Without a reader, the filing role writes in the register the request arrived in, and a request
typed by a developer arrives in a technical one. An item's main sections may be for a product owner
to validate, with no code, file path, API name or implementation detail in them, and its technical
content in one trailing plan written from a scan of the code. § 4.4's `declared` can state that plan
and not who the other sections are for, so `language.artifacts.work_item` is the item's own triple.

- **Its `language` is `language.work_item`'s value, and the reader refuses any other.** The
  language sits in two places only because every triple carries one. Stated differently in the two
  places, it would leave a filing role choosing which of them to write in.
- **`register` and `audience` are written on the triple**, as on every other.
- **`exempt` lists the sections the triple does not govern**, each by its semantic name: one of
  the procedure's three that `work_item.template.sections` maps to a heading, or the `name` of a
  `declared` entry. A plan with `source: code` is one such section. **The reader refuses a name that
  resolves to no heading, and a name listed twice**, since an exemption naming no heading governs
  nothing and says nothing. `[]` is the default.
- **Every other section a body carries is governed**, its subsections included. Text before the
  first heading is governed too. A section that is exempt takes its subsections with it.

**The filing role writes the governed sections for the stated audience, and one consumer reads
them back for code, a file path or an identifier.** The filing role runs it on the body before
writing the item, and again on the text it reads back:

```bash
python3 plugins/mjolnir/scripts/item_sections.py register --body-file <the body>
```

What it reports, per governed section:

- **a fenced block** and **a span in backticks**: code, whatever is inside them.
- **a path**: a token carrying a separator and ending in an extension, a URL excepted.
- **an identifier**: a name joined by underscores, a name with a capital inside a lowercase word,
  or a name followed by `()`.

⚠️ **What it reports is a finding for the filing role to judge, not a refusal.** § 8 keeps product
names as they are, and a product written with a capital inside a lowercase word reads as an
identifier here. A path named in plain words, such as "the configuration reader", passes, and so
does an implementation detail written with no identifier in it. The consumer sees forms, not
register.

**Absent, filing is exactly as before the key existed.** The consumer exits `3`, and the filing
role's reply says that no item audience is configured. It never says that the body was found in
register.

### The reply to the person running a role

The reply a role writes in the session is an artifact like the day log, and for several roles it
is the only output. It is the one artifact above whose audience a project does not choose.

**So its register is procedure, and no setting turns it off.** The person running a role is not
a reader a configuration can nominate. This is the placement the authorship rule has under § 6 and
the invocation rule under § 7: procedure, stated inside the axis it would otherwise be a value of.

| Property | Required | Not |
|---|---|---|
| Opening | The position statement the next subsection fixes, then the item's goal in a sentence or two, both left out where that subsection says a reply opens without them, then the finding or the outcome in the first sentence after it | Preamble, or restating the request |
| Structure | Headed sections, lists, tables where the content enumerates | Continuous prose carrying enumerable facts |
| Register | Reference and technical, as a textbook states a result | Narrative, dramatic, or persuasive |
| Length | The position, the goal, the outcome and anything the person must decide, read without scrolling; what else the role owes below them, on the change or on the item | Padding, a decision placed under the detail, or compression into fragments and arrow chains |
| Emphasis | Where a fact is load-bearing | As a default texture |
| Uncertainty | Stated plainly, once | Hedging throughout |
| Completeness | The work the turn was asked for, done — or the one question that blocks it, asked | Work the reply names and the turn does not do, a menu of scopes, or a note for later |
| Before the reply | No text between tool calls: a finding, a change of plan or a long wait is stated in the reply. Two things are still written before it: a question the person must answer before the work can go on, with the facts its own rule puts beside it; and the message § 33 requires before a background deploy is waited on, carrying the path of the log and the command that follows it. This holds over a harness instruction to post updates | The next step announced, a progress line, an interim finding, a plan restated, or a line confirming a step came back the expected way |

The last row leaves the person results and nothing else to read. A turn that runs several legs
ends on one reply, which carries what the file of each leg lists, in the form and the places
[the subsection on the parts](#what-a-reply-says-below-the-opening-and-where-the-rest-goes) states.
What a call spends and what it unblocks, said before the harness prompts for that call, is a fact
of the question the prompt puts
([§ The loop](03-the-loop.md#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out)). The message
before a background deploy is waited on is the hand-over
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#a-run-put-in-the-background-and-what-is-handed-over-while-it-runs)
states.

The Completeness row is [§ Nothing is deferred](03-the-loop.md#nothing-is-deferred) reaching this artifact, not a
second statement of that rule; what that section does not say is that the reply is held to it by the
same check that holds the rest of this table. ⚠️ The reply is where deferring is cheapest — it costs
no commit, no item body and no thread, so every gate downstream of it is green over work named once
in a session and never again, the one escape route the measured violations all took.

This is also the one artifact an account of the run belongs in, by
[§ The loop → An artifact states what is true now](03-the-loop.md#an-artifact-states-what-is-true-now).

Readable and short are different things, and readable wins. **Selection** drops what does not
change the reader's next action; **compression** keeps every fact while destroying the reading —
sentences crushed into fragments and arrow chains. Compression scores better on length than
selection does, which is why the Length row names it and bounds where a thing is said rather than
how many words say it. What goes above the rest is
[the subsection below](#where-the-item-stands-said-before-anything-else), and what form the rest
takes and where it goes is
[the one after it](#what-a-reply-says-below-the-opening-and-where-the-rest-goes).

**The language is the one the person addressed the role in** — not `language.repo`, and not
`language.work_item`. It is the only part of this artifact's triple that varies, and it varies by
who is speaking, not by project, so nothing configures it and no role derives it from the
repository.

**This table is a rule, and nothing mechanical reads it.** A role holds its own reply to it by
having read it, so the toolkit puts it into every session before anything is written. Measured: of
the two channels a hook has, the one that reports after a reply never reaches the writer, and the
one that opens a session is named back by the session it opens. The table above is read out of
this file at run time, so a row edited here is a row every later session is handed. A check holding
six of these rows over finished replies for three days never reached the writer from its reporting
arms, and its hand-back arms bought a second reply each; over thirty hand-backs it was right three
times, all on the Completeness row. What holds the row
that is an act is in
[`docs/single-source-of-truth.md § The reply defers nothing`](../../../../docs/single-source-of-truth/14-the-reply-defers-nothing-held-in-the.md#the-reply-defers-nothing-held-in-the-session-not-on-the-gate).

The Completeness row is the one exception. Work a reply names and the turn does not do is an act,
not a property of prose, so it is held by a check in the session —
[§ Nothing is deferred](03-the-loop.md#nothing-is-deferred)'s, not this section's. Every other row is read by
nothing and enforced by being known.

**No check in this toolkit judges a register, an emphasis, a hedge or a length — on a reply, on a
document, or on a comment.** A machine judging prose was tried on two artifacts and retired from
both; what a project configures under this section is read by the roles that write, and by no gate.
The wrapping below is the one property held mechanically, as a column, not a judgement.

### Where the item stands, said before anything else

**Every reply a role writes opens with the position statement: these lines, in this order, each
written as its name, a colon and its content, before the outcome sentence and before anything
else.** ⛔ Two replies open without it: the restoring role's, where the session holds no item, by
[§ 24](27-s24-session-restore--the-readings-a-pass-is.md#what-a-person-needs-to-choose-the-work-and-where-the-rest-is-kept),
and the answer to a side question, stated below. A person whose
turn ran several legs reads the first lines of the reply it ends on to learn where the item is on
the route. A pass that runs several legs on a bare *start* can write every table each role owes and
still not say which leg the item is in, and the person has to ask.

**A side question is one the person types, which the reply answers without moving the item on.**
Its turn writes nothing to the tree, the tracker or the host, and no step of the item begins, ends
or starts to wait in it. A question about where the item stands is one too. A turn no person typed,
such as one a background task's end starts, never is. Its answer leaves out the lines and the goal
with them, and carrying them is not wrong. A reply that moves the item on carries both, whatever was
asked. No check judges which of the two a reply is.

**The lines are written for a reader who was not in the session.** Lines that name the item and its
leg and carry neither a status nor an address leave that reader asking for them. So they carry the
title, each status and each full address, with the route said as steps, each address on the line of
its subject and what comes next on a line of its own.

| Line | Carries |
|---|---|
| `Work` | The item's title, quoted as the tracker holds it. A role working no item writes what it is doing, in a few words |
| `Item` | The item's identifier, the status the tracker holds it in, in the tracker's own word, and the item's full address on the tracker, separated by dashes. A role working no item writes `none` and no address, and the restoring role holding none writes no position statement at all, by [§ 24](27-s24-session-restore--the-readings-a-pass-is.md#what-a-person-needs-to-choose-the-work-and-where-the-rest-is-kept) |
| `PR` | The change's identifier, the status the host holds it in, in the host's own word, and the change's full address on the host, separated by dashes. The line's name is `PR` whatever the host calls a change. Omitted where no change exists |
| `Previous steps` | The steps behind this one on this item, in order and separated by commas, each said in words a reader who does not know this procedure recognises, or `none` |
| `Current step` | What the pass is in now, said the same way, and nothing of what follows it. Where it is waiting, what it is waiting on and whose that is follow in brackets: the person and the question put to them or the act that is theirs, a run on the host, an exclusive resource and the tree holding it |
| `Next step` | What comes after the current step and whose it is, said the same way: the step this pass or the next one enters, an act that is the person's, or that the work ends here. Where the current step is waiting, what follows once the wait ends |

The lines are this table's and are stated nowhere else. A role's own file cites this subsection and
carries no copy of them, and the table is read out of this file at run time and handed to every
session beside the register above, so a line edited here is the line every later reply opens with.
While the session holds an item, the names of the lines are said to it again before it replies: when
the person types, when a background task's end starts a turn, and after a compaction.

**A step is said as the act itself, never as the route's own word for it.** *Claimed the item and
cut its branch* is a step a reader outside the procedure recognises; the name
[the route's table](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask) gives the leg may
follow it and never stands alone.

**A wait is said once, and an address is said once.** What the pass is waiting on is in the
brackets of `Current step` and is not repeated as the next step: a pass waiting on the person's
merge writes the merge in the brackets, and `Next step` says what the merge is followed by. The
change's address is on the `PR` line and the item's on the `Item` line, and no other line of the
opening carries either.

**A position is a reading, never a recollection.** Each status is read from the tracker and the
host in the pass that writes it. `Previous steps` names a step only where its record exists — a
claim published, a change open, a review recorded at the head — and the brackets of `Current step`
name a holder only as the refusal or the host named it. `Next step` names a step the route or the
person's own stated plan gives, never one the role would like to take. A line the role could not
read says `unread` ([§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)).

**Then the goal, then the outcome, then anything the person must decide, and only then the rest.**
The goal is a sentence or two saying what the item is for, taken from the item's own stated outcome
and worded for a reader outside the build. It is the item's goal and not an account of the pass,
and a role working no item writes none. Those four — the position, the goal, the outcome sentence
and every question or decision that is the person's — are read without scrolling, so nothing the
person has to act on sits under a table. What each role's own file lists as owed in its reply comes
after them, in the form and the place
[the next subsection](#what-a-reply-says-below-the-opening-and-where-the-rest-goes) states.

**What a pass is waiting on, and what it does about it, are
[§ The loop's](03-the-loop.md#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out)**: this subsection states
where a wait is said, and that one states that the pass asks or waits rather than ends.

### What a reply says below the opening, and where the rest goes

**Below the opening a reply is made of the parts in this table, each in the form its row states
and in the table's order.** A role writes the parts its pass has and no others: a pass that
changed nothing writes no list of changes, and a pass that reviewed nothing writes no findings.
A reply that says what changed under labelled bullets, nests each fix under its finding and closes
on a run of notes is one its reader has to take apart.

| Part | Form |
|---|---|
| What changed | A flat list, one change to a line, with no label in front of a line. Then one line opening `Consequence:` that says what the change does that the reader has to know |
| The acceptance condition | A table with one row for each bullet of the item's condition: the bullet, what was read before the work, what is read now, and the verdict |
| The review | One line for each finding: the finding, then how it was fixed. A finding that was not fixed says why on the same line |
| `Notes` | A section under that title, after the parts above. It carries only the facts the person has to act on or would be misled without. A question or a decision put to the person is never here: it stands above every part |
| The record | Everything else the role owes. It is never written in `Notes`: it goes on the change, or in a comment on the item where no change is open, and one line of `Notes` at most says where. Where neither can take it, it is the last section of the reply, titled `Record` |

The parts are this table's and are stated nowhere else. A role's own file cites this subsection, and
the table is handed to every session as the one above is.

**A reference to something only the project numbers or names is followed by what it is.** A
pipeline step, a stage, a tier or a section of a document is a number or a name the reader outside
the build cannot resolve, so *step 6* is written *step 6, schedule extraction*.

⛔ **No item, change or branch is named by its number alone in anything put to the person** — a
question's text and its options, a reply, or what a carrier prints for a role to pass on. An item
carries its title and a change its title and the item it is for, each quoted as the tracker or the
host holds it; a title that could not be read is said to be unread. A change with no issue behind it
says so in the place of its item, after its title, in these words: `no issue is behind this change`.
They are a mark, written as they stand in any language, and they stand for the change named last
before them. Inside a quoted title or in code they say nothing, and before any change is named they
are refused. A change is told from an item in three forms: a change noun before its number (`PR`,
`pull request`, `change`), a merge act (`merge`, `land`), or its address on the host. Each of the
three is held to its title, and to its item or those words, and another change is no item. One that
only another change's quoted title names owes neither. A bare `#N` after any other word cannot be
told from an item, so it is held to its title alone. The position statement meets the rule by its
own lines: `Work` titles what `Item` numbers, and `PR` gives the change's address. Measured on this
toolkit: a start's question offered *Take 4* and echoed a plan's *doing 59*, and the person had to
ask what each was. The question is held to the rule before it is put: `scripts/named_work.py`,
matched before the question tool, refuses one naming work by number with no title anywhere in it, or
a change with neither a titled item beside it nor those words, and names each reference under the
part of its naming it misses. The words are refused over a change that names an issue: its body
carries a closing reference, or its branch is cut for an item. The hook reads both on the host, at
the address the question gives, and `merge_offer.py compose` reads the body and the branch it is
handed and refuses the words for a change that carries an item. ⚠️ Not held: a change named with no
address, or one the host did not answer for in time, goes through, and the session is told that the
statement went unread. An issue that a body names in no closing reference is not seen. A text given
to `check --file`, and a change an offer's facts name beside the one offered, are held to the words
alone. The filing check's own question is the one it lets through unread, quoting its titles and a
message as they stand ([§ Nothing is deferred](03-the-loop.md#what-holds-found-work-to-its-item)).
That is a reading of whether a referent is identified, not a judgement of the prose around it.

⛔ **A question put to the person is laid out in lines.** The ask is the last line, alone. Each fact
it rests on is a line or list item of its own, and facts of several kinds are grouped: each kind
labelled once on its own line, its facts list items under it, a blank line between groups, and no
label repeated on a fact's line. A title an option carries is not repeated in the text, and a fact
the choice does not turn on is left out, for the reply if anywhere. A carrier builds a question so
and a role puts it with its lines kept. Measured: a start ran a plan, a held item and two blocked
ones, all titled, into one paragraph, and a merge ask put four lines each opening `Decision:`. Each carrier's
self-test holds its own question to it; a runtime hook was declined, since a false match would
refuse a live question the person is waiting on.

**What separates `Notes` from the record is one test: whether the person would act differently, or
believe something false, without the line.** What passes it stays in `Notes`, stated whole — a row
that failed, a predicate nothing could answer, a fallback taken, a reading that went unread
([§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)) and a fact the person has to act on. ⛔ A
question or a decision put to the person is not one of these: it is asked above every part, by
[the subsection above](#where-the-item-stands-said-before-anything-else), and `Notes` never carries
one. What does not pass the test is the record: an ingestion flag the role judged to be prose, a
carrier's status line that the host's own state already answers, what the shell holds, and an
enumeration whose every row came back the unremarkable way, which is one line naming the rows.

**A role's own file saying that a thing goes in the reply says that the role owes it.** Whether it
is written in `Notes` or in the record is this test's answer and never that file's, so no role's
file states a place of its own.

**What a role's own file lists as what happens next is the `Next step` line, and is said there
once.** The leg entered next, what enters it and what the work is waiting on are the opening's
([the subsection above](#where-the-item-stands-said-before-anything-else)), so no part below the
opening says them a second time. What such a list owes beyond that one line — what reading the
work back will look like, a route that ends with no leg after it and why — is a fact like any
other, and takes the test above.

**The record has three places, taken in this order.**

- **On the change, where one is open** — its body or a comment on it, by the rules that already
  govern each.
- **In a comment on the item, where no change is open** — written through the tracker port's
  `comment` ([§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)), one comment for the pass.
- **Last in the reply, under the heading `Record` and after `Notes`**, where neither of those can
  take it: the role works no item, the port carries no `comment`, or the line is a fact the
  project bars from an item
  ([§ 3](06-s3-tracker-port.md#a-write-forbidden-by-policy-rather-than-by-capability)). A barred fact goes here and the
  rest of the record still goes to the item. The `comment` operation's fallback is the item's
  description, which a record is never written into.

⛔ **Nothing a role owes is dropped to make the reply short.** The record moves what the person
need not read and removes none of it, and a pass with nothing for the record writes no comment and
no line about one.

**The restoring role's record is kept in none of the three**, by
[§ 24](27-s24-session-restore--the-readings-a-pass-is.md#what-a-person-needs-to-choose-the-work-and-where-the-rest-is-kept): it is read-only on
the tracker and the host, so it writes no comment, and a record at the foot of its reply is the
reply that section exists to end. Its record is a file in the repository's git directory, and
one line of the reply says where.

### Prose line width

Where prose is wrapped is a property of **the surface it lands on**, and the two kinds of surface
a role writes to answer differently.

⛔ **A surface that renders is never hard-wrapped** — a work-item body, a pull request title or
body, a review comment, and the reply above. Procedure, no setting: the renderer reflows at a width
the writer cannot know, so a hard break survives as a ragged line, and a sentence split by a newline
defeats text selection and in-page search. The reader of those surfaces is no more a project's to
nominate than the reply's is.

The test is whether the surface renders, not what it is called. Every tracker and host this surface
names reflows the text it is given, hence *a body is never wrapped*; a project whose items live
somewhere that shows the text exactly as written has a file by this test and wraps it at the
configured width. Of a new surface, ask whether the reader's viewport decides where a line ends, or
the writer's own line break does.

**A file in the repository is wrapped at the width that project states**, and that is
configuration, because wrapping a file buys something: a diff is line-granular, so a reworded
sentence is one changed line, and a check reports against a line a reader can find. How much that is
worth differs between projects ([the reasons](../../../../docs/configuration-surface/04-prose-width-is-a-habit-and-the-habits.md#prose-width-is-a-habit-and-the-habits-differ)).

**Absent is no limit, and not a default of some number.** A project that writes no
`prose_width` does not hard-wrap, the commoner habit of the two; a role writing a document there
leaves its paragraphs unwrapped and picks no width of its own.

What the width cannot reach is excluded by the rule itself, each being a line the format forbids
breaking: fenced and indented code, table rows, and the document's YAML frontmatter, where a field
is one line however long it is.

**The width is measured over what a line can be broken at.** A run with no legal break inside it —
a link destination, an autolink, a bare URL, an inline-code span — is set aside first, and the
line is over only if what is left is. Every such run is set aside, not only one: the stricter
reading flags a citation that could only be met by breaking before the link text, a line
this repository's own documents carry by the dozen.

**The width binds prose written after it is set.** Rewrapping what predates it would repaint every
line of every file and destroy the line-granular diff; a paragraph that predates the width is
rewrapped when it is edited anyway, and not before.

Whether a project holds this mechanically is its own business. This repository holds it on the
gate, and what that check does not reach is stated in
[`docs/single-source-of-truth.md § Prose line width`](../../../../docs/single-source-of-truth/17-prose-line-width-held-on-the-gate-for.md#prose-line-width-held-on-the-gate-for-files-and-nowhere-for-bodies).
