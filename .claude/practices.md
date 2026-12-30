# Practices this project's changes are held to

## A delegated agent's brief states the request, the settled decisions and the rules it holds

a role composing in an agent dispatched at its configured level (§ 57); the agent sees none of the
conversation

Looked up at: https://code.claude.com/docs/en/sub-agents

## A check for YAML comments reads the text between the scanner's tokens and block scalar headers

Applies to: finding comments in YAML, which its parser drops

issue 1011: the check that the project's configuration carries no comment; a comment on a block
scalar's header line lies inside the scalar's token, so that line is read separately

Looked up at: https://raw.githubusercontent.com/adrienverge/yamllint/master/yamllint/parser.py

## A known false positive is suppressed by its exact identity, never by a pattern or a prefix

issue 660: the env report's harness-set names, held as exact names in boundary.py, each joining on a
measurement that is recorded with it

Looked up at:
https://docs.github.com/en/code-security/how-tos/secure-your-secrets/customize-leak-detection/exclude-folders-and-files

## Composing work starts on Opus at high, and the top family is taken only where Opus falls short

the default level an item or a specification is composed at (§ 57); short means Opus at xhigh or max
still falls short

Looked up at: https://platform.claude.com/docs/en/about-claude/models/choosing-a-model

## A document under docs/ states what is true now and carries no history of any kind

Applies to: every document under docs/

no date, commit, issue or pull request number, version a test ran on, measurement told as an event,
account of who decided what, or former state; the evidence goes on the pull request, and a limit
learned from a measurement is stated as a present-tense fact

Stated by the person on: 2026-12-29

## How deeply a change is reviewed follows the areas it touches and its risk, never its size alone

Applies to: choosing reviewers, critics or review depth for a change

issue 913: the radius of a change is read from its paths and dependents

Looked up at: https://docs.gitlab.com/development/code_review/

## A reviewer asked to review only certain aspects of a change states which ones were reviewed

Applies to: several reviewers or critics on one change

issue 979: each critic's report states the areas it was given, and a needed area none states is
named

Looked up at: https://google.github.io/eng-practices/review/reviewer/looking-for.html

## Results about one defect are grouped, and each result in the group keeps its own identifier

Applies to: showing the findings of several reviewers or analysers together

issue 979: findings of several critics about one defect are one group that keeps every id and probe

Looked up at: https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html

## Where what a change affects cannot be determined, the wider check runs

Applies to: any selection of checks or readers by what a change affects

issue 913: an unread signal is named, and the change is never read as small

Looked up at:
https://learn.microsoft.com/en-us/azure/devops/pipelines/test/test-impact-analysis?view=azure-devops

## Lower effort goes to simpler tasks, set explicitly and tested on the project's own tasks

Applies to: choosing the reasoning effort of a delegated agent

issue 913: the planner runs one step lower on a small change, held to a before and an after figure

Looked up at: https://platform.claude.com/docs/en/build-with-claude/effort

## An implementation plan is kept current: a step the work shows wrong is changed in the plan first

the plan a role keeps before its first edit, which the approach ask and the review read the change
against

Looked up at: https://developers.openai.com/cookbook/articles/codex_exec_plans

## A skill reference is read unsubstituted, so the skill file states what its root placeholder means

issue 669: the review skill's references keep their commands' plugin-root placeholder and SKILL.md,
substituted on load, names its value

Looked up at: https://code.claude.com/docs/en/plugins-reference

## A skill keeps what only some runs need in references one level below it, linked with a condition

issue 669: the review skill's conditional parts moved under skills/review/references/, each linked
from SKILL.md with the condition it is read on

Looked up at: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices

## A skill's description says in one clause what it does, then when to use it, and nothing more

the skill and agent frontmatter every session preloads (issue 678): third person, the trigger
phrases in the when part, the procedure left to the body

Looked up at: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices

## An anchor matching no heading is refused by name, never resolved to the nearest one

issue 666: surface.py printing the unit a citation of schema.md names; matching is exact

Looked up at: https://glama.ai/mcp/servers/safiyu/kontexta/tools/files.read_section

## A comment a tool reads is known by that tool's own documented marker, never by its look

issue 914: which new code comments need nobody to ask for them; each tool documents its own markers

Looked up at: https://eslint.org/docs/latest/rules/capitalized-comments

## A copy report extends shared word windows of a set length into maximal runs, prose only

issue 668: documents.copied_words; fenced code and headings are kept out of the compared words, as
jscpd and mdsmith keep them out

Looked up at: https://jscpd.dev/guides/how-detection-works

## An approval given in advance ends with its session and at one word, and each act is recorded

Applies to: an approval a person gives in advance for several later actions

issue 994: words approving merges in advance hold for their session alone, the merge guard reads
them again at each merge, and each record says that it was given in advance

Looked up at: https://air-governance-framework.finos.org/mitigations/mi-24_human-in-the-loop-action-approval-gate.html

## An order between undated GitHub milestones is stated outside the tracker

issue 640: GitHub orders milestones only by due date or completeness; this repository's are undated,
so `ordering.record.sequence` in `.claude/mjolnir.yaml` states their order (§ 40 order: stated)

Looked up at: https://docs.github.com/en/rest/issues/milestones#list-milestones

## A GitHub rate-limited answer is waited out by the wait the host names, never re-asked at once

issue 694: retry-after, else the reset where x-ratelimit-remaining is 0, else at least 60 s doubled
on a repeat; requests serial; the runs port's settle and every gh transport

Looked up at: https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api

## Affected-test tools take the base as a flag, with a presettable environment variable

Applies to: commands told a base revision and changed files; affected-test selection

the affected-tests command of § 31 is told the change in its environment, since the command is the
project's own text and its flags are not known

Looked up at: https://nx.dev/docs/features/ci-features/affected

## A test run that executed nothing is an outcome of its own, neither a pass nor a failure

Applies to: readings and exit statuses of test runs; executed counts

a local run keeps executed nothing, affects no test and count unread as separate readings (§ 31)

Looked up at: https://docs.pytest.org/en/stable/reference/exit-codes.html

## A test that fails by chance is fixed in the branch that meets it, never re-run until it passes

Applies to: a test that fails now and then on unchanged code

the run log's suite rewrote planted files while calls it had started read them, and compared the
machine's speed; it failed by chance on five branches

Given on: issue 919

## A finding a person dismissed stays dismissed: a later run does not raise the same one again

Applies to: a recurring check whose findings a person can decline

