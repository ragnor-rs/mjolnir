# Changelog

## 0.2.0

The loop can now prove an item against its own criteria before it asks for the merge, a project can
state the model and effort a role runs at, and a session holds its item from the claim to the
landing. What an upgrade needs comes first. The rest names the changes a reader would notice, by the
part of the loop they are in; `git log v0.1.0..v0.2.0` lists every one.

### What an upgrade needs

- Python 3.14 as `python3`.
- A configuration that calls Python, in a command, a hook or a skill, has to state `type_check`: a
  checker, or the opt-out with its reason. One stating neither is refused when it is read.
- A session creates a work item, opens a pull request and merges only through the toolkit's own
  commands. The same act typed by hand is refused.
- With a tree per item, a commit, a push or a new branch in the shared checkout is refused on a
  branch no claim holds. The integration branch, a protected branch and the branch exempt changes go
  to stay free.
- A `done` check a person answers, standing before `merged`, holds the merge until their passing
  answer is recorded at the commit being merged.
- An item branch takes its base by a merge. A force push onto a branch with an open pull request is
  refused.
- Saves with no stated directory, and the records a merge is held to, are kept in the clone's git
  directory, where they survive a reboot.
- A rules file over 150,000 characters stops the next start until it is split.
  `documents.rules_files.ceiling` sets the limit.
- A design practice the project's documents do not state is looked up on the web as a general
  question. `practices.lookup: never` turns that off.
- Work items are written on Opus at high effort by default. A session on a lower model family asks
  first and keeps its own model without your yes, and one on a higher family keeps its own.
  `levels.composing` states another level.
- The pipeline workflows are in a second plugin, `mjolnir-orchestration`, needed only by a project
  that sets `orchestration.item` or `orchestration.milestone` to `workflow`.

### Proving an item, where a project turns it on

- An item's acceptance criteria can be kept as a ledger that the work, its review and its merge
  read.
- A criterion's test is written by an agent that cannot see the implementation, and a read-only
  critic confirms it. A critic's finding counts only once it is reproduced.
- The review runs the change, keeps the evidence for each criterion and has a critic judge it. The
  merge ask shows that evidence.
- A session that stops short of the item's goal is sent back to it, within a budget of returns.
- Criteria can name the tests and scenarios that exercise them. A review runs exactly those, and a
  release can run them with its smoke tests.
- An item can run as one pipeline that stops at the merge ask, with several attempts graded side by
  side.
- A milestone can hold a contract agreed before its items are filed, and run its items as a set.
- A proven change inside limits the project sets can merge without the ask.
- Filing can judge a request against the project's design and code before the item is written.

### Design before the first edit

- Every item opens with one design stage, run by a planner agent: the research, the project's
  practices, and a plan whose every step names its files and its check.
- Research can be handed to read-only agents, one of which reads the web when asked to.
- A design correction a person gives is recorded in the project's practices, read before the next
  item's first edit and held to in its review.
- A design question is asked before the first edit and never after it. It offers rejecting every
  option, which starts a deeper round.

### Starting and claiming

- A claim reads the tracker first, so an item somebody holds by hand is not claimed over. An
  unstarted one assigned only to you starts without a question.
- Two sessions racing for one item leave one claim. The claim records its session, only that session
  works in the item's tree, and it can hand the claim over.
- A start is declined in a session that already holds an unfinished item.
- Taking a claim sets the assignee and moves the item to in flight.
- A plan you state for the next session is recorded and followed by its start, which asks again once
  other work has landed. You can retire it on your word.
- A project can route the items a person writes by hand to that person, by label or type, in
  `carrier_routes`. A readiness label can yield when nothing else in its milestone can be taken.
- Statuses can differ by item type, and the project says at which status a blocker clears.
- Entering a tree waits for the agents the session still has running.
- Claims and ordering read an item by its tracker key in either form.

### Review, merge and after

- A wait for checks reads the merge state first, covers every run the change reaches and paces its
  requests to the host's limits.
- A local check the host will run anyway is refused before the push.
- The merge waits for every check a person answers, and for the newest run of a check that reads the
  pull request's body.
- Where `try_it.target` names a stack, a person is asked to try a change only after the role has run
  it there. The commands they are handed work as written, and a page with a design is beside its frame.
- A project can leave the merge to a person on the host, and an open session notices it.
- An item that needed no change is closed with its reason. A criterion only a deploy can answer is
  held past the merge.
- A landing writes its save, and removes what the item's running stack left or says why it stays.
- The merge ask links the pull request, whose body is held to the sections its template names.
- Landed work can be put to a person as one batch to check, with a verdict kept on each item.
- Work found beside an item is done in it. A separate item is created only when you ask for it.

### Models and replies

- Each role and agent has a model and an effort, stated in `levels` or defaulted. A role below its
  level composes in an agent at that level, and a costlier model family is used only on your yes.
- The edits of an item can run at a lower level than its design.
- An agent's report is kept as a file, and the session receives its address and counts.
- A reply opens on the item, its pull request, its goal and what comes next.
- A question names work by number and title, groups its facts and ends on the ask.
- Between tool calls a session writes nothing but a question or a required hand-over.
- A load opens on what is in flight, how far the milestone is and what can be taken next.

### Setup, context and shared resources

- Setup proposes a whole configuration, asks only what it could not infer, and prepares the project
  on one yes. It offers to switch off connectors and plugins no session used.
- One command lists every script mjolnir runs in a project with its type-check verdict. Scripts that
  fail today can be kept on a list that only shrinks.
- Past a window size the project states, the session saves and goes on in the same turn.
- A snapshot is kept before a compaction. Where `context.artifacts.max_age_minutes` is stated, a
  stop is blocked once over a landing with no save, or over changes no item holds.
- Skills are shorter, and read the parts only some runs need when their condition holds. The rules a
  session is handed at its start arrive whole.
- A documents check can report sizes over a recommended budget, and text copied between documents.
- Each time a stop hook hands a turn back is recorded, so a wrong one can be found. A turn that
  claims an item and goes no further is handed back once.
- One command reads what sessions spent in tokens off their transcripts, and prints only numbers.
- Projects on one machine can share one count on a resource and state a command that says whether it
  has room. A wait names every holder.

### Deploying and releasing

- A deploy can name several targets as one run, and filing names the item's milestone.
- A live data step with nothing pending needs no go.
- A project states once how a browser reaches each target, and acceptance takes its screenshots
  through it.
- A version can be kept and cut on its own branch, with its fixes brought back, and a cut can be
  followed by a development version.
- A close-out over one milestone judges only that milestone's items.
- Text sent outside is refused where it names another project, a machine or a person.
- The report on a session's environment lists the harness's own variables apart from credentials.

## 0.1.0

The first tagged version, cut on 2026-11-30. It carries every role of the loop listed in the
README, each one reading a project's own `.claude/mjolnir.yaml`, together with the hooks that
enforce the records those roles write, and the release configuration that cuts every version after
it.
