## 4. The rulings, part 7

### 95. A rules file over its ceiling, and the start it stops

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 95 | Whether a rules file past its ceiling stops anything | **Over a per-file ceiling the next start is refused until the file is split, and the split lands only with no text lost.** Text moves word for word into files loaded on demand, and a check proves that no sentence was lost; the cost is that work pauses for the split. It narrows (92) for rules files and for nothing else: every other size, the always-loaded total and a skill's body included, stays a recommendation. What sets the class apart is that every request of every session carries it, where any other document is paid for by the session that opens it. The risk (92) guards against stands here too, so the way back is a move and never a cut, and what keeps an instruction is the check that finds each unit of text again, not the absence of a refusal. There is no override, and the refusal offers no raise of the ceiling | [schema § 38 → A rules file over its ceiling](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#a-rules-file-over-its-ceiling-and-the-split-that-brings-it-back), [schema § 10 → the start it stops](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#a-rules-file-over-its-ceiling-and-the-start-it-stops), [schema § 7 → the merge it holds](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-rules-files-split-that-lost-text-holds-the-merge) |

### 96. One limit held by several projects on one machine

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 96 | Whether projects that each cap the same machine-wide resource hold one count between them | **A project opts in by a name several projects state, and those projects hold one count and one line.** Projects each counting their own holders alone could together admit more at once than any of them allows. The count lives at one fixed path per user, the home directory being declined because it outlives a reboot and may be shared between machines, and `TMPDIR` because it follows the environment. Where caps differ the smallest holds and every answer names both values: refusing the caller, as Consul's semaphore does, is declined because the refused session usually cannot edit the other project. A lease carries its own project's terms, reading the other project's configuration being declined because it may have moved or not resolve. No project runs another's command | [schema § 7 → A resource several projects share](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-resource-several-projects-share-and-the-one-count-they-hold-it-to) |