issue 952: a declined review finding is kept with its figure and is not asked again while that
figure holds. Its return at a quarter worse is the issue's own rule, which no source read states

Looked up at:
https://docs.github.com/en/code-security/code-scanning/managing-code-scanning-alerts/resolving-code-scanning-alerts

## Lengths are compared by a percentile, the median for the typical case, rather than by the mean

Applies to: comparing how long commands or requests take

issue 952: a script's length is the median of its records. A passing hook's is a mean, because the
log keeps only its count, total and longest

Looked up at: https://sre.google/sre-book/service-level-objectives/

## A sample nobody picks comes from a closed, ordered pool by a hash rule stated in advance

Applies to: drawing a few cases from a log for somebody to judge

issue 952: the review closes its period, orders a guard's cases by a hash and takes the first ten

Looked up at: https://www.rfc-editor.org/rfc/rfc3797.html

## Test impact analysis runs every test for a change it cannot understand

Applies to: affected-test selection; test impact analysis

an affected-tests command that cannot tell what is affected runs everything it covers (§ 31)

Looked up at:
https://learn.microsoft.com/en-us/azure/devops/pipelines/test/test-impact-analysis?view=azure-devops

## An optional compiled implementation is used where installed, and the plain one is the fallback

Applies to: a library with an optional compiled part

issue 1003: `_parsed_yaml` reads with PyYAML's CSafeLoader where it exists and with the Python
SafeLoader otherwise

Looked up at: https://pyyaml.org/wiki/PyYAMLDocumentation

## While the main branch is red, only a fix for the breakage or its revert merges

Applies to: merging while a run on the main branch is failing

A red check on the base branch holds every merge but the one that turns it green

Looked up at: https://chromium.googlesource.com/chromium/src/+/main/docs/gardener.md

## The files a Python run opens are recorded by an audit hook set in each interpreter it starts

Applies to: finding which files a Python test read, its child processes included

Reusing a passed check while everything it opened is unchanged, and holding each check's list of
files to what its test reads

Looked up at: https://docs.python.org/3/library/sys.html#sys.addaudithook

## A GitHub workflow a path filter can skip is never made a required check: it would stay pending

Applies to: path filters on GitHub workflows and required status checks

Setup says so before it proposes a filter, and proposes none where a check is required

Looked up at:
https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks

## A passed test is reused only for the same program and flags, with every file it opened unchanged

Applies to: the key under which a test result is reused

What has to be the same for a check's result to stand at a later commit; an environment variable a
test reads is not seen

Looked up at: https://pkg.go.dev/cmd/go#hdr-Test_packages

## The path taken without an optional module is tested by blocking its import in its own process

Applies to: testing the path taken where an optional module is missing

issue 1003: the hook and config.py cases set `sys.modules["yaml._yaml"]` to None in the child
process before yaml is imported

Looked up at: https://docs.python.org/3/reference/import.html

## Two implementations of one interface are held to the same tests, the compiled one blocked for one

Applies to: a compiled and a plain implementation of one interface

issue 1003: the same configurations, spellings and hook commands are read with both YAML parsers

Looked up at: https://peps.python.org/pep-0399/

## A fast subset of tests is runnable before a change is submitted, and the rest is the host's

Applies to: which tests run locally before a pull request, and which on the host

the tests a change affects run on the session's machine before the pull request, the full suite on
the host (§ 31)

Looked up at: https://abseil.io/resources/swe-book/html/ch23.html

## A remote write killed at its client timeout is reported unknown, and read back before a rewrite

issue 694: enforce.py record and the prompt arm's merge record; a non-idempotent write is not
retried blind

Looked up at: https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2

## A skill reference over 100 lines opens with a contents list of the sections it carries

issue 670: the finish skill's longer references, each opening with a Contents paragraph as the
review pilot's do

Looked up at: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices

## A client waiting on GitHub reads it on a fixed schedule, never in its own watch

issue 695: settle and conclusion read once a pass at LIST_SECONDS, serially, and keep the budget §
29 states

Looked up at:
https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api

## A prompt-submit hook exits 0 on its own failure, since exit code 2 rejects the prompt

Applies to: a Claude Code UserPromptSubmit hook

issue 998: the header reminder prints nothing and exits 0 whatever it could not read

Looked up at: https://code.claude.com/docs/en/hooks

## A SessionStart hook with the matcher compact restores context a compaction removed

Applies to: text a session must still hold after its window is compacted

issue 998: the header reminder is registered there beside the prompt-submit event

Looked up at: https://code.claude.com/docs/en/hooks-guide

## A hook's network read is bounded below the hook's timeout, and a read cut short reads unread

issue 700: the session-start sweep and the Stop hook's goal arm reading an item's route from the
tracker

Looked up at: https://code.claude.com/docs/en/hooks

## After an item's first edit a decision is settled and recorded for review, never asked mid-leg

issue 705: the implementing and reviewing legs settle a design decision and disclose it in the merge
ask; one nothing settles is carried to that ask

Looked up at: https://www.samuelfaj.com/en/blog/when-should-ai-agent-ask-clarifying-question/

## A decision record names the options considered and the one chosen, with its justification

Applies to: the fields of a short decision record

a record of a choice with no other option or no reason is refused

Looked up at: https://adr.github.io/madr/

## An easily reversed design decision is made by who does the work, any other with consultation

Applies to: who makes a design decision

a role takes its recommended option where undoing it is small and complete, and asks the person
about every other choice

Looked up at: https://www.sec.gov/Archives/edgar/data/1018724/000119312516530910/d168744dex991.htm

## A change's description says why its approach was chosen, its shortcomings and what code hides

Applies to: how a decision its author took reaches the approver

every choice a role took is listed in the pull request with its reason, the other options and what
undoing it takes

Looked up at: https://google.github.io/eng-practices/review/developer/cl-descriptions.html

## A merge gate refuses while any one required person answer is unrecorded at the merging head

issue 712: held_to_record reads each person-answered done check before merged beside merge_now,
whatever else approves the merge

Looked up at:
https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches

## A condition that does not apply is reported as a state of its own, never as passed or missing

issue 874: merge_policy.py answers applies false for the tier with none stated and the end-to-end
reading with no suite, and names both in the reply

Looked up at: https://gerrit-review.googlesource.com/Documentation/config-submit-requirements.html

## What a push carries is read from the commit being pushed, never from the working tree

Applies to: a guard or a runner that reads what a push carries

the push arm of the guard, and the key a local check result is kept under

Looked up at: https://git-scm.com/docs/githooks

