## Beside them: the claim on a work item

`plugins/mjolnir/scripts/_claim_suite.py --self-test` runs in the `Claim carrier` workflow, with no
credential and no network. A reviewer could not hold its claim at all: what is asserted is that an
operation *races* correctly.

The rule is
[schema § 10 → The claim on a work item](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#the-claim-on-a-work-item),
and what the suite holds is this: that a second session starting an
item already claimed is refused; that the refusal names who holds it and since when, or names
whichever half it could not establish; that a refused start leaves no ref, no branch and no tree;
that a released claim is takeable again and a release is re-runnable; that a removal git refuses
is reported as not removed, beside what became of the ref; that a claim with no work
and no occupied tree reads as an *orphaned candidate* carrying both readings rather than being
broken; that a ref younger than the window a start takes between publishing its ref and cutting its
tree reads *provisional* instead, with re-reading rather than asking as its remedy; and that a root
with no remote claims locally and says so.

| # | Check | Scope | Kind |
|---|---|---|---|
| 0 | A second session claiming a taken item is refused, by **each arm separately** | two clones of one bare repository | computed |
| 1 | A refusal names the holder and the time, or names the half it could not establish | the refusal's own text | forbidding |
| 2 | A refused start leaves no ref, no local branch and no tree, in **both** shapes of a refusal | the loser's clone, and a clone whose tree directory is taken | computed |
| 3 | A claim releases, and the item is claimable again | one clone | computed |
| 4 | Liveness answers from each of its arms, and otherwise reports an orphaned candidate | both clones | computed |
| 5 | A root with no remote claims locally rather than failing | a remoteless repository | computed |
| 6 | Releasing a live claim held in no tree here is refused; the holder's own clone releases it freely | two clones | computed |
| 7 | The integration branch is derived from the remote's default, overridable, and named as underivable rather than guessed | three repositories | computed |
| 8 | A process **below** a tree's root reads as occupying it | a real process two directories down | computed |
| 9 | A squash-merged claim reads **landed** rather than live, and releases with no override | a real squash merge, after asserting the same ref read live before it | computed |
| 10 | A claim that is neither landed nor held in a tree here is refused by `release`, fresh ones included | two clones | computed |
| 11 | The branch name is **derived**, and a second interpreter derives the same one from each of the three titles two sessions divided on — planted by removing the **bound**, which overruns it on every one of those titles as all six published names did | the derivation, in two processes | computed |
| 12 | The bound is spent on **whole words**, planted both ways — a character cut at the same bound ends on half a word, and the function words kept spend the bound on them — and punctuation, case, digits, a repeated word, a word longer than the bound, a non-Latin script, a decomposed title and a title with no major word in it each slug as stated, and every entry of the word list is lowercase letters so none of them is silently dead | the derivation | computed |
| 13 | Two sessions under **two names for one item** produce one claim, with each arm of the item guard attributed separately | two clones | computed |
| 14 | A **landed** ref still matches the item's name and the item still reads free, and a start on it is not refused | two clones, after a real squash merge | computed |
| 15 | A merged pull request that **predates the ref** does not land it, and either instant unreadable makes the arm decline | the comparison, with the measured timestamps | computed |
| 16 | A ref **gone between the listing and the read** holds the item against nobody, and the report says it is gone rather than printing `free` under a `taken` verdict | one reading, constructed | computed |
| 17 | The **window in front of the orphaned reading**, held on both sides of its bound and on the half it declines on — planted by setting the bound to zero, which is the carrier as the defect was measured on it | two clones, with both instants stated | computed |
| 18 | A **resource check** that names something, fails, does not finish in time or is left no time keeps the tree and the claim whole, `--force` included; one naming nothing lets the removal through; it is asked after a teardown and read by the release itself | two clones, the check answered each way | computed |
| 19 | A session **holding an unfinished item** starts no second one, by name, by branch or with nothing named, and nothing of the second is left — planted by taking the reading away, which lets one session claim two; a released or landed item, another session's, and the same grouping run's do not stop it, and an unread identity or record is said as unread | one clone of a bare repository, the command run as each session | computed |
| 20 | What a **stopped stack left** is removed only where this tree's listing alone prints it; one the project or the person keeps, one another tree or the main checkout prints, one whose owner went unread and one with no removal stated each stay, named with that reason; a listing that ignores the tree removes nothing; an unanswered listing, a removal still printed after it and a run out of time keep the tree and the claim whole, `--force` included; a project stating no listing is told what it always was — [schema § 10 → What a stopped stack leaves](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#what-a-stopped-stack-leaves) | real trees, with a directory standing for the machine and one file for each thing left | computed |
| 21 | A claim taken with a **relative tree** from outside the code root records its holder — planted by reading the path against the process's directory; a holder that could not be recorded, and a cut that failed after it made the tree, give back the ref, the tree and the branch, name the reason found and name what still stands; a brief says an upstream it could not read is unread, never that there is none | one clone of a bare repository, the command run from a directory outside it | computed |
| 22 | A change with **no issue** is claimed and released by the two commands [schema § 10 → A change with no issue](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#a-change-with-no-issue-and-the-claim-it-takes) gives, read off its text and run with their placeholders filled: the session is recorded, the next start names the branch as having no issue, a name opening on a number is no issue to that start, to a start on that issue or to the release, a branch whose issue cannot be read is unread and never without one, and a session with no identity leaves the claim's own record and no holder. Each place where the release role has such a change made cites that section — planted by dropping the citation from each in turn | one clone of a bare repository, and the texts | computed |
| 23 | The **base a check compares with** is the one the claim recorded for the branch, else the remote's default, and the derivation written into an installed copy answers the same with nothing of the toolkit beside it | two clones, the written text run as its own process | computed |

Check 0 is run once per arm. Two sessions claiming one item push the **same** integration tip, so
git declines to send the push at all — exit zero, no update attempted, the lease requiring the ref
not to exist never consulted; a probe pushing a *differing* sha to an existing ref exercises only
the lease. So each arm is planted away while the other stays, and the check is believed only where
removing *that* arm is what lets the race through.

Checks 11 and 13 answer one failure — one item started twice under two names, the sessions
carrying different amounts of the title — and are kept apart because they cover different
configurations. The derivation (11) makes two sessions handed one title publish one name, and the
ref's own test-and-set arbitrates; check 13 plants the derivation's agreement away and holds the
residue, which is § 8's translation case and anything named by hand. Each arm is attributed
separately, as in check 0: with both the guard's arms removed, two sessions claim one item and the
suite says so.

Check 11's plant removes the **bound**: the bound-free derivation answers the longer name a sibling
session published, for two of the three items. An assertion that two hardcoded branch names differ
reads only the table of measured names and stays green with the derivation replaced by a constant
— a planted violation that does not reach the mechanism.

Check 19 does not hold two takes one session issues at the same moment, which both read nothing in
flight, nor a live run of a grouping's set: three takes carrying one run's value are what it reads.

Check 15 is held without a host. The failure is a ref reading *landed* on a pull request that
merged before the ref existed, against a deleted ref of the same name — a comparison never made —
so the comparison is what the suite holds. The wiring was proved by hand against the live host:
the same ref read `landed … releasing it needs no override` on the carrier before the change and
`orphaned-candidate` after it.

Check 17 exists because every arm above the orphaned row declines for timing rather than for
state. Measured across three sibling starts inside seven minutes: a refusal read
`orphaned-candidate: no arm of the liveness test answered yes` against a ref published 36 seconds
earlier by a live session, and the same ref, untouched, read `live` five minutes later. The reading
is decidable by waiting, which makes *read it again* an answer and asking a person the wrong one.

The plant is the bound set to zero. The bound is the one
[schema § 10 → The claim on a work item](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#the-claim-on-a-work-item)
states. With the bound at zero the same reading comes back orphaned, the carrier as the defect was
measured on it; with it in place the reading is provisional. Both instants are **stated** rather
than taken from the clock, so the two sides of the bound are reached without sleeping through it.

They are stated as absolute offsets — the interval the defect was measured at, and an hour — not
relative to the bound: written as `the bound ± 1`, the block follows the constant wherever it is
moved, so planting the bound to a negative takes both offsets with it and most of the block stays
green on a broken mechanism. The mutation count is the tell, which is why the table below is run:

| what was disabled | what the suite did | restored |
|---|---|---|
| the window arm never fires, its bound planted to a negative | 4 lines red | 0 |
| the arm fires and sets no provisional flag | 3 lines red | 0 |
| the age dropped from the reason, the bound left in it | 1 line red | 0 |
| the report renders a provisional reading through the orphaned wording | 1 line red | 0 |
| an unreadable creation becomes provisional rather than declining | 3 lines red | 0 |
| the incomparable-instants decline removed | **crash**, no line red at all | 0 |

The last row is the reason the decline is there. Removing it does not redden the suite; it kills
it, the subtraction raising on an instant carrying a zone against one that does not — on the path
that reports a refusal. A mutation that crashes is a reached mechanism, but **not** a check shown
it can fail, and the row says which it is.

Green sides are asserted beside it, because this reading is a new branch through code other
consumers key on: `provisional` sets neither `live` nor `landed`, so the release's *landed or held
here* test and the sweep's *not landed* branch are unmoved; a provisional claim still refuses a
start; and a ref whose creation cannot be read keeps the orphaned reading and **names** the half
it could not establish. That last is the arm this repository's own remote always takes in the
suite — a bare repository records no branch creation.

The report check holds the spelling `orphaned-candidate`, which names the question a person is put,
not a verb: the provisional wording ends *"rather than asking"*, so forbidding *ask* would match
its own remedy.

Check 2 has two shapes. A refusal on the *branch name* never reaches the local half — the push is
what refuses. Where the name is free and the *tree directory* is taken, git creates the branch and
then fails on the path, which would leave a local branch pointing at the base with no tree and no
commits: a false claim, and a durable one, since a pre-filter matching the item's number against
the ref tail reads it as held forever. The suite refuses in each shape separately, and asserts the
opposite direction too — a branch that existed *before* the attempt is left alone, because a
rollback that deletes whatever it finds deletes somebody else's work.

### What this check deliberately does not hold

- **True simultaneity.** The second arm's real trigger is a ref appearing between one session's
  read of the refs and its write, and nothing here reproduces that window. The arm is exercised
  directly instead — an update to a ref the lease was told must not exist — and the two arms
  together cover the two orders. What is untested is the *interleaving*, not either mechanism.
- **The host's own record.** Who pushed a ref and when is read from the host, and the suite's
  remote is a bare repository that records neither. So the half the surface requires be *named as
  unestablished* is what gets asserted, and the populated half is proved against the host by hand.
  That read is bounded by a page of the host's activity, so a claim older than the window reports
  the time as unestablished rather than reporting the ref free.
- **That an orphaned candidate is genuinely orphaned.** It cannot be known from outside: a session
  that died holds the same ref as one about to commit. The check holds that both readings are
  stated and that nothing is broken automatically, which is the whole of what is decidable.
- **The third liveness arm, against a host.** An open pull request referencing the ref needs a
  credential, so in the suite that arm reports itself unestablished and the first two carry the
  verdict. On a project whose claims are all fresh refs with no commits, that leaves liveness
  resting on the occupied-tree arm alone — the precondition the window of check 17 sits in front of.
- **The wiring from the host's record into the window arm.** Check 17 hands the arm a creation time
  directly, as check 15 does. Proved by hand: the holder read against the live host returns a
  populated, zone-carrying stamp that the comparison's own parser accepts. Unheld anywhere is the
  join — a real ref read end-to-end *inside* its own window, which needs a session caught between
  its publish and its cut.
- **Whether a process occupies a tree, where the open-file table cannot be read.** The arm has
  three answers and the third is *unestablished*, never *the tree is idle*. Check 8 holds the
  at-or-below half against a real process; no check holds the **unreadable** branch, a machine
  where the table cannot be read not being a fixture this suite can build. On such a machine the
  arm reports rather than answers. The sweep over landed trees reads this same arm, so the
  unreadable branch is unheld in **two** suites, not covered twice.
- **A claim broken with the override.** Check 6 holds that the refusal happens and that it names
  the decision as a person's; it cannot hold that the person was right — the *fidelity* limit, and
  the reason the override is a flag rather than a heuristic.
- **A branch whose own commits cancel out.** The content half of the landed test asks whether the
  ref differs from the integration branch, and work that adds something and takes it away again
  differs in nothing — so it reads *landed* having never merged, and there is no merge for the
  host's record to find. A claim with a net-empty diff has nothing to lose by being released; this
  is the one case where the reading errs towards *releasing*.
- **A claim squash-merged and then built on top of.** Check 9 holds the plain squash case. Where
  other work lands on the integration branch afterwards, the ref is an ancestor of nothing and
  differs from the branch in that other work, so only the host's record of the merge settles it —
  and that needs a credential the suite holds none of. Without one the reading is *live*, which
  refuses a start rather than taking a held claim; the ordering of that table reads the strongest
  signal first for this reason.
- **A claim on a project sharing no remote.** Two machines with no remote between them cannot be
  arbitrated by anything, and the surface states that rather than guarding it.
- **The host's pull-request arms against a real host.** Check 15 holds the comparison and nothing
  runs `gh` in the suite, so what is untested here is that the field read carries the instant the
  comparison needs. The *open* pull request arm has the same name-reuse exposure and is left
  alone: a reused name whose previous occupant has an open request reads **live**, which refuses
  a start and asks for an override to release — the safe direction.
- **Two sessions reaching the second item read together.** The suite holds two takes at barriers
  after the last look and after the push, so each post-check reads both refs, and exactly one
  stands; the last look, the settle, the settle before every read (with three racers) and the
  re-take are each planted away, and the command's own take is read waiting the shipped settle.
  What it cannot build is a real network's push latency: a sibling whose push lands more than the
  settle after its last look leaves two refs standing, which the item's status reads as contested.
- **A tracker whose identifiers are not digits.** The item a branch carries is recovered from the
  name only where it is a run of digits, so a project whose keys carry their own separators
  states the item rather than having one guessed out of a slug. Where it is neither stated nor
  recoverable the guard does not run, and the ref name is the whole of the claim.
