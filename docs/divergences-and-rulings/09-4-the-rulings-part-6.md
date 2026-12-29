## 4. The rulings, part 6

### 81. Whether a change at a size ceiling may ask for a raise

Each ruling from this one on is a `###` unit of its own, carrying the header of
[the table of rulings 73 to 80](08-4-the-rulings-73-to-80.md#4-the-rulings-73-to-80) over one row,
so that no table grows past its recommended size.

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 81 | Whether a change at a size ceiling may ask for a raise | **No raise is asked for, because a ceiling refuses nothing, by (92).** A change that grows a file past its ceiling is reported with the size and the ceiling, and no instruction is cut to bring it back under | [schema § 38 → A document's size](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#a-documents-size-held-against-a-budget-the-configuration-states) |

### 82. An item the person writes by hand

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 82 | An item the person writes by hand: whether the starting role can enter it | **Yes: `carrier_routes` carries the one value the toolkit ships, `kind: person`, naming no carrier.** With no such value the start could neither enter the item nor hand it to a carrier, and it would have to be gated out and claimed by hand. It is not a key or a mode of its own, and it is the one exception to § 7's *the toolkit ships no such carrier*; § 36 is not reached, since a route sets which carrier a leg the loop already has is entered through. The start gates and claims such an item as any other and ends on the person's working brief. The person does the work and enters the finishing role, which writes no commit of its own and asks the person to commit what is uncommitted. The reviewing leg records findings and fixes none, and a return goes to the person | [schema § 7 → An item routed to the person](../../plugins/mjolnir/config/schema/10-s7-carrier.md#an-item-routed-to-the-person) |

### 83. Which way history moves between an item branch and its base

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 83 | Which way the base is taken by a change whose base moved | **The base is merged into an item branch and pushed, and no merge commit reaches a held branch.** A rebase of a pushed branch needs a force push, which the harness refuses and a person then has to run by hand. A change lands by the host's merge under `host.landing.method`, and a held branch takes its own remote by a fast-forward. `merge_commit` is not refused, since a project may state it: the host's merge of a change is then the one merge commit admitted. A guard holds both rules at the call, over an approval and over a prompt alike | [schema § 2 → Which way history moves](../../plugins/mjolnir/config/schema/05-s2-code-host.md#which-way-history-moves-between-an-item-branch-and-its-base), [schema § 7 → held at the call](../../plugins/mjolnir/config/schema/10-s7-carrier.md#which-way-a-branchs-history-moves-held-at-the-call) |

### 84. How a project states a status workflow that differs by item type

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 84 | How a project states a status workflow that differs by item type, and who makes a move a person writes | **A per-type override of `statuses` under the type facet, and an `orderer` status moved by the procedure on the person's recorded go.** The override is `work_item.type.statuses_by_type`. A type class on a status's `writers` is declined, because it cannot state a status absent from one type's workflow: a Jira issue type may have no merged or published state. It sits under the type facet because every configuration must carry exactly the top-level keys the surface declares. A move the person writes is made, rather than only reported, once their go is recorded, and a status written `never` still refuses every write | [schema § 4 → A status workflow that differs by item type](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#a-status-workflow-that-differs-by-item-type) |

### 85. What holds a role to handing a step it cannot take before a person's check

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 85 | What holds a role to handing over a step it cannot take before a person's check | **The running change is put back before any check a person answers, and a step the session is refused is put on its own first, held by a sweep over the shipped text.** Without it, a finishing pass whose own tests stop the running stack can ask the person to start it inside the `human_verification` question, and then has to put the check again. The enforcement carrier reddens a shipped sentence that folds a setup step into such a check's question. ⚠️ It does not hold a question composed at run time. A runtime question hook is declined: both match wording, but the hook's false match would refuse a live question the person is waiting on, while the sweep's reddens a change before it merges | [schema § 53 → The running change as the role found it](../../plugins/mjolnir/config/schema/56-s53-the-running-change-a-persons.md#the-running-change-as-the-role-found-it-and-a-step-it-cannot-take) |

### 86. An item created by hand, outside the filing role

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 86 | Whether an item may be created by hand, outside the filing role | **No: a tracker create a session writes by hand is refused at the call, and the refusal names the filing role.** An item filed by a plain `gh issue create` gets no grouping, and nobody is told. The same guard as the merge holds it, at every command position: the clients' create subcommands, the host's raw arm and any client posting to a create endpoint. The filing role's own create needs no allowance, since the port makes its client call in its own process (narrowed by (94): the port itself refuses work found under an item). An address is a create only where the call states a write, because reading an issue collection is a call roles make often. ⚠️ A create through an MCP tracker tool is not reached, the guard's matcher being the shell | [schema § 7 → An item created by hand](../../plugins/mjolnir/config/schema/10-s7-carrier.md#an-item-created-by-hand-outside-the-filing-role-held-at-the-call) |

### 87. A merge made by hand, outside the finishing role

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 87 | Whether a change may be merged by hand, outside the finishing role | **No: a change lands through the finishing role's own command, `land.py`, and every other merge route is refused at the call over any record.** A bare `gh pr merge` from the shared checkout, allowed on the person's recorded answers, would leave the item's tree, branch and move behind until the person asked. This extends (17) and (61) in (86)'s shape: no hook can tell the role, so the call is what is held, and the command makes the client call in its own process. The command is held to the record, the done checks, the direction rule and the override; a merge by hand is refused before any record is read, so `prompt` never puts it and `person_on_host` keeps its own refusal. A local landing and a change carrying no item each have a stated form of the same command. ⚠️ A program planted under the command's file name is not reached | [schema § 7 → A merge made outside the finishing role's command](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-merge-made-outside-the-finishing-roles-command-held-at-the-call) |

### 88. A version on a release branch while the next lands on the default

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 88 | How one version is worked on its release branch while the next is worked on the default | **A grouping states `ref_absent: default`, and whether a value has a branch is read from the remote.** A `ref_prefix` alone composes a branch for every value of its grouping and refuses a value whose branch is absent, so the two versions could not both be worked. An explicit list of branched values is declined: it is a second record of the remote's fact, and could send a branched version's work to the default unseen. `git ls-remote`'s exit status keeps an absent head apart from an unreadable remote, so only the first takes the default and § 10's refusal holds for the second. Where the key is not stated it is `refuse`. A finishing role whose claim was cut from a base the derivation does not answer stops naming both | [schema § 10 → The claim on a work item](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#the-claim-on-a-work-item), [schema § 4.8](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into) |

### 89. A version's branch created, cut from and its fixes brought back

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 89 | Who creates a version's branch, cuts a release on it and carries its fixes back to the default | **The release role owns the branch's life through a carrier of its own, `release_branch.py`, and the start stops on an earlier version with no branch.** Without that stop, a later version started while an earlier one has no branch puts both on the default unseen. `release.py` keeps its boundary, files and nothing else. `release_branch.py`'s is one push and the bring-back's commits. The push creates the ref under the claim's create-only lease, so an existing branch is refused rather than fast-forwarded. The commits are `cherry-pick -x` picks on a branch cut from the default, landed through the finishing role, the rebase shape § 2 admits. No tag, no merge, no force and no deletion are in it. The carried set reads the `-x` lines and whether a commit's patch applies in reverse as well as `git cherry`, because a squash landing defeats patch equivalence for several picks and may rewrite their messages. A version write is never carried. The default's next development version comes from the development step's branched mode, since the plain step refuses files already carrying one; on the version's branch the step moves by a patch | [schema § 34 → A version kept on a branch of its own](../../plugins/mjolnir/config/schema/37-s34-the-files-that-carry-a-version-and-what.md#a-version-kept-on-a-branch-of-its-own-and-its-fixes-brought-back), [schema § 10 → An earlier version with no branch](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#an-earlier-version-with-no-branch-and-the-start-it-stops) |

### 90. A session's window held to the threshold a project states

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 90 | Whether a session's window is held to a threshold | **Yes: `context.window.save_at` in a project's configuration, read by a hook after every tool call and at every stop, and the hook carrying no number.** A hook can read the window as it fills, because every transcript record carries its request's usage, and without the reading a session runs long with nobody told. A number hardcoded in a check is refused, so it lives in the configuration only. The key's absence is a decision: setup asks for it with a suggested value and refuses to write without an answer, `context.window.absent_reason` declines it, and a project that has done neither is told once per session, the shared reader refusing nothing, as (91) has it for the ceiling. The suggested value is near 200,000 tokens, and this repository states 200,000 — [the reasons](../configuration-surface/18-the-window-is-a-resource-the-loop-spends.md#the-threshold-the-window-is-read-against) | [schema § 11 → The window a session spends](../../plugins/mjolnir/config/schema/14-s11-session-context.md#the-window-a-session-spends-read-while-it-fills) |

### 91. A rules file every session is handed, counted against a ceiling every project states

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 91 | Whether the rules files every session is handed are counted, and whether every project states a ceiling | **Budget and refuse: the always-loaded total counts the rules files, and a configuration stating no always-loaded ceiling is refused.** A `CLAUDE.md` is carried by every request of every session, so a total of frontmatter and hook output alone would read it as 0 whatever its size, and an optional budget would ask no project for a ceiling. The refusal sits in setup's write and the adoption check rather than in the shared reader, so a configuration already written keeps every role running until it is written again. The ceiling on the total is recommended, never refused, by (92), and (95) gives one rules file a ceiling of its own that stops a start. A project governing no document states it under its `budget` all the same, and the install step writes its gate | [schema § 38 → The rules files every session is handed whole](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#the-rules-files-every-session-is-handed-whole) |

### 92. Whether a size budget refuses a change

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 92 | Whether a document's size above its target or ceiling refuses a change | **No: every size is recommended and printed, and none refuses a change.** Rules files are the one exception, by (95): one over its own ceiling stops the next start until it is split with no text lost. Losing no instruction matters more than any size: a budget that refuses invites trimming, which can drop instructions or put them behind a condition that misses a case, and a check on marker sentences can pass all the same. The targets are the person's, as (79) states, and setup still asks for the always-loaded ceiling (91) requires, as the figure the total is reported against. What stays red is not a size: unreadable input, a file two classes match, a governed document no class holds | [schema § 38 → A document's size](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#a-documents-size-held-against-a-budget-the-configuration-states) |

### 93. A change opened by hand, outside the finishing role

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 93 | Whether a change may be opened by hand, outside the finishing role | **No: a change is opened through the finishing role's own command, `open_change.py`, and every other create route is refused at the call.** A role that types the host's create itself can set a field no step calls for, such as a milestone, and nothing reads that it was set. Holding the client's subcommand alone is declined, since the other routes would stay open. This extends (86) and (87) in their shape: no hook can tell the role, so the call is what is held, and the command makes the client call in its own process. The command carries the base, the head, the title and the body and refuses a word naming any other field; it derives the base by the claim's own derivation, holds the title and body before it writes, and reads the change back naming each field the host holds as set. A later edit of the open change stays free. ⚠️ A create through an MCP host tool is not reached, the guard's matcher being the shell | [schema § 7 → A change opened outside the finishing role's command](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-change-opened-outside-the-finishing-roles-command-held-at-the-call), [schema § 6 → The pull request title and body](../../plugins/mjolnir/config/schema/09-s6-commit-behaviour.md#the-pull-request-title-and-body) |

### 94. Work found under an item, filed as an item of its own

| # | Question | Ruling | Outcome lives in |
|---|---|---|---|
| 94 | Whether work found under an item is filed as an item of its own | **No. It is refused at three points, and only the person's own request admits a filing, typed or picked on the one question the port composes.** Prose saying there is no exception for separate work does not hold it: a stop hand-back, a question's option and a review finding are each a way to file it all the same. The port refuses `create_item` while the session holds an item or has landed one, the question hook refuses an option offering to file or leave the work, and the `Stop` hook reopens a landed item in place of filing a new one. It narrows (86)'s *needs no allowance*, which holds for the shell guard alone. The person's words are quoted and held to the transcript rather than taken from a flag, which a role would set for itself, or from a prompt-submit hook, which also fires on turns nobody typed. A pick counts on one question and nowhere else, the one the check itself writes over the person's own typed words, since the check and not a role wrote what they picked. The cost is that a session can quote an unrelated message to raise the question, which the person sees and can decline. No list of wordings tells a request: a message, or an answer typed into a question, that speaks of filing and does not refuse it files, a yes to a reply that asked whether to file included, and any other is put to the person once for every title of the request. A request and a yes last until they call the filing off. The cost is that a remark mentioning filing files where a session quotes it, which the filing role is held not to do, the words being printed beside each issue. A session's claims are kept past the tree they were cut in, since a landing removes everything else that names the item | [schema § The loop](../../plugins/mjolnir/config/schema/03-the-loop.md#what-holds-found-work-to-its-item) |