## A Python virtual environment is built at its final path and never moved into place

Applies to: building a virtual environment

tools/local_python.py

Looked up at: https://docs.python.org/3/library/venv.html

## A release page is created with the option that refuses a missing tag

Applies to: publishing a release page on a code host

announce.py page passes the client's --verify-tag on every create, so a page never creates the tag
it is for

Looked up at: https://cli.github.com/manual/

## A file that has to keep showing the same content is addressed by a commit, never by a branch

Applies to: links and images on a published page

each image on a release page is addressed at the merged commit, so a later release that removes it
leaves the page whole

Looked up at:
https://docs.github.com/en/repositories/working-with-files/using-files/getting-permanent-links-to-files

## An SVG kept in a repository is a still image, with no script and no animation

Applies to: images shown on a code host

announce.py takes an SVG as an image of a release, and a moving picture has to be of another kind

Looked up at:
https://docs.github.com/en/repositories/working-with-files/using-files/working-with-non-code-files

## An image that carries information has a short text alternative

Applies to: images in a readme or on a release page

announce.py compose refuses an image with no text alternative

Looked up at: https://www.w3.org/WAI/tutorials/images/

## A release's text names the noteworthy differences and every breaking one, never the commit log

Applies to: a changelog entry or a What's new section

the section names the two or three changes a user would notice most, and every breaking one

Looked up at: https://keepachangelog.com/en/1.1.0/

## A generated section stands between two HTML comments, and a second run replaces only it

Applies to: text a command writes into a document people edit

announce.py apply replaces what is between the two mjolnir:whats-new lines and stops where there is
no one pair

Looked up at: https://registry.npmjs.org/doctoc

## A cached tool environment is built under a lock kept outside it and marked as installed last

Applies to: building a cached tool environment

tools/local_python.py: the marker is read again once the lock is held, so two builders install once

Looked up at: https://raw.githubusercontent.com/pre-commit/pre-commit/main/pre_commit/repository.py

## A check that failed beside others is run again alone once the others have ended

Applies to: running checks side by side

the local pass that runs checks side by side: a pass on the second run is reported as one, never as
a first pass

Looked up at: https://playwright.dev/docs/test-retries

## What a reused test result depends on is read from the files its run opened, not from a list alone

Applies to: reusing a recorded test result

issue 1014: a criterion's inputs are observed in its recorded run, and stated ones only add to them

Looked up at: https://gittup.org/tup/manual.html

## Access times find a run's inputs only where a probe first shows that a read is recorded

Applies to: finding a command's inputs from access times

issue 1014: the times are set back first; a failed probe, or a second observed run in the tree,
gives inputs that are not known

Looked up at: https://raw.githubusercontent.com/brushtechnology/fabricate/master/fabricate.py

## An access time is set earlier than the modification time before a run that is to be observed

Applies to: finding a command's inputs from access times

issue 1014: relatime does not record a read otherwise

Looked up at: https://man7.org/linux/man-pages/man2/mount.2.html

## A recorded test result counts for its commit, and later only while nothing the test read changed

Applies to: the test results a change owes, not a criterion's evidence

issue 874: the end-to-end reading holds each recorded run's head to the change's head on the host.
issue 967: a check's passed result stands at a later commit while its command, its Python and every
file it opened are the same. A failed, an end-to-end and a release result never do

Looked up at:
https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks

## A change runs the tests of the code it touches, not the tests of code it leaves alone

Applies to: which unit tests a change runs, before a push and on the pull request

issue 967: unit tests test independent pieces of code. How many run follows how much the change can
break, and a document or a configuration file a test reads is an input like code. The full set runs
on `main` after each merge and before a release.

Stated by the person on: 2026-12-27

## A review stands over a later commit that only fixes its minor remarks, and what stands is said

Applies to: a review or a critic's pass followed by a commit that fixes only what it noted

issue 1016: a QA pass stands after the fix of a dormant finding it kept, and the merge ask names the
commit the critic read and the paths changed since

Looked up at: https://google.github.io/eng-practices/review/reviewer/speed.html

## The tests a release rests on are run again on the code being released, not taken from elsewhere

Applies to: which test results let a release be tagged

issue 872: a release counts only results at the exact commit it releases, the version bump aside.
That a result of earlier code never counts is inferred from the source's re-run practice, not
stated there in those words

Looked up at: https://sre.google/sre-book/release-engineering/

## Fast suites run before long and broad ones, and a failure stops the later ones

Applies to: the order of test suites before a release

issue 872: the smoke suites run first, then the other free suites, and the paid ones are asked about
only when every free one passed. The stop on a failure was read at
https://www.informit.com/articles/article.aspx?p=1621865&seqNum=2

Looked up at: https://martinfowler.com/articles/practical-test-pyramid.html

## A branch with an open change takes its base by merge and push, never rebase and force push

taking a moved or conflicting base into an item branch (issue 717)

Looked up at: https://git-scm.com/docs/git-rebase

## A workflow mapped per item type is read per type; a type with none of its own takes the default

issue 714: work_item.type.statuses_by_type, and the Jira implementation reading
/project/{key}/statuses per type

Looked up at:
https://developer.atlassian.com/cloud/jira/platform/rest/v2/api-group-workflow-schemes/

## A committed document never carries a figure computed from a file it names, moving with each edit

the surface index listed each part's size, so every surface change rewrote it; it now keeps heading,
file and subsections

Looked up at: https://homes.cs.washington.edu/~mernst/advice/version-control.html

## A main working tree is told from a linked one by its git dir equalling the common dir

issue 737: enforce.py's shared-checkout arm; both directories absolute and canonical, a bare
repository skipped

Looked up at: https://git-scm.com/docs/git-worktree

## A missing remote branch is told from an unreachable remote by git ls-remote's exit status

issue 754: ls-remote exits 0 whenever it reached the remote, listing nothing for a missing head, so
only that answer takes the default branch; a non-zero exit still refuses

Looked up at: https://git-scm.com/docs/git-ls-remote

## Git's ancestor test exits 1 for a commit that is no ancestor; any other failure is an error

issue 938: forward_shared in prune.py reads only exit 1 as commits the remote does not have, and any
other failure as a reading that failed

Looked up at: https://git-scm.com/docs/git-merge-base

## An unset git configuration key is read only from exit 1 of git config --get; the rest is unread

issue 937: claim.py brief says no upstream is configured only on exit 1, for a well-formed key in a
tree it has already read; every other failure is reported as unread