### 97. What a landed item's stack leaves on the machine

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 97 | Who removes the volume and images a landed tree's stopped stack leaves on the machine | **The release removes what it can show is this tree's alone, by a command the project states, and names the rest with a reason.** Nothing is removed unless the project states the command, since only the project knows which of its data outlives a stack; the default follows Docker Compose, whose `down` keeps volumes unless asked. A thing another tree's listing also prints is kept, and so is one whose owner could not be read: a wrong keep costs disk and a wrong removal costs data. Reading ownership from the name is declined, because a listing that ignores its tree would then delete every tree's data. The hook asks for the removal and reopens nothing, the item having been delivered | [schema § 10 → What a stopped stack leaves](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#what-a-stopped-stack-leaves), [schema § The loop](../../plugins/mjolnir/config/schema/03-the-loop.md#nothing-is-deferred) |

### 98. The limit a measured figure is held to

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 98 | Whether a figure a change is held to states its limit in the configuration, when (76) keeps a goal metric's target in its command's exit status | **In the configuration, as `min` and `max` beside the command.** The two are different facts. A goal metric tells one loop when to stop, and only that loop reads it. A performance limit is read by the person at the merge, who has to see the figure and the limit side by side, and a change can move it, which has to be visible in the configuration's own diff. An exit status can show neither, and would read a command that broke as a target that was missed. § 33's figure line and its inclusive bounds are reused, so there is no second rule for reading a printed figure — [the reasons](../configuration-surface/72-the-performance-a-change-is-held-to.md#the-performance-a-change-is-held-to) | [schema § 60](../../plugins/mjolnir/config/schema/67-s60-the-performance-a-project-holds-a-change-to.md#the-keys-of-a-target-and-what-is-refused-when-they-are-read) |

### 99. One question for a person's check and the merge

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 99 | Whether a person's check of a change and its merge are one question or two | **One offer carries both, and its options tell a check that was made from one that was not.** Two questions ask the person twice about one change, and a single *yes* standing for both would not say whether the check was made. The answer is read off the harness's record of the pick, never passed by the session, and is written as two records in one comment, so neither stands without the other. A merge without the check is recorded as `waived`, a verdict of its own: written as `approved` it would read later as a check somebody made. The waiver holds at exactly the commit offered and only in the session where the person picked it, which costs a second offer after a push or from another session, `approval_covers: content` included. It covers `human_verification` alone, and nothing where the person merges on the host. The question hook reads a question offering the merge beside that check, which (85) declines for its own case because a false match refuses a live question: here it reads closed constants and the check's name, not wording. ⚠️ It does not hold an `approved` a session writes by hand, except where the last question on the change was the offer and the pick was another | [schema § 7 → A done check a person answers](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-done-check-a-person-answers-holds-the-merge-before-the-ask-does) |

### 100. Where each skill runs, in the session or as an agent

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 100 | Whether a skill runs in the session or as an agent | **Every skill runs in the session, and three of them hand a stated part of their work to an agent.** A skill moves to an agent only where agents cost less over several issues taken together and on two in three of them, with neither more defects nor more red checks, or where one of those counts is lower, the other no higher and the cost no higher. No skill that can be compared meets that rule. One whose result cannot be handed back or tried is not compared, and one that runs too seldom is not judged. ⚠️ The comparison rests on a few issues for each skill, in this repository alone. The comparison is in [configuration-surface.md → Which skills would work better as agents](../configuration-surface/59-which-skills-would-work-better-as-agents.md#which-skills-would-work-better-as-agents-and-why-none-is-moved) | [schema § 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#7-carrier) |

An agent holds no question tool: where a skill runs as one, it returns the question, the session
asks it, and a fresh agent starts with the answer. The last column says what that means for each.

| skill | where it runs | reason | its questions, as an agent |
|---|---|---|---|
| `implement` | the session; its design runs in an agent | in the trials an agent costs about the same and leaves fewer defects, but more red checks, by a margin too small to generalise | returned, asked, started again |
| `review` | the session; its critic runs in an agent | in the trials an agent leaves fewer defects and costs more | returned, asked, started again |
| `load` | the session | in the trials an agent costs slightly more and leaves out more facts | the session asks for the go |
| `start` | the session | its result is the session holding the claim and standing in the tree | the session asks which item |
| `finish` | the session | its writes go to the host, which a trial cannot reach | the session asks for the merge |
| `save` | the session | it writes what only the session knows | returned, asked, started again |
| `file-work-item` | the session; its drafting runs in an agent | a run asks more than one question | each returned, started again each time |
| `close-out` | the session | it runs too seldom to judge | the session asks |
| `accept` | the session | it runs too seldom to judge | the session asks for the verdict |
| `check-and-fix-deploy` | the session | it runs too seldom to judge | the session asks |
| `adoption` | the session | it runs too seldom to judge | none in an ordinary run; any other returned, asked, started again |
| `billing-report` | the session | it runs too seldom to judge | none in an ordinary run; any other returned, asked, started again |
| `cut-release` | the session | it runs too seldom to judge | the session asks before a publish |
| `day-report` | the session | it runs too seldom to judge | none in an ordinary run; any other returned, asked, started again |
| `deploy` | the session | it runs too seldom to judge | the session asks before a live deploy |
| `gate-work-item` | the session | it runs too seldom to judge | the session asks |
| `hours-breakdown` | the session | it runs too seldom to judge | none in an ordinary run; any other returned, asked, started again |
| `session-summary` | the session | it runs too seldom to judge | none in an ordinary run; any other returned, asked, started again |
| `setup` | the session | it runs too seldom to judge | every round returned and started again |

### 101. Whether the checks a push starts run on the session's machine first

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 101 | Whether the checks a push starts run on the session's machine first | **They run here first, are fixed here, and only then is the change pushed; the host's runs are still waited for and still decide the merge.** A session that pushes to find out what fails leaves failed runs on the host, which sends the person an email for each. The cost is machine time. On in every project unless `host.run_checks_locally` says `false`. A check already green on exactly this content is refused, here or on the host, and with the setting off a local run of any check the host also runs is refused, before the push as well as after it. A check that cannot run here is named with its reason and does not hold the push, a second list of them being declined: the project says so beside the command. Which checks a push starts can follow the change, by (110) | [schema § 18 → The checks a push starts, run here before it](../../plugins/mjolnir/config/schema/21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it), [schema § 7 → A push whose checks have not passed here](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-push-whose-checks-have-not-passed-here-held-at-the-call) |

### 102. Who reads what Mjolnir recorded, and where a finding may go

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 102 | Who reads what Mjolnir recorded, and where a finding may go | **The start role reviews the records unasked, and nothing about another project is made public.** The run log, the log of `Stop` hand-backs, and the performance and deploy figures would otherwise be read only when somebody remembered to. A review is due after seven days and ten landings, shows at most three findings, and files an issue only on the person's answer. A finding about Mjolnir made in another project goes nowhere public, its figures included, and a report with its names taken out is no exception (where it is kept is (104)'s, and the one issue a person may have filed from there is (106)'s). An issue filed from a review closes when it lands: the review keeps the before figure and reads the after one itself. A sampled case is judged by the critic and not by the session, which made some of the calls | [schema § 61 → What each cause leads to](../../plugins/mjolnir/config/schema/68-s61-the-review-of-what-mjolnir-recorded.md#what-each-cause-leads-to), [schema § 61 → Whether a fix worked](../../plugins/mjolnir/config/schema/68-s61-the-review-of-what-mjolnir-recorded.md#whether-a-fix-worked) |

### 103. What a release shows to somebody who visits the repository

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 103 | What a release shows to somebody who visits the repository | **An optional step after the tag, in a command of its own, with one question before anything is public.** A cut writes the version and the changelog, and neither is what a visitor sees: the step writes the "What's new" section, the current pictures and the release page. Doing it before the tag would show code that is not yet the release and put a commit after the runs taken at the head; doing it with no question would publish pictures no check can read. The images are made from a clean copy of the tagged code by the project's own command, which is not told the version and has to report the one it read. The approval is of exact texts and images, and the merge keeps its own. A command that makes no image stops the step, since a project that wants text alone leaves the images out. A readme with no place for the section stops it too, rather than having one appended: where the section goes is the project's choice. ⚠️ No hook refuses a page typed by hand, or an ordinary change to the same readme | [schema § 34 → A release announced to a visitor](../../plugins/mjolnir/config/schema/37-s34-the-files-that-carry-a-version-and-what.md#a-release-announced-to-a-visitor) |

### 104. A fault of Mjolnir's met in another project

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 104 | What becomes of a fault of Mjolnir's met in another project | **It is kept in one private file on the machine, and Mjolnir's repository gets only what an invented case shows there.** Left in that project's clone, it is seen by nobody working on Mjolnir. (102) binds every text, with no exception for one without names. So a session on Mjolnir sees that a lead exists and never its figures, an issue needs a reproduction, and a session opened on another project writes nothing to Mjolnir's tracker, but for the one issue (106) allows. A guard on words alone is declined: free wording has no fixed form, so the figures are compared and the wording is read by a person or a review. A yes does not lift the ban, and (106) states the one text a yes admits. ⚠️ Git's own history and GitHub's edit history keep the earlier versions of a text that is corrected | [schema § 14 → No figure and no description of another project leaves its machine](../../plugins/mjolnir/config/schema/17-s14-what-a-role-holds-and-what-may-cross-the.md#no-figure-and-no-description-of-another-project-leaves-its-machine), [schema § 11 → The private file of leads](../../plugins/mjolnir/config/schema/14-s11-session-context.md#the-private-file-of-leads) |
