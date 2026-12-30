# What the roles write, and who reads it

An artifact is anything a role or one of its scripts writes for later: a file in one of the stores,
a section of a pull request, a comment, a memory entry, a report somebody asked for. The code, the
tests and the documents an item changes are its product and are not listed here.

An artifact is worth writing where one of these holds:

- a role, a script, a hook or a check reads it;
- a merge, a review or a resumed session is held to it;
- a person asked for it.

One read only in part is cut to that part. One nobody reads carries a decision in the last column:
dropped, made smaller, or kept with the reason. A new artifact gets its row in the change that adds
it. Sizes are not here, since a size in a document goes stale; `session_figures.py` and the stores
themselves answer that when it is asked.

Which directory each store resolves to is stated in
[schema § 11](../plugins/mjolnir/config/schema/14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe).
In the tables, `records/` stands for the record store, `mjolnir/records` in the clone's git
directory. What `tools/check_artifacts.py` holds this document to, and what it cannot, is in
[the checks' own document](single-source-of-truth/16-the-artifacts-against-the-scripts-that.md#the-artifacts-against-the-scripts-that-write-them).

## The artifacts

| Artifact | Where | Written by | Read by | When | Decision |
|---|---|---|---|---|---|
| Save artifact | `mjolnir/artifacts`, or the directory the project states | `save.py`, for the save and finish roles | the load role through `save.py check`; `save_owed.py`; `compaction.py` | at a landing, before a compaction, at the end of a session with no item, when a person asks | |
| Compaction snapshot | the same store | `compaction.py` | the load role | before a compaction where no fresh save exists | |
| Stated plan for the next session | `mjolnir/plans` | `save.py`, for the save role | `plan_first.py`; `load.py` | when a person states, confirms or retires one | Kept because a person states it, and a start only reads it |
| Load report | `mjolnir/loads` | `load.py`, and the load role for its verdicts | nobody | at each load | Made smaller: the carrier keeps the detail once and the role writes a line or two for each reading. Kept because a person may ask what a load read |
| Research plan and its binding | `records/research` | `research.py`, for the planner | `research.py` | design stage | |
| Research | `records/research` | `research.py`, for the planner | the implement role; a fresh planner after an answered question; `built.py` | design stage | |
| Implementation plan | `records/research` | `research.py`, for the planner, and for the implement role when a step changes | the implement role; `approach.py`; the review role and its critic | design stage | |
| Item's criteria | `records/research` | `research.py condition`, for the implement role | the planner; `research.py`, which holds the test plan to them | design stage, before the planner is sent | |
| Test plan | `records/research` | `research.py`, for the planner | the implement role; the review role and its critic; `research.py`; `ledger.py`, `ties.py` and `proof.py` | design stage, last | |
| Record of the planned scenarios | `records/research` | `research.py scenarios`, for the implement role | `research.py read`; the review role | before the first edit of anything but a scenario | |
| Readings of how much a change can break | `records/research` | `levels.py radius`, for the implement and review roles; `scenarios.py run`, for the finish and review roles; both write through `radius.py` | `levels.py`, which sets a level by the largest one; `scenarios.py`, which runs more scenarios for a larger one; the review role | design stage, before the end-to-end scenarios run, and each push of a review, where the project reads it | |
| What stands of the test plan and the scenarios, with each answer and repair | `records/research`, the texts under `texts` | `research.py`, for the planner and the implement role | `research.py`; `open_change.py`; the review role and its critic | when the test plan is kept, when the scenarios are recorded, and at each answer or repair | |
| Rejected-set record | `records/research` | `research.py` | `research.py`; the review role | a deeper round | |
| Corrections to an item's own text | `records/research` | `research.py`, for the planner and the implement role | `research.py corrections`; the implement role; the planner | design stage, where the research found the text wrong | |
| Choices a role took without asking | `records/research` | `research.py`, for the planner, the implement and review roles, and the finish role with the person's answer | `research.py choices`; the review role; `qa.py`; `merge_policy.py`; `land.py`; the finish role | a design choice that is easy to undo | |
| Draft of a document | `records/research`, under `drafts` | `research.py`, for the planner | the script that keeps the document | before each keep | Dropped once its document is kept, and every one left once the test plan is |
| Practice note | `records/practices` | `practices.py`, for the planner | `research.py`; the review role and its critic | design stage | |
| Hand-back report of an agent | `records/handbacks` | `handback.py`; `critic.py reproduce`, which adds the run of each probe | the role that sent the agent; `critic.py`; `research.py`; `merge_policy.py` | when an agent ends | |
| Record that a critic ran | `records/critics` | `merge_policy.py` | `merge_policy.py` | when a critic ends | |
| Criteria ledger | `records/ledger` | `ledger.py`; `qa.py take`, where its passing reading ran a criterion's own test or check | the implement, review and accept roles; `qa.py`; `ties.py`; `verify.py`; `orchestrate.py`; `release_runs.py`; `merge_policy.py`; `check_reply_defers_nothing.py` | where the project keeps a contract per item | |
| Evidence bundle | `records/qa` | `qa.py` | `qa.py`; `merge_policy.py`; `verify.py`; `orchestrate.py` | review | |
| Ties of criteria to tests | `records/ties` | `ties.py` | `ties.py`; `qa.py`; `release_runs.py` | with the ledger | |
| Full test suite of a release, at the commit it releases | `records/releases` | `release_runs.py` | `release.py`; the deploy role | cutting a release | |
| Announcement of a release: its captured entry and images, the texts asked about, and the approval | `records/announcements`, one directory for each version | `announce.py`, for the release role | `announce.py`; `named_work.py`, which lets the composed question through | after the tag, where the project announces a release; a new capture of a version clears the one before it | |
| Contract and QA of a grouping | `records/milestone` | `milestone.py` | `milestone.py`; `qa_batch.py`; the filing and start roles | a grouping run as a set | |
| Log of what the `Stop` hooks handed back | `records/stops` | `_hand_back_store.py`, called by `stop_log.py`, `check_reply_defers_nothing.py`, `save_owed.py` and `window.py` | `stop_log.py read` and `judge`; `retro.py`, which also judges the ones it samples | each hand-back | |
| Newest commit of a base, and whether a branch in conflict had landed | `mjolnir/base` in the clone's git directory | `_base_conflict.py`, for the commands that end on a conflict | `_base_conflict.py` | while such a command runs, every 30 seconds | Kept so that sessions of one clone share a reading of the remote. Dropped after a day |
| Run log | `records/runs` | `run_log.py`, which every shipped script ends in and the hooks call | `run_log.py show`, for a person or a session that asks how an item went; `retro.py`, through `_retro_readings.py`, for the start role | each skill, hook, script and agent call | |
| Deploy figures as they were read | `records/figures` | `figures.py`, for the deploy role | `retro.py`, for the start role | each reading of a deploy's figures | |
| Run of a check and fix of a deploy: its rounds, readings, defects, fixes and umbrella item | `records/deploy-checks`, one file for each run | `deploy_check.py`, through `_deploy_checks.py`, for the check-and-fix-deploy role; `port.py`, which adds the umbrella item it created | `deploy_check.py`; `found_work.py`, which admits that one item | each step of a round | |
| What the review of Mjolnir's records keeps: when it last ran, the figures it compares with, the sample, each answer and the findings kept for Mjolnir | `records/retro` | `retro.py`, for the start role | `retro.py`; the critic, which reads the sample; the person, through `retro.py findings --mjolnir` | when a review is due at a start | Kept in the clone and sent nowhere |
| Records of a deploy and of a live data step | the run record store | `deploy_run.py`; `live_data.py` | the same script on its next call | a deploy | |
| Pull request: summary | the pull request | the finish role | the person at the merge ask; the review role and its critic | opening the change | |
| Pull request: the change's own plan | the pull request | the finish role, ticked by the review role | the review role; `enforce.py` | opening the change, review | |
| Pull request: open items | the pull request | the finish role | `enforce.py`; the `Nothing deferred` run | opening the change | |
| Pull request: evidence, and the choices taken without asking | the pull request | `qa.py render` | `qa.py ask`; `open_change.py`; `qa_batch.py` | opening the change, review | |
| Recorded answers | comments on the pull request | `enforce.py`, for the review and finish roles; `merge_ahead.py`, for a merge approved in advance | `enforce.py`, as the merge guard | review, merge ask | |
| Findings and answers on a review thread | threads on the pull request | the review role | the review role on its next pass; the person; the `Nothing deferred` run | review | |
| Result of a try-it check | a comment on the pull request | `try_it.py`, for the review role | the merge guard; the merge ask | review | |
| Record of a pass | the pull request, or the item where none is open | the role that ran the pass | nobody | a pass that left something out of its reply | Kept: what a role owes is moved out of the reply and never dropped, by [schema § 8](../plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#what-a-reply-says-below-the-opening-and-where-the-rest-goes). A pass that left nothing out writes none |
| Results of the checks run before a push | `records/checks` | `local_checks.py run`, for the finish, review, save and release roles | `local_checks.py`, whose `figures` counts the passes by radius; `enforce.py`, as the guard on a push and on a repeated check; `proof.py` | between a commit and its push, where the project runs its checks there | |
| What each passed check opened, for its reuse | `records/checks` | `_reuse.py`, for `local_checks.py run`, from what `_reads.py` records in the check's own Python | `_reuse.py` | after a check that passed, where a change runs only some checks | Kept: a later pass matches the files against it. Paths and digests, held in the clone for 30 days |
| Checks found red on the base | `records/checks` | `base_runs.py`, for the start and finish roles | `local_checks.py figures`, for the person counting what a selection missed | when a red one is first read, where a change runs only some checks | Kept: how often a selection missed a break is counted from it. One line for each commit and check |
| A branch's local test runs | `records/tests` | `local_tests.py run`, for the finish and review roles, and for the implement role as it works | `local_tests.py read`, for a session asking whether the last run still holds for the tree; `proof.py` | after the commit and before the push | |
| An item's end-to-end scenario runs | `records/scenarios` | `scenarios.py run`, for the finish and review roles; its suite is `_scenarios_suite.py` | `scenarios.py read`, for the review role; `ties.py`, which `qa.py` and `merge_policy.py` read them through; `proof.py` | before the change is opened, and after a fix that moved the commit | |
| Reading of the documents that describe the product, and the review's own | `records/product-documents` | `product_documents.py keep`, for the implement role, and for the finish and review roles where a file changed since; `product_documents.py review`, for the review role, and for the finish role where a project maps none; its suite is `_product_documents_suite.py` | `product_documents.py`; `open_change.py`; `qa.py`, for the merge ask, the merge offer and `merge_policy.py`; the review role and the critic it briefs | before the hand-over, at the review, and after a fix that changed what was read | |
| Faults of Mjolnir's met in another project, as fixed fields | `mjolnir/leads` in the harness's own settings directory, outside every repository | `retro.py`, for the start role, and `leads.py note` and `leads.py draft`, for the filing role | `leads.py` and `retro.py` in Mjolnir's own repository; `boundary.py`, `port.py`, `open_change.py`, `land.py` and `enforce.py`, which refuse a text carrying one of their figures; the person, through `leads.py figures` | a review in another project, or a request there to file a Mjolnir bug | Kept on the machine for six months and sent nowhere |
| Whole issues about Mjolnir drafted in another project's session | `mjolnir/leads/drafts` in the same directory, one file for each lead | `leads.py draft`, for the filing role; `port.py`, which marks the one it filed | `leads.py`, which holds a create to the text the person agreed to; `port.py`; `boundary.py`, which refuses a text naming what a draft held back; `named_work.py`; `retro.py`, for the start role in Mjolnir's own repository; the person, through `leads.py figures` | a request in another project to file a Mjolnir bug | Kept on the machine for six months. Leaves it only as the issue the person said yes to |
| What was reproduced, offered, filed or declined of those, and which session has a draft | `records/retro` | `leads.py` and `retro.py`, for the start role | the same two | when a lead is worked on | |
| The published texts as last read, the rewordings proposed, the person's yes and what was written | `records/public-texts` | `tools/public_texts.py` | the same script; the person | when published texts are searched or reworded | Kept in the clone and sent nowhere |
| Runs of the performance targets | `records/performance` | `performance.py measure`, for the finish role | `performance.py`; `merge_policy.py`; `retro.py` | before the merge ask, where the project states a target | |
| Performance verdict | a comment on the pull request | the finish role, from `performance.py comment` | `enforce.py`, as the merge guard; the person at the merge ask | the same | |
| Held criteria and their readings | comments on the item | `held.py`; `deploy_check.py`, through it | `held.py`; `port.py`; the start and accept roles | before a change that cannot answer them, and when they are read | |
| Rounds, defects reported between them, fixes, answers at the limit and the end of a check and fix of a deploy | comments on the umbrella item, all marked but the reports | `deploy_check.py`, for the check-and-fix-deploy role | `deploy_check.py`, which counts the rounds from them; the person | a round closed with defects, a report between two rounds, a merged fix, the limit, the end | |
| The note that a deployed item failed and where it is fixed | a comment on each failed item | `deploy_check.py`, for the check-and-fix-deploy role | the person | after such a round | |
| The note that an item closed with a later figure unread | a comment on the item | `held.py close`, for the start role | the person | when a start finds the item's change merged and only such a figure left | |
| Approach ask, batch QA and acceptance records | comments | `approach.py`; `qa_batch.py`; `verify.py` | the same scripts; the person | at that step | |
| Answer to a change of the test plan or a scenario | a comment on the item | `research.py answer-change`, for the implement and review roles | `research.py`; `open_change.py`; the person | when a kept line or a written scenario has to change | |
| Work item, with the questions it was filed with | the tracker | the filing role | every role that takes the item; the gate role | filing, and again on the answers | |
| Correction written on the item | the item's body, a dated section of it, or a comment | `research.py write-corrections`, for the implement role | every role that takes the item; the person | design stage, once each open correction is answered | |
| Source of a duplicate | a comment on the item it was folded into | the filing role | the roles that take the item, through `port.py --invoke read_comments` | a request that repeats an item | |
| Verdict of a failed gate | a comment on the item | the gate role | whoever repairs the item; the gate role, which replaces it on its next run | an item sent back | |
| Person's go for a move of the item | a comment on the item | the finish and accept roles | `port.py`, as the move's `--approval` | a move that is the person's | |
| Answer to an item that needs no change | a comment on the item | the finish role | the critic; the person | closing such an item | |
| Memory entry | the project's memory store | `save.py`, or the harness's own store | the load role; the harness at a session's start | a save | |
| Practices record | the file the project names | `practices.py`, for the implement and review roles | `practices.py`; the planner; the review role | a looked-up practice, or a person's correction or stated preference | |
| Ordering baseline | the directory the project names | `close_out.py` | `close_out.py` on its next pass | close-out | |
| Day log | where the project sends it | `day_log.py`, for the day-report role | the person who asked; `hours_breakdown.py`; `billing.py` | the end of a day | |
| Session summary, billing report, hours breakdown | the reply, or where the project sends it | the role of that name | the person who asked | when asked | |

## Scripts that reach a store and write no artifact

| Script | What it does there |
|---|---|
| `config.py` | resolves where the stores are |
| `_record_store.py` | resolves where every record of an item is kept, and moves the records an older version left elsewhere |
| `_evidence_inputs.py` | keeps the lock that lets one observed run at a time go on in a tree: the state of a process, not a text |
| `_research_store.py` | resolves an item's directory of research documents for `research.py`, `approach.py`, `practices.py` and `levels.py`, and drops a planner's draft |
| `release_suites.py` | takes a release's suites for `release_runs.py`, which keeps the record |
| `_config_suite.py` | asserts where each store resolves, over planted configurations |
| `_log_store.py` | resolves where the run log is kept, for `run_log.py` and what prints it |
| `holder.py` | keeps which session holds a claim, and which item the claim is on or that it has none: the state of a process, not a text |
| `conflict_watch.py` | keeps when a session's branches were last read for a conflict, which ones it was told of and which watch is the newest: the state of a process, not a text |
| `_conflict_watch_suite.py` | asserts that state, in planted repositories |
| `c18.py` | reads that a stopped critic left no report, in a planted repository |
| `_holder_suite.py` | runs the writers of the item stores under a planted holder, in a planted repository |
| `session_start.py` | sweeps what a finished session left, and reads the holder's state |
| `_evidence_suite.py` | keeps ledgers and evidence bundles whose inputs are observed, in planted repositories |
| `_ledger_suite.py` | keeps ledgers and asserts where every record is kept, in planted repositories |
| `_ties_suite.py` | keeps ties and their runs, in a planted repository |
| `_qa_suite.py` | keeps evidence bundles, and asks over them, in planted repositories |
| `_research_suite.py` | keeps research documents and drafts, in a planted repository |
| `_test_plan_suite.py` | keeps a test plan and reads it back, in a planted repository |
| `_choices_suite.py` | keeps choices a role took without asking and reads them back, in a planted repository |
| `_performance_suite.py` | measures and keeps planted figures, in a planted repository |
| `_frozen_suite.py` | runs the commands that read a kept test plan and record an answer to a change of it, in planted repositories |
| `_release_runs_suite.py` | keeps and reads release records in planted repositories, never the project's own |
| `_run_log_suite.py` | asserts where the run log is kept, in a planted repository |
| `_retro_suite.py` | runs whole reviews, in planted repositories |
| `_leads_suite.py` | plants leads and figures, in planted repositories and a planted settings directory |
| `test_plan.py` | reads the kept test plan for `ledger.py`, `ties.py` and `research.py`, which writes it |
| `choices.py` | keeps and reads the choices a role took without asking, for `research.py`, `qa.py`, `approach.py`, `merge_policy.py` and `land.py` |
| `frozen.py` | holds what stands of the test plan for `research.py`, which writes it, and `open_change.py` |
| `open_change.py` | reads what stands of the test plan, and the reading of the documents that describe the product, before it opens a change |
| `proof.py` | reads the test plan and the three records of test results for `open_change.py`, `qa.py`, `merge_offer.py` and `merge_policy.py`, and writes none |
| `_open_change_suite.py` | opens planted changes over a kept test plan and a kept reading of the documents, in planted repositories |
| `_merge_policy_suite.py` | keeps ledgers and evidence and has the policy read them, in planted repositories |
| `_save_suite.py` | keeps saves, plans and memory entries, in planted repositories |
| `_proof_suite.py` | asserts what `proof.py` answers, in a planted repository |
| `_selection.py` | reads the kept readings of how much an item's change can break, for `local_checks.py`, `local_tests.py` and `proof.py`, and writes none |
| `_selection_suite.py` | keeps such readings and results of checks, in planted repositories |
| `base_runs.py` | reads the newest runs on the base for the start role, `qa.py` and `land.py`, and writes the row above |
| `_qa_dormant.py` | answers `qa.py` and `merge_policy.py` over the dormant findings a kept QA pass holds, and writes none |
| `_qa_dormant_suite.py` | keeps evidence and QA passes, in planted repositories |
| `configure.py` | names the store in the questions setup puts |