Looked up at: https://git-scm.com/docs/git-config

## A reviewer runs a change only in an environment the repository defines; with none it runs none

issue 760: review step 6 reads try_it.py decide --for review; under target none a plan item needing
the running change is reported under step 10, never run on a composed launch

Looked up at: https://docs.gitlab.com/ci/review_apps/

## A dropped record is kept as a tombstone that every reader applies as absent

issue 769: save.py retire-plan keeps the plan with retired said, recorded and word; read_plan reads
it as no plan, never unread, and a later plan keeps it under replaced

Looked up at:
https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/tombstones.html

## A change to the rules that decide its own merge is judged by the base's and goes to a person

Applies to: merge automation; a change that edits its own merge or approval settings

issue 993: the merge policy's settings reading compares the change's merge settings with those of
its base, never judging it by its own version of them, and puts any difference to the person

Looked up at:
https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners

## Where a check ran more than once at one commit, only the newest run of its workflow counts

Applies to: status checks; a run replaced at the same commit

issue 993: the merge policy does not count a finished job that a later run of the same event
replaced; a skipped job replaces nothing

Looked up at:
https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks

## A question put to the person groups its facts, each group labelled once, the ask last and alone

issue 773: the merge ask, the plan question and the try-it check ran their facts as one flat run; a
blank line now sets each group apart

Given on: issue 773

## A question that decides whether the rest applies is asked first, the later ones branching on it

issue 876: a question whose answer can end the work goes first and in a call of its own; the source
speaks of eligibility questions on forms, so a go-or-stop question is an inference from it

Looked up at: https://www.gov.uk/service-manual/design/form-structure

## A dependent question is shown only once an answer makes it relevant, never beside that question

issue 876: after an answer that carries the work on, the remaining questions share a call only where
none depends on another's answer

Looked up at: https://design-system.service.gov.uk/components/radios/

## A change's landing on a branch is read as the tip's committer time, which a GitHub merge sets

issue 770: plan_first reads the latest landing on the branch a plan step's value lands on, against
when the plan was stated; squash, rebase and merge commits each carry the merge time

Looked up at:
https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/about-pull-request-merges

## Between tool calls only a question or a required hand-over is written; results go in the reply

the last row of the register table in § 8, carried to every session by the rules hook; it rules out
an update the person has to read past to reach a result

Given on: issue 784

## A hook tells the session through additionalContext and the person through systemMessage

issue 788: window.py on PostToolUse and Stop; additionalContext reaches the model beside the tool
result or at the turn's end, and blocks nothing

Looked up at: https://code.claude.com/docs/en/hooks

## A rules file loaded whole counts with its @ imports; one scoped by paths frontmatter does not

issue 787: the always-loaded total counting CLAUDE.md, AGENTS.md and .claude/rules files

Looked up at: https://code.claude.com/docs/en/memory

## A subagent's report is kept in a store as it is handed back; the coordinator gets its path

issue 803: handback.py keeps the critic, researcher and web reader reports on SubagentHandback and
SubagentStop and hands back path, digest and counts; no agent gains a write tool

Looked up at: https://www.anthropic.com/research/multi-agent-research-system

## A subagent runs on the session's model unless its call states one, so each agent's level is set

issue 794: levels.py AGENT_DEFAULTS and § 57's agent rows, passed on every dispatch and written out
by setup (critic opus/medium, planner opus/high, researcher sonnet/medium, test writer opus/high,
web reader sonnet/medium)

Looked up at: https://code.claude.com/docs/en/sub-agents

## A hook validating a shell command follows the shell's quote state, never a character scan alone

issue 795: research.py guard's planner arm admits any text inside single quotes, where every
character is literal, and refuses a double quote or a backslash other than \' outside them

Looked up at: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html

## A subagent's dispatches are held by a hook on agent_type; its tool list cannot narrow Agent

issue 795: Agent(type) holds only a main-thread agent, so research.py guard admits the planner's
dispatch of the researcher and the web reader alone

Looked up at: https://code.claude.com/docs/en/sub-agents

## Each step of a plan handed to another executor names the files it writes and the check

issue 795: research.py write refuses an implementation plan step naming no Files: or no Check:

Looked up at: https://arxiv.org/pdf/2509.08646

## An option rejecting every proposal is listed last, once, and worded for its question

issue 780: a design question's rejection option, a listed option and never the tool's free-text
escape, which sends the role back for a further round

Looked up at: https://mrxjobs.com/articles/multiple-choice-survey-questions-best-practices/

## A record of rejected options covers every earlier round, and excludes a rejected one strictly

issue 781: the deeper round's rejected-set record; research.py outcome refuses a rejected option
again, case and whitespace normalised

Looked up at: https://www.cs.ucc.ie/~dgb/papers/Rana-Bridge-2020.pdf

## A value the reader must supply is written in angle brackets, which are not typed

issue 893: try_it.py check reads `<the contact>` in a step command as a value left to fill in

Looked up at: https://pubs.opengroup.org/onlinepubs/9699919799/basedefs/V1_chap12.html

## A record that may not hold a sensitive text carries it removed, masked or hashed, never as it is

Applies to: a record or comment written where some content is barred

issue 991: each part of the answer comment that carries a kind the project bars is replaced by its
digest, and the comment says where the whole texts are

Looked up at: https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html

## A text carrying a value it may not publish is refused for its author to fix, never rewritten

issue 893: try_it.py check refuses a run comment that carries a withheld value, naming the step and
the placeholder

Looked up at: https://docs.github.com/en/code-security/concepts/secret-security/push-protection

## A withheld value is looked for in its encoded forms too, which an exact match misses

issue 893: the run comment is read for the value as written, URL-encoded, JSON-escaped and
XML-escaped

Looked up at: https://docs.github.com/en/actions/reference/security/secure-use

## An allowlist admits a subcommand only in the argument form it reviewed

issue 842: research.py guard admits a planner boundary.py write only as --file, --surface a web
search and --no-project, each once and spelled whole; every value is checked and any other option is
refused

Looked up at:
https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html

## State shared by every worktree of a clone lives under the git common directory

The directory git rev-parse --git-common-dir prints, never one --git-path resolves. Issue 846:
ledger.record_store keeps the ledger, bundle, ties, releases, research, practice notes, critic
records, hand-backs and grouping records under mjolnir/records there, beside the plans

Looked up at: https://git-scm.com/docs/git-worktree

## A live holder gives up a lease by re-reading it, writing the release only if it names itself

