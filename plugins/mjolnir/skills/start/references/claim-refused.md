# Start: a refused take, the pre-filter and the name, step 4

**Auto-picked** is an item the start chose: off the ordering, or an item the plan question
offered that the person accepted (its option's `enters: auto-picked`), whose next candidate is
the next of that option's `then`. **Named** is an item on the invocation, or one the person typed
in, under the plan question's *Take an item the person names* (`enters: named`) or as its
free-text answer (`typed_enters: named`)
([`§ 12`](../../../config/schema/15-s12-ordering.md#a-start-with-nothing-named-and-the-plan-the-person-stated)).

- **Refused** ⇒ the item is taken, and the refusal already carries who holds it and since when, or
  names whichever half it could not establish. Auto-picked: name it in the reply with the refusal
  and take the next candidate — the ordering's next, or the next of the option's `then` for an item
  the plan question offered, never that question again. Named: stop and report the refusal as it
  came back.
- **Refused as held on the tracker** ⇒ no ref claims the item, but the tracker reads it as somebody
  else's, as under way, as this claim's own past its first status, or could not be read, and the
  refusal names which —
  [`§ 10 → What the tracker says before a claim is taken`](../../../config/schema/13-s10-branch-model.md#what-the-tracker-says-before-a-claim-is-taken)
  states the reading, which runs whatever `readiness` lists. Auto-picked: skip it, name it with
  what the tracker said, and take the next candidate. Named: stop and put it to the person, through
  the harness's question tool, alone and with the header "Claim: go?", by
  [`§ The loop`](../../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest),
  with three options — leave it, take it over keeping the existing
  assignee, or take it over replacing them. Their answer is re-run as the same `take` with
  `--take-over keep` or `--take-over replace`, and the reply carries the `assignee:` line saying
  which was done. ⛔ **The take-over flag is never passed unasked.**
- **Refused, this session already holds an unfinished item** ⇒ the start stops, auto-picked or named
  alike: try no other candidate, each being refused the same, and answer as
  [`in-flight.md`](in-flight.md) states.
- **Refused, this session could not be recorded as holding it** ⇒ nobody else took the item, and
  the claim was given back
  ([`§ 10`](../../../config/schema/13-s10-branch-model.md#the-session-holding-a-claim)). Auto-picked
  or named alike: stop, try no other candidate, since the same cause meets each, and report the
  refusal as it came back, with anything it says is still there.
- **Refused before any claim, an earlier value unbranched** ⇒ the item's value takes the default
  and an earlier open value of its grouping has no branch either —
  [`§ 10 → An earlier version with no branch`](../../../config/schema/13-s10-branch-model.md#an-earlier-version-with-no-branch-and-the-start-it-stops)
  states it. Auto-picked or named alike: stop and put it to the person, through the harness's
  question tool, with the two options the refusal names — branch the earlier value now, by the
  release role's branch step, or go on with both on the default. The second is re-run as the same
  `take` with `--earlier-on-default`. ⛔ **That flag is never passed unasked.**
- **Refused before any claim, a rules file over its ceiling** ⇒ every session carries that file
  whole, and no item but its split is started —
  [`§ 10 → A rules file over its ceiling`](../../../config/schema/13-s10-branch-model.md#a-rules-file-over-its-ceiling-and-the-start-it-stops)
  states it. ⛔ Auto-picked or named alike, never go on to the next candidate: each is refused the
  same. Look for an open item whose outcome is the split, and where there is none file one through
  the filing role; then take it with the same `take` and `--rules-split`, and say in the reply which
  item was set aside for it. Where the filing is refused because this session already holds or has
  landed an item, say that the person asks for it in their own words, or that a new session starts
  it. ⛔ Never
  raise the ceiling to get past the refusal: that figure is the person's.
- A cheap pre-filter avoids pointless attempts, asked about the work item rather than about one
  name:
  `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/claim.py" status --repo-root <code-root> --item <number>
  --tree-dir <tree-dir>`.
  The code root is stated for this subcommand exactly as it is for `take`, and is never inherited
  from where the call is made — the carrier requires it and refuses the call before reading any
  ref, so a form abbreviated down to the item alone asks nothing at all. The tree directory is
  stated too: it is what the work-tree reading is keyed on, so a filter asked without it cannot see
  that a candidate is held in a tree right here. ⛔ **The filter is advisory even when it is asked
  correctly**: only one of the two ways of missing is a question a filter can be fixed to answer
  ([`§ 10`](../../../config/schema/13-s10-branch-model.md#the-branch-name-a-claim-is-taken-on)). The attempt is the
  authority.
- `claim.py name` answers what a start would call the branch, for a reply that needs the name
  before the claim exists. It is the same derivation and not a second one.
- **A refusal reading `provisional` is read again, never asked about.** A start publishes its ref
  before it cuts its tree, so that reading is what a sibling a minute into its own start looks like
  from here — the carrier says which it is in the refusal itself
  ([`§ 10`](../../../config/schema/13-s10-branch-model.md#the-claim-on-a-work-item)). Re-run the same attempt; a second
  provisional answer means the sibling is working and the item is simply taken, which the bullet
  above already disposes of.
- ⛔ **A refusal is never this session's claim**, except one that says in its own words that it is
  this session's own. `take` is one operation, so a session holding a refusal has no claim on that
  ref, whatever its times or its tree's read like beside this session's own calls. No step compares
  a ref's or a tree's times with this session's calls to overrule a refusal, and the refused item's
  tree is never entered: an auto-picked item moves to its next candidate
  ([`§ 10 → The session holding a claim`](../../../config/schema/13-s10-branch-model.md#the-session-holding-a-claim)).
- ⛔ **An orphaned claim is not takeable by this role**, which is not the same thing as stopping
  the pass. `status` reports one as an orphaned-candidate with both readings stated, and which of
  the two answers above governs is decided by how the item was chosen:
  - **Auto-picked** ⇒ skipped like any other refusal, the pass takes the next candidate, and the
    orphan is **named in the reply** for a person to settle. The asking is about that claim's own
    disposition and never about which item to start.
  - **Named** ⇒ stop and ask, there being no next candidate to fall through to.