issue 907: holder.py hand-over compares and sets under the record's lock, and tells the session to
stop its work in the tree

Looked up at:
https://raw.githubusercontent.com/kubernetes/client-go/master/tools/leaderelection/leaderelection.go

## State files are moved between directories under an exclusive lock

An flock on a fixed lock file, each entry re-checked under the lock, renamed within a filesystem and
copied then deleted across one. Issue 846: _record_store._adopt moving the records from the old
store into the git common directory

Looked up at: https://man7.org/linux/man-pages/man2/flock.2.html

## A log or trace library swallows its own failures and never throws into the program it instruments

issue 918: run_log.run changes no hook's or script's answer or exit status, whatever happens to the
log

Looked up at:
https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/error-handling.md

## A log is written from an allowlist of named fields, never by removing what is sensitive

issue 918: every name, result and reason in the run log comes from the shipped tree, and anything
else is `unnamed`; vendor guidance, not a standard

Looked up at:
https://docs.guidewire.com/security/secure-coding-guidance/logging-sensitive-information-PII/

## Dotted version numbers are compared part by part as numbers, the shorter padded with zeros

Applies to: ordering or placing version numbers, such as milestones named by a version

issue 995: a new milestone's place in the stated order is worked out this way when it is created, so
0.10.0 goes after 0.9.0

Looked up at: https://packaging.python.org/en/latest/specifications/version-specifiers/

## The start of an operation is recorded apart from its end, so one that was killed still shows

issue 918: a call's open file is written before it runs and removed with its record; that a missing
end means killed is an inference from the source

Looked up at: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/

## A tool that regenerates a configuration entry keeps a field a person added to it

Applies to: a command that rewrites entries in a configuration file people also edit

issue 987: install.py keeps a not_locally reason the project wrote on an entry it registers; every
other difference is still rewritten

Looked up at: https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/

## Shared code a standalone script needs is written into it when the script is generated

Applies to: generating a script that has to run without the modules it came from

issue 987: render writes the base derivation of _git_refs.py into the installed register and
documents checks, so that module stays the one source

Looked up at: https://esbuild.github.io/api/#bundle

## Where a change is asked to name its issue, one with none says so in a fixed written form

Applies to: a change with no issue behind it

issue 989: the merge question says `no issue is behind this change` in the place of the issue

Looked up at:
https://raw.githubusercontent.com/kubernetes/kubernetes/master/.github/PULL_REQUEST_TEMPLATE.md

## A statement that a requirement does not apply is held against the change's other facts

Applies to: a check that accepts a stated exemption

issue 989: the words are refused where the body or the branch of the change names an issue

Looked up at:
https://raw.githubusercontent.com/kubernetes-sigs/prow/main/pkg/plugins/releasenote/releasenote.go

## A very frequent event is kept as a count, a sum and a maximum, not one record each

issue 918: a hook that passes raises its count, total and longest time per session and issue

Looked up at: https://opentelemetry.io/docs/specs/otel/metrics/data-model/

## Log records are numbered in sequence, so a reader can say how many are missing

issue 918: the count kept beside each session's file also shows a loss at the end, which a number
alone cannot

Looked up at: https://www.kernel.org/doc/Documentation/ABI/testing/dev-kmsg

## A skill a person types is seen by a UserPromptExpansion hook, never by PreToolUse on Skill

issue 918: run_log.py note records a skill entered on both paths

Looked up at: https://code.claude.com/docs/en/hooks

## A leftover resource whose owner cannot be confirmed is kept and named, never deleted

issue 894: a line another tree's listing prints, or whose owner went unread, stays with its reason

Looked up at: https://kubernetes.io/docs/concepts/architecture/garbage-collection/

## An environment's persistent data is removed on teardown only where that is asked for explicitly

issue 894: nothing a stopped stack left is removed unless the project states resource_remove

Looked up at: https://docs.docker.com/reference/cli/docker/compose/down/

## A measurement's runs are fixed in advance, and it is not rerun until the result changes

Applies to: benchmark and performance measurements, repeated runs and reruns

issue 920: a performance target's command takes its own repeats and is run once; a later run is
shown beside the first and never replaces a miss. The page warns against rerunning until a change
appears; applying it to a failed check is our inference

Looked up at: https://pkg.go.dev/golang.org/x/perf/cmd/benchstat

## A noisy measurement is compared with a base measured in the same run on the same machine

Applies to: comparing a benchmark or performance figure before and after a change

issue 920: on a miss the same command runs at the merge base in the same pass. The two sides are not
interleaved, because the base is measured only after a miss

Looked up at: https://bencher.dev/docs/how-to/track-benchmarks/

## A performance budget has a level that only warns and a level that marks a noticeable harm

Applies to: performance budgets and limits, and whether a miss warns or blocks a merge

issue 920: on_miss is report or block for each target. That the second level blocks a merge is
implied by the page and not said

Looked up at: https://developer.mozilla.org/en-US/docs/Web/Performance/Guides/Performance_budgets

## A throwaway checkout of another commit is a detached git worktree, removed by git itself

Applies to: temporary git worktrees that hold another commit

issue 920: the base commit is measured in a temporary worktree removed in a finally by git worktree
remove, with --force since the run leaves it unclean, and pruned where its directory went another
way

Looked up at: https://git-scm.com/docs/git-worktree

## A resource already gone counts as deleted; one still there stays recorded for the next run

issue 894: the listing asked again judges a removal, and one still printed keeps the tree and claim

Looked up at: https://developer.hashicorp.com/terraform/plugin/framework/resources/delete

## Each acceptance criterion keeps an id and a row of its own, and one with no test says so there

Applies to: a document that maps acceptance criteria to the tests that show them

issue 867: the test plan is keyed by criterion id, and a criterion nothing can test keeps its entry
with a reason

Looked up at: https://reqlens.com/academy/requirements-traceability-matrix

## Beside a broader suite, a unit test is added only for logic that suite covers badly or at a cost

Applies to: choosing which unit tests to write beside an end-to-end suite

issue 867: with an end-to-end suite, a planned unit test states why its logic is critical

Looked up at: https://shoulditestthat.com/should-i-test/unit-tests-with-integration-tests/

## A rule picked from a list says what it applies to in specific terms, all a picker reads first

Applies to: entries, rules and skills a model picks from a list

a line read before the rest of the entry, as the Applies to line of a practice is, names its subject
and the terms it is asked about by; a general phrase gets the entry skipped or read for everything

Looked up at: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices

## A CI concurrency group names the workflow and the pull request, falling back to the run id

issue 848: so it never cancels another workflow's or another pull request's run; the group
install.py writes and check_host_checks.py compares, `${{ github.workflow }}-${{
github.event.pull_request.number || github.run_id }}`

Looked up at:
https://docs.github.com/en/actions/writing-workflows/choosing-what-your-workflow-does/control-the-concurrency-of-workflows-and-jobs

## A path filter applies only to push, pull_request and pull_request_target

issue 848: so an event started by no change carries none, and check_host_checks.py leaves a bare
workflow_dispatch out of the one-filter-per-event-block comparison

Looked up at:
https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions

## The old location keeps being read beside the new one, so data left there is never stranded

ledger.record_store lists each old store it has adopted from and keeps reading it (issue 850, bullet
8)

Looked up at: https://git-scm.com/docs/git-config

## A tool accepts a new configuration form before any configuration adopts it

Parallel change, the old form going last: change A lands the reader on issue 850 without closing it;
change B drops this repository's dir line and closes it

Looked up at: https://martinfowler.com/bliki/ParallelChange.html

## An unset value falls back to one absolute default, resolved at one point

Every path passed on is absolute: save_store is the single resolver the scripts and the roles read
through --facets context (issue 850)

Looked up at: https://specifications.freedesktop.org/basedir/latest/

## A question at the tool's option limit leaves its catch-all choice to the tool's free-text answer

issue 879: a question with more answers than the tool takes left *Take an item the person names* to
the free-text answer, and said so

Looked up at: https://code.claude.com/docs/en/agent-sdk/user-input

## A Claude Code Stop hook runs at the end of every turn, so a stop is never the session's end

issue 898: save_owed.py blocks on a landing already made or on work no item holds, never on an item
in work, since a turn may end only to wait for a background agent

Looked up at: https://code.claude.com/docs/en/hooks

## A person's approval of a high-impact action is enforced by the system that performs it

issue 854: port.py's create_item holds the quoted words to the transcript itself, rather than
trusting a flag the agent sets

Looked up at: https://genai.owasp.org/llmrisk/llm062025-excessive-agency/

## A prompt-submit event is no evidence a person typed: it also fires on turns nobody typed

issue 854: found_work.py reads the person's typed prompts from the transcript's own origin marking,
never from a UserPromptSubmit hook

Looked up at: https://code.claude.com/docs/en/hooks

## A confirming question asks one thing, in one positive sentence, and names what it is about

issue 896: the filing check's question names each title and the tracker and asks one thing; a typed
yes counts only straight after a reply that asked whether to file

Looked up at: https://learn.microsoft.com/en-us/windows/win32/uxguide/mess-confirm

## A confirmation whose wording leaves the person's aim in doubt is asked again, not acted on whole

issue 990: found_work.py asks again over a message that says nothing of filing or refuses it in
part. It departs where a message mentions filing and does not refuse it, which files when quoted:
the person ruled so on 2026-12-28, after being asked four times for one plain request

Looked up at: https://www.microsoft.com/en-us/haxtoolkit/guideline/scope-services-when-in-doubt/

## A refusal opens on what decided it, and then says how to fix it

issue 896: a refusal in found_work.py states the fault of the words first, then how they are
passed, then the item the work may belong to

Looked up at: https://spectrum.adobe.com/page/writing-for-errors/

## A question tool's completed result is no proof a person answered: a hook can supply the answer

issue 908: found_work.py counts a pick only where the harness's record marks the answer as the
person's, on its own exact question

Looked up at: https://code.claude.com/docs/en/hooks

## A person's approval covers the exact action it was shown for, and a changed field voids it

issue 990: a yes to the filing check's question admits the titles it lists on one tracker and no
other. It departs from the source, which wants each approval used once: this one lasts until the
person calls the filing off, which they accepted on the issue

Looked up at: https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html

## A confirming question's options say what each does, and none is marked as the default

issue 908: the filing check's question offers `File it` and `Do not file it`, neither recommended

Looked up at: https://www.nngroup.com/articles/confirmation-dialog/

## A holder just admitted on measured free capacity stays reserved until a reading can show it

issue 878: the .room reservation in enforce.py, compared with the moment a reading began and kept
for room_grace seconds after admission

Looked up at: https://koordinator.sh/docs/designs/load-aware-scheduling

## A check that could not determine its answer reports that as a result of its own, never yes or no

issue 878: a room answer is room, no room or not established, and the third is always reported with
why

Looked up at: https://nagios-plugins.org/doc/guidelines.html

## A project's command that may hang runs in a process group of its own, so all of it can be ended

issue 878: enforce.py runs the room command through _run_in_a_group, since a timeout in
subprocess.run ends the shell and not what it started

Looked up at: https://docs.python.org/3/library/subprocess.html

## A per-user directory shared by sessions sits at a fixed path and is checked before it is trusted

issue 877: the shared lease store under /tmp/mjolnir-<uid>, made 0700 and refused by lstat where it
is a symlink, another user's or open to others; TMPDIR is never read for it

Looked up at: https://raw.githubusercontent.com/tmux/tmux/master/tmux.c

## Each holder's stated limit is kept beside the holders, and a difference is named with both values

issue 877: the per-project statement of cap and waits in a shared store; where Consul refuses the
acquirer, the smallest stated cap holds here and is reported

Looked up at: https://raw.githubusercontent.com/hashicorp/consul/main/api/semaphore.go

## A lock file is written whole under another name, then linked to its final one

issue 877: enforce.py publishing a lease, since a reader deletes a lease file it cannot parse

Looked up at: https://man7.org/linux/man-pages/man2/link.2.html

## Each hold on a counted resource has an id of its own and is released only by that id

issue 936: enforce.py keys a subject: call place by the harness's id for the call, so one of two
identical commands ending leaves the other counted

Looked up at: https://redisson.pro/docs/data-and-services/locks-and-synchronizers/

## A refused Claude Code tool call fires no event after PreToolUse, but for an auto mode denial

issue 936: enforce.py gives back the place of a call refused before it ran by reading its answer in
the transcript, and at the end-of-turn sweep

Looked up at: https://code.claude.com/docs/en/hooks

## Of several processes removing one file, the one whose unlink succeeds has taken it

issue 936: enforce.py gives a handed place to the call that removes its file; that one call alone
succeeds is inferred from the atomicity POSIX states

Looked up at: https://pubs.opengroup.org/onlinepubs/9799919799/functions/V2_chap02.html

## A notice about an optional setting names what silences it, and a stated setting turns it off

issue 860: the once-per-session notice that no window threshold is stated names
context.window.absent_reason as the way to decline, and a declined project is told nothing

Looked up at: https://git-scm.com/docs/git-config#Documentation/git-config.txt-advice

## A save threshold sits below the size at which the harness compacts, or it is never crossed

issue 860: the suggested context.window.save_at of 200000 against a default compaction near 367K
tokens on a 1M model; a project on a 200k model answers lower

Looked up at: https://code.claude.com/docs/en/model-config.md

## A wait on remote state is bounded by time, and a transient failed read is retried inside it

issue 903: await_merge reads a change every 30 seconds inside one bound; five failed reads in a row
end it as failed, never as timed out

Looked up at:
https://raw.githubusercontent.com/googleapis/google-cloud-python/main/packages/google-api-core/google/api_core/future/polling.py

## A background wait ends itself before the two hours an unattended Claude Code session allows

issue 903: await_merge's bound is 6600 seconds, so its end is reported rather than cut off

Looked up at: https://code.claude.com/docs/en/tools-reference

## A full window never ends a turn: the harness compacts it inside the turn, and an idle one waits

issue 903: window.py told the session to have the person run /compact, and an item stood half done
until they wrote

Looked up at: https://code.claude.com/docs/en/context-window.md

## A Claude Code connector is denied by its exact display name in a deniedMcpServers entry

issue 862: the setting session_start.py proposes for one uncalled connector; an entry carries
exactly one of serverName, serverUrl or serverCommand

Looked up at: https://code.claude.com/docs/en/managed-mcp

## A linked worktree's local Claude Code settings are the main checkout's file

issue 862: the file the proposal names and setup writes; one left in the starting directory is still
read beside it

Looked up at: https://code.claude.com/docs/en/settings

## One person opts out of a plugin or all connectors in the local settings file

issue 862: enabledPlugins false and disableClaudeAiConnectors true, never proposed for a tracked
settings file

Looked up at: https://code.claude.com/docs/en/settings-reference.md

## A person's JSON file is changed through a temporary file beside it and an atomic replace

issue 862: session_start.py switch_off keeps the other keys, their order and the file's mode, and
refuses a symlink; the source states the primitives, not one whole procedure

Looked up at: https://docs.python.org/3/library/os.html

## An overridden requirement is recorded with a status of its own, never as satisfied

issue 873: a merge without the person's check is recorded as waived on human_verification, never
approved, so nothing later reads it as a check somebody made

Looked up at: https://gerrit-review.googlesource.com/Documentation/config-submit-requirements.html

## A bypass is reported as a third result beside pass and fail, naming who made it

issue 873: the change and the reply say that human_verification was not made and who waived it

Looked up at: https://docs.github.com/en/rest/repos/rule-suites

## Records that must stand together are one all-or-nothing write

issue 873: the check's record and the merge's go onto the change in one comment, so a write that
failed leaves neither

Looked up at: https://www.postgresql.org/docs/current/tutorial-transactions.html

## Token usage is counted once per message id, never summed over the records of one response

issue 859: session_figures.py groups a transcript's assistant records by message.id and reports no
output total, the per-step output count being a placeholder

Looked up at: https://code.claude.com/docs/en/agent-sdk/cost-tracking

## A before and after comparison measures both sides the same way, on samples nobody picked

issue 859: the review of the records takes both figures of a fix with one command, over every
session of each range, and says better or worse with no cause

Looked up at: https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-25

## Token counts are not comparable across tokenizers

issue 859: session_figures.py prints requests by model, and a reading says where the models of the
two ranges differ

Looked up at: https://platform.claude.com/docs/en/models/haiku-5-5/migration-guide

## An error message carries only the detail its audience needs, never the input that caused it

issue 859: session_figures.py prints fixed reasons and an exception's type name, never a
transcript's text or path

Looked up at: https://cwe.mitre.org/data/definitions/209.html

## A command that refuses names what stopped it and ends on the specific step that recovers

issue 895: the refusal of a second start names the held item, its branch and its tree and how to
resume it, and an unread state is said as unread

Looked up at: https://primer.style/accessibility/foundations/cli-accessibility/

## A session transcript's format is internal and changes, so an unknown shape is unread

issue 859: session_figures.py names such a transcript unread, prints the harness versions, and
counts a request a branched session copied once

Looked up at: https://code.claude.com/docs/en/sessions

## A pooled ratio and a per-session one differ, so which one is judged is stated in advance

issue 859: session_figures.py prints both under names of their own, and a comparison names the one
it uses

Looked up at: https://alexdeng.github.io/public/files/kdd2018-dm.pdf

## Several processes appending to one regular file take a lock, never O_APPEND alone

issue 864: stop_log.py appends under a bounded flock, and a lock not taken drops the record rather
than delaying the hook

Looked up at: https://pubs.opengroup.org/onlinepubs/9799919799/functions/write.html

## A check's results are marked by their readers, and one that stays mostly unhelpful is changed

issue 864: each Stop hand-back is judged right or wrong by whoever reads the reply; the source's bar
is under one in ten, this design acts at more than half and prints the rate

Looked up at: https://abseil.io/resources/swe-book/html/ch20.html

## A freeze over a limit names the class of change it still admits, and ends when the value recovers

issue 857: a start refused over a rules file's ceiling names the split, taken with its own flag, and
the next start after it lands is admitted

Looked up at: https://sre.google/workbook/error-budget-policy/

## Reads that do not depend on each other are named together and asked for in one request

issue 863: a reference known to apply is read in the same request as the command the role already
runs

Looked up at:
https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices

## Two versions of an agent instruction are compared over several runs of each, never one

issue 863: five headless runs for each case and arm, both arms measured the same way

Looked up at: https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents

## A run's cost is read from the totals that count its subagents, never from the top loop's usage

issue 919: a trial's tokens and price are the totals over the session and its agents; a resumed
session's totals are cumulative, so a shared prefix is subtracted

Looked up at: https://code.claude.com/docs/en/agent-sdk/cost-tracking

## A replay of a landed change runs in a one-commit repository with no network, the fix unreachable

issue 919: each trial clone holds the base commit's tree alone, a local remote, and the plugin of
that same base commit

Looked up at: https://cursor.com/blog/reward-hacking-coding-benchmarks

## A judge comparing two variants is not told which one it reads

issue 919: the critic reads each end state under a random name, matched to its arm once every count
is written

Looked up at:
https://claude.com/blog/improving-skill-creator-test-measure-and-refine-agent-skills

## A compaction brings back only a skill's first 5,000 tokens, so long text stays out of its body

issue 863: finish and review keep their long references as files read with step 1's command, and
each of the four bodies says near its top to read it again after a compaction

Looked up at: https://code.claude.com/docs/en/skills

## A document form with readers grows by an optional field before a new listed value

issue 888: a built-check finding marks a bullet read only after landing with read_on; its three
verdicts stay

Looked up at: https://google.aip.dev/180

## A changelog entry lists the changes its readers notice, never a copy of the commit log

the entry each version gets in CHANGELOG.md; several commits behind one change are one line, and a
change only this repository meets is left out

Looked up at: https://keepachangelog.com/en/1.1.0/

## A large release opens on what an upgrade needs, and groups the rest of its changes

a changelog entry too long to read in one pass; this repository groups by the part of the loop, not
by kind of change

Looked up at:
https://raw.githubusercontent.com/kubernetes/kubernetes/master/CHANGELOG/CHANGELOG-1.33.md

## A Trello card update may carry its values in a JSON request body instead of the query string

Applies to: writes to a Trello card

the card description is sent in the request body, since a long one would not travel safely in the
URL

Looked up at: https://developer.atlassian.com/cloud/trello/rest/api-group-cards/

## User documentation is changed in the same change as the code that makes it wrong

Applies to: user documentation describing behaviour a code change alters

The implementing role corrects the listed or found documents on the branch before the pull request
opens, and the reviewer checks them again (#954)

Looked up at: https://google.github.io/styleguide/docguide/best_practices.html

## A Trello card description holds up to 16384 characters

Applies to: writes to a Trello card

write_body refuses a longer body before any call

Looked up at: https://developer.atlassian.com/cloud/trello/guides/rest-api/object-definitions/

## Where no conditional write exists, read just before replacing a whole field and keep one writer

Applies to: replacing a whole field over an API with no conditional write

write_body compares the tracker's body with the one the session read immediately before writing, and
only the session holding the item writes corrections

Looked up at: https://developers.capacities.io/api/overview/concurrency

## A test repair never changes what the test expects; a changed expectation needs a person

Applies to: editing an end-to-end scenario that fails after a code change

a repair may change how a step finds its target; a stated one passes the gate and is listed with its
difference, and the review reports one that changed a step or an expected result

Looked up at: https://testdino.com/blog/self-healing-tests-playwright

## After a requirement changes, only the tests of the changed behaviour are taken again

Applies to: tests tied to a corrected acceptance criterion

only the corrected criterion's lines and scenarios are put to the person again; the others stand

Looked up at: https://reqlens.com/academy/requirements-change-impact-analysis

## Many edits of GitHub texts are made one at a time, at least one second apart

Applies to: bulk edits through the GitHub API

public_texts.py apply writes one text, waits a second, and goes on from where it stopped

Looked up at:
https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api

## Content-creating requests to GitHub stay under 80 a minute and 500 an hour

Applies to: bulk writes through the GitHub API

public_texts.py apply counts its writes of the last minute and hour before each one

Looked up at: https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api

## In an import check, an exception that matches nothing any more is an error

Applies to: a check over an import graph that states exceptions

issue 965: The list of files still in the loop is red when a listed file has left it

Looked up at: https://import-linter.readthedocs.io/en/stable/get_started/configure/

## A test case is self-contained and can be run alone or in any combination with others

Applies to: splitting a test suite or sharing its fixtures

issue 965: Each part of a split self-test passes alone and in reverse order

Looked up at: https://docs.python.org/3/library/unittest.html

## Test data that is expensive to create is created once for the whole session

Applies to: test data used by many cases, such as a git repository

issue 965: One prepared repository is copied for the cases of claim.py and prune.py

Looked up at: https://docs.pytest.org/en/stable/how-to/tmp_path.html

## A circular import is removed by moving the shared code down, never by an import inside a function

Applies to: two Python modules that import each other

issue 965: shared code moves to lower modules; the import check counts an import inside a function
as an edge

Looked up at: https://docs.python.org/3/faq/programming.html

## A GitHub Actions step that must run after an earlier failure uses !cancelled(), never always()

Applies to: several checks as steps of one GitHub Actions job

issue 1002: each check of a shared job runs under !cancelled() and only where the last setup step
succeeded

Looked up at: https://docs.github.com/en/actions/reference/workflows-and-actions/expressions

## A cancelled GitHub run is told from one over its time limit by more than its conclusion

Applies to: reading how a GitHub Actions run or job ended

issue 1041: both conclude `cancelled`, so the step's start time and the job's annotations are read
beside the word, and what cannot be read leaves the run failed

Looked up at: https://docs.github.com/en/rest/actions/workflow-jobs

## A Claude Code hook that wakes an idle session exits 2 and states its own timeout

Applies to: a hook that watches something after a turn has ended

issue 1041: `asyncRewake` runs the hook in the background and exit 2 brings the session back with
its standard error; the default timeout is shorter than such a watch, so the hook states its own

Looked up at: https://code.claude.com/docs/en/hooks

## A cancel GitHub answers with 409 is read back before it is reported

Applies to: cancelling a GitHub Actions run

issue 1041: 202 means asked for; on any other answer the run is read, and it is reported as ended or
as still going

Looked up at: https://docs.github.com/en/rest/actions/workflow-runs

## A skipped GitHub Actions job reports success, so a reader that needs a pass reads the skip itself

Applies to: reading GitHub job and check results before a merge or a release

issue 1002: the wait, automatic merge and the release read a skipped check as not run

Looked up at:
https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-jobs-with-conditions

## A step whose result is read never carries continue-on-error: its conclusion reads success

Applies to: steps of a GitHub Actions job whose own result is read

issue 1002: check_host_checks.py refuses a stated step with continue-on-error

Looked up at: https://docs.github.com/en/actions/reference/workflows-and-actions/contexts

## A smoke test after a deploy checks only that the product is up, and changes nothing on the target

Applies to: a test run against a target right after a deploy

issue 1045: the smoke test a project states for each deploy target, a live one included

Looked up at: https://beyond.minimumcd.org/docs/foundations/testing-fundamentals/test-types/smoke/

## A release that looks bad right after a deploy is not taken to be at fault without evidence

Applies to: telling a failure of the release from a failure of the environment

issue 1045: where the cause of a failed start cannot be told, the person is asked which it is

Looked up at: https://sre.google/workbook/canarying-releases/
