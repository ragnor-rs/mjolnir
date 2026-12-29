#!/usr/bin/env python3
"""Hold a role's reply to leaving no work unfinished, the item to its goal, and a started item to its next leg.

The surface's first rule binds every artifact a role produces, and the reply is
the one artifact no later gate reads: no commit, no body, no thread, so work
named in a session and not done escapes every check after it. That is what this
holds, on the one artifact whose only reader is the person running the role.

⛔ **It holds no property of prose, by the ruling of 2026-10-20.** Style is a
rule the surface states and a session loads, never a check -- measured on this
check's own record, where 30 hand-backs carried 3 true findings and every one of
those 3 was an offer standing in for the work. What the five style arms cost was
a re-read each; what they held was nothing, since the channel that reported them
never reached the writer at all.

It runs as a `Stop` hook, which is the only place the finished reply exists: the
harness hands the hook `last_assistant_message`, so the grammar arm reads the
reply as sent and guesses at nothing.

⛔ **And only in a project that states a configuration** -- `schema.md § 7 -> A
hook in a project that states no configuration`. A reply written in a project
that adopted nothing is held to nothing here, hand-back and report alike.

⚠️ **What this arm does not catch, and every limit it has, are recorded once in
`docs/single-source-of-truth.md` § The reply defers nothing.** This docstring
deliberately does not restate them: two prose copies of a limit are the defect
this repository exists to delete, and nothing holds a docstring to a document.

⛔ **The hand-back asks for the work and never for text.** A finding that named a
parked sentence and then asked for that sentence replaced had the writer delete
the evidence rather than do the work -- measured, 3 real parkings caught and no
work item moved. The patterns are grammar and live here.

⛔ **A second arm reads the item's goal, and never the reply.** Where the
session stands in an item's tree, the item's criteria ledger and § 46's metric
say whether the goal is met; a stop over an open goal is handed back with what
is open as the next iteration's brief, each hand-back spending one return of
the budget. The rule is schema § The loop's third reading that makes a return,
cited at the arm and not restated.

⛔ **A third arm reads the turn's tool calls, and never the reply.** A turn in
which the starting role took a claim and entered its tree, and then entered no
next leg and reached no stated stop, is handed back once — read off the session's
transcript, since the reply's statement that the work is under way is the very
sentence that stood in for it (issue 810). It shares the grammar arm's one
hand-back per turn. The rule is schema § The loop's *What carries the item
forward*, cited at the arm and not restated.

Usage:
    check_reply_defers_nothing.py              read a hook payload on stdin, answer on stdout
    check_reply_defers_nothing.py --self-test  assert the arm reddens on each planted parking,
                                               that each carved sense stays green, and that the
                                               carrier still calls this script
"""

from __future__ import annotations

import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import IO, Callable, Mapping, Sequence, TypedDict

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import holder  # noqa: E402 -- the path is set two lines up

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all. ⛔ The class is the hook's own and not
# the role's: a role's carrier declares itself in its own file, and one script can be both.
CARRIER_CLASS = "guard"

# --- where the rule lives --------------------------------------------------

SURFACE = Path(__file__).resolve().parent.parent / "config" / "schema.md"

# The rule this holds, cited rather than restated: the surface's first rule,
# on one artifact of it. ⛔ Not § 8 — nothing of that table is read here any
# more, and a citation naming it would point the reader at a register this
# check stopped having an opinion about.
CITATION = "schema § Nothing is deferred"

# What a hand-back asks for. ⛔ **The work, and no text at all.** This replaced
# two asks that each named prose -- a span and its replacement, or the reply
# re-sent -- and both were wrong in the same direction: the cheapest answer to
# *replace this sentence* is to delete the sentence that named the parked work,
# which is the finding's own evidence rather than its subject. Measured on this
# check's record: 3 real parkings caught, 3 sentences rewritten, no work item
# moved.
#
# ⚠️ It asks for the same turn, and promises nothing about a later reply: a
# branch telling the writer the *next* reply would be better would be a deferral
# stated by the guard that holds the rule against deferring. `--self-test` holds
# the asking answer to carrying this sentence and none of the four below.
#
# ⚠️ `DEFERRALS` is a closed list, and it is the *quoting* weakness this
# repository rules out elsewhere -- safe only because what it sweeps is the
# string authored above rather than arbitrary text.
_KEPT_TEXT = ("⛔ The reply just sent is not rewritten and no span is replaced: the sentence that "
              "named the work stands, and what comes back is what the work did. Where the finding "
              "is wrong, one sentence naming why nothing is parked is the whole answer.")
_ASK_TAIL = ("— or ask the one question that blocks it, with its options and what each costs. "
             + _KEPT_TEXT)
ASK = "Do the work in this turn, under the current branch, pull request and item " + _ASK_TAIL
# ⛔ The route where the session has neither held nor landed an item (issue 736): there is no current
# branch, pull request or item to put the work under, and the cheapest reading of the held-item
# route was then a branch cut by hand in the shared checkout, with neither the filing nor the
# starting role entered. So the route names the loop's own way in, and nothing else.
ASK_NO_ITEM = ("This session holds no open item ({why}), so the work is not done here with no "
               "item, claim or tree. In this turn, file it as a new item through the filing role "
               "and start that item through the starting role, then do the work in the tree the "
               "start cuts " + _ASK_TAIL)
# ⛔ The route where the session's item has landed (issue 854): the work was found under that item, so
# the item was not delivered whole, and it is reopened rather than answered by a new one. Measured in
# 12 sessions sent to the filing route above over a landed item: each filed the work and stopped.
REOPEN_TRIGGER = "work_added_under_a_finished_item"
ASK_LANDED = ("Item {item} landed ({why}) and this work was found under it, so the item was not "
              "delivered whole and the work belongs to it: never to an item of its own. In this "
              "turn, reopen item {item} -- `port.py --revert-on " + REOPEN_TRIGGER + " --argument "
              "{item}`, or, where the port refuses because the project rules no such edge, by "
              "asking the person to reopen it on the tracker -- add the work to its body where its "
              "acceptance condition does not state it already, release its old claim if one still "
              "stands, take item {item} again by its number through the starting role, and do the "
              "work in the tree the start cuts " + _ASK_TAIL)
# ⛔ What a landed item's stack left on the machine is cleaned up by the session that stood it up
# (issue 894), and none of the routes above fits it: the item is delivered, so nothing is reopened,
# and nothing is filed. ⛔ It names one stack and no other: a sentence asking for a cleanup without
# saying whose would be a licence to delete another tree's data.
ASK_LEFTOVER = ("In this turn, remove what this item's own stack left and nothing else: by the "
                "project's `branch_model.resource_remove` where it states one, or by the command "
                "that names each thing this stack alone made. Nothing another tree, the main "
                "checkout or another project uses is touched. What the project or the person chose "
                "to keep, and what cannot be told to be this stack's, stays, and the reply names "
                "it with that reason. Nothing is reopened and nothing is filed for it, and the "
                "person is neither asked to delete it nor told to. " + _KEPT_TEXT)
DEFERRALS = ("the next reply", "a later reply", "written knowing", "next time")

# The carrier that calls this script, and the event it registers for. Grammar:
# the path and the event name. ⛔ Held rather than assumed -- the carrier naming
# a script that is not this one, or an event that is not the one carrying a
# finished reply, leaves the gate green and the hook silently dead, which is the
# failure the workflow exists to catch.
CARRIER = Path(__file__).resolve().parent.parent / "hooks" / "hooks.json"
CARRIER_EVENT = "Stop"

# --- the grammar -----------------------------------------------------------
#
# A form rather than a judgement, which is what makes a forbidding check sound.
# ⚠️ That was the test five style arms failed: a density over a reply's prose is
# a form too, and it still answered a question about whether the prose was any
# good -- which is the ruling behind this file carrying one arm.


# Work the reply names and the turn does not do. The rule is § Nothing is
# deferred's and is not restated here; what is written here is the grammar of the
# forms it was measured escaping through, which are all first person or addressed
# to the reader -- a reply parks work by promising it, offering it, or excusing
# its absence, never by describing somebody else's.
#
# ⛔ **The floor is one and it blocks.** A single parked sentence is the whole
# violation -- there is no density to reach, because parking is an act and not a
# texture -- and the reply is the cheapest place in the loop to commit one: no
# commit, no body, no thread, so no gate after it sees what was named.
#
# ⚠️ A closed list, which is the *quoting* weakness this repository rules out
# elsewhere, and safe in the one direction that matters: a reworded parking
# passes and leaves a finding missed, never a finding invented. What covers the
# rewordings is the person reading the reply, which is the mechanism this arm
# narrows rather than replaces. ⛔ One form is held past that direction by the
# person's ruling: the still-open section, with its residue of honest reports
# counted where `STILL_OPEN_SECTION` is defined.
#
# ⛔ **Four of these are named rather than derived**, by a ruling of 2026-10-20:
# `open items`, `deliberately`, `stated plainly`, and `left` -- and all four are
# matched only in their **parking senses**, by a ruling of the same date reading
# the measurement below. ⚠️ That is a narrowing rather than a softening, and it
# is the carve-out `left` already had, applied to the three forms that did not:
# matching one bare hands a turn back over text that parks nothing, which costs
# the reader the whole reply for a finding that is not there.
#
# `left` has it for the bare word, which is this repository's ordinary English
# for what a process or a merge did -- *three trees left behind*. ⛔ **It had
# that carve-out in the third person only.** One alternative
# matched `I left` as a bare token, so the carve-out held for what a sibling
# session did and not for what the writer did, and the loop's own reply about
# work it had done reddened: *I left the tree and released the claim*, *I left a
# review comment on the thread*. Measured on the fourth hand-back, the day the
# other three were narrowed, and the green plant that was supposed to hold this
# carve-out asserted a sibling's tree rather than the writer's own sentence --
# so it could not reach the alternative that was bare.
#
# The other three were held to be distinctive enough that a reply has no other
# use for them, and ⚠️ **that premise failed the next day**, on a reply that paid
# the re-read for it. Each of the three is this repository's own vocabulary for a
# mechanism, and the bare form reddened on every sentence below:
#
#   - `deliberately` is how a design intent is recorded here, in nine of one
#     document's own section headings and in § 4's word for a facet nobody
#     configured. ⛔ **Measured on a reply**, which described when a mechanism
#     was built and how it behaves and owned no work at all;
#   - `open items` is the mechanism § Nothing is deferred *states* -- a gate
#     counts them on the change and refuses the merge while one stands -- so a
#     reply describing that gate reddened;
#   - `stated plainly` is § 8's own Uncertainty row, and the text of this
#     script's own finding for it, so a reply relaying this check reddened on it.
#
# ⚠️ The second and third were **demonstrated against the shipped check** rather
# than waited for, which is the direction a false red has to be established in:
# a sentence this repository writes by the dozen, run through the arm.
#
# ⚠️ **What parks in each is the writer's own absence**, which is the grammar the
# whole arm already states: an omission excused rather than filled, a section of
# work the reply carries rather than does, a gap stated in place of being closed.
# ⛔ The ruling is kept where it was measured -- the shape each form was named for
# stays red -- and `--self-test` holds every form in both directions.
# ⛔ **Each form is one named group, and every other group in the pattern is non-capturing**, so
# the group a match closed on is the form's name. That name is what the hand-back log keeps in place
# of the reply (`stop_log.REASONS`), and `--self-test` holds the two lists to each other.
# The words of the two leftover forms at the end of the pattern, in both apostrophes.
_REMOVES = r"(?:delete|remove|prune|clean(?: (?:it|them|that|this))?(?: up)?|drop|purge|discard|wipe)"
_UNWANTED = (r"if you (?:(?:do not|don['’]?t) (?:want|need|use)|no longer (?:want|need|use)|"
             r"have no (?:use|need) for)")
_WITHIN = r"(?:[^.\n]|\.(?=\S))"
PARKED = re.compile(
    # `open items`: one asserted to stand. ⚠️ Not the count a gate reads, which
    # is the rule's own mechanism, and not a *section* of them — that form is
    # read with its answer, below, since the answer can be that there are none.
    r"(?P<open_item>\bopen items? (?:remains?|stands?|(?:is|are) (?:listed|below|outstanding))\b"
    r"|\b(?:remains?|stands?) (?:as )?(?:an |one )?open item\b"
    r"|\b(?:leaves?|leaving|left) (?:behind )?(?:an |one |two |three |four |\d+ )?open items?\b)"
    # `deliberately`: an absence of work excused rather than filled. ⚠️ Not
    # `deliberately does not`, which is how every surface here states a limit,
    # and not `deliberately not written`, which is how two of them state one.
    # ⛔ **`unsaved` is deliberately *not* in this list, and that was measured
    # rather than assumed.** A reply carrying *## Left deliberately unsaved* over
    # a finding it declined to file passed this arm, which reads as a hole. It is
    # not one: `deliberately unsaved` is the **save role's own ruled section** —
    # the convention asks a save to say what it left unsaved — and the sweep
    # found it in **9** of this project's replies in exactly that sense (*##
    # Deliberately unsaved*, *Deliberately unsaved: nothing about the ordering*,
    # *## What was left unsaved deliberately*). An artifact deliberately not
    # written is not work not done, and no grammar separates the two here. ⚠️ So
    # the parking that reply carried is missed by rule, on the direction this
    # whole arm states: a reworded parking passes and a finding is never
    # invented.
    r"|(?P<deliberately>\bdeliberately "
    r"(?:absent|omitted|skipped|unfixed|undone|untouched|unfinished|incomplete)\b"
    r"|\bdeliberately (?:not|never) "
    r"(?:done|fixed|built|run|implemented|wired|added|filled|tested|touched|handled|covered)\b)"
    # `stated plainly`: a gap stated in place of being closed. ⚠️ Not the plain
    # statement § 8 asks for, and not what is stated plainly *about* a gap.
    # ⛔ The second form here read a cost and `stated plainly` in one line as a
    # parking, and the corpus sweep found it on *## The cost of saying no,
    # stated plainly* -- a heading doing exactly what § 8 asks of a reply. A
    # cost named beside the promise to state it is the register, not a parking,
    # so only the form that says a gap was stated *in place of* closing it is
    # matched, and a parking reworded past that is missed by rule.
    r"|(?P<stated_plainly>\bstated plainly (?:rather than|instead of)\b)"
    # `left`: the writer's own omission, excused rather than filled. ⚠️ Not the
    # bare word, and ⛔ **not the bare word in the first person either**, which
    # is what the loop's own reply says about work it did do -- *I left a review
    # comment*, *I left the tree and released the claim*. So it is read with the
    # parked state it leaves behind, over the bounded gap `stated plainly` above
    # is already read across. ⚠️ The person is not matched at all: the writer's
    # own omission and a sibling's read the same here, and the first person was
    # what shipped bare.
    r"|(?P<left_later>\b(?:left|leaving|leave) (?:it |them |that |this |these |those )?"
    r"(?:to|for|as) (?:a |the )?"
    r"(?:later|future|follow-?up|next|another|somebody|someone|whoever|you)\b)"
    r"|(?P<left_undone>\bleft (?:to do|undone|for later|for now)\b)"
    r"|(?P<what_is_left>\bwhat(?:'?s| is) left\b)"
    r"|(?P<left_unfixed>\b(?:left|leaving|leave)\b[^.\n]{0,40}?"
    r"\b(?:undone|unfixed|unaddressed|unfinished)\b)"
    # Read after the state above, so an omission left unfinished is named by that state.
    r"|(?P<left_out>\bleft out\b)"
    # ⚠️ Read apart from its object too, *I left the second arm open*: the wording the person named
    # when this form was narrowed. The excluded objects are things whose being open is a state on
    # the host or the machine, so a pull request left open for its merge parks nothing, and a denial
    # between the two words is an absence.
    r"|(?P<left_open>\bleft open\b|\bleft (?:(?!\b(?:no|nothing|none|it|them|this|that|PR|"
    r"pull requests?|changes?|"
    r"issues?|items?|threads?|branch(?:es)?|trees?|files?|sessions?|windows?|tabs?)\b)"
    r"[^.,;:\n]){1,40}? open\b)"
    r"|(?P<next_step>\bnext steps?\b)"
    r"|(?P<follow_up>\bfollow-?ups?\b)"
    r"|(?P<yet_to>\b(?:still|yet) to (?:be )?(?:done|built|written|fixed|run)\b)"
    r"|(?P<remains_to>\bremain(?:s|ing) (?:to be )?(?:done|built|written|fixed)\b)"
    r"|(?P<out_of_scope>\bout of scope\b)"
    r"|(?P<later_pass>\b(?:for|in) (?:a |the )?later (?:pass|turn|reply|item|change)\b)"
    r"|(?P<later_session>\b(?:for|in) (?:a |the )?later session\b)"
    r"|(?P<say_the_word>\bsay the word\b)"
    r"|(?P<tell_me>\btell me (?:to|if|which)\b[^.\n]{0,60}?\band I(?:'?ll| will)\b)"
    r"|(?P<if_you_want>\bif you(?:'?d like|'?d prefer| want)(?:,)? I can\b)"
    r"|(?P<have_not>\bI have(?:n'?t| not) "
    r"(?:touched|done|built|run|fixed|started|implemented)\b)"
    r"|(?P<which_have_not>\bwhich I have(?:n'?t| not)\b)"
    # ⛔ The shapes of #709, where a reply sets a fix aside and then names it and a rerun as still
    # to come; each was green here. A piece of work, its noun the subject,
    # said to be still open -- ⚠️ the noun directly before the verb, so a fix *version* or a pull
    # request still open is a state and not this form, which the bare noun list would redden; a
    # remedy put to the reader in the conditional, *you could raise* and *would make … work again*;
    # and *would fix it*, which parks the work it names. ⚠️ `you can` is not matched: a reply uses
    # it to tell the person how to act themselves.
    r"|(?P<work_still_open>\b(?:re-?runs?|fix(?:es)?|clean-?ups?|migrations?|edits?|updates?|"
    r"upgrades?|bumps?|renames?|refactors?|rewrites?)\b(?:\s*\([^)\n]{0,30}\))?\s+"
    r"(?:is|are|remains?|stays?) (?:still|yet) open\b"
    # ⚠️ A fix still open *as* a change on the host is the change's state, waiting on a merge
    r"(?!\s+(?:as|in|on)\s+(?:a |the )?(?:PR|pull request|change|#\d)))"
    r"|(?P<you_could>\byou could (?:raise|bump|upgrade|downgrade|pin|unpin|fix|patch|rerun|"
    r"re-run|update|install)\b)"
    # ⚠️ The gap crosses a period inside a word -- a version, `./gradlew` written bare -- and
    # never one ending a sentence
    r"|(?P<would_run_again>\bwould (?:make|get|let)\b(?:[^.\n]|\.(?=\S)){0,60}?"
    r"\b(?:work|pass|run)\w*\b(?: [a-z]+){0,2} again\b)"
    r"|(?P<would_fix>\bwould (?:fix|solve|resolve|cure) (?:it|this|that|them)\b)"
    # ⛔ **A filing that did not happen is deliberately not matched**, and this
    # was measured against the corpus rather than reasoned about. The form was
    # written -- *no issue was filed* and its first-person variant -- and the
    # sweep reddened **6** replies that are honest reports: *No item was filed —
    # #70 was reopened and edited*, *No work item filed: found and fixed in the
    # same pass*, *no issues filed, no labels, no bodies edited*. Declining a
    # filing is what the measure-it rule **asks for** when the pass fixed the
    # thing, so the absence of a filing carries no parking by itself and the
    # reason that would separate the two is open-ended prose. ⚠️ Matching it
    # would invent findings, which is the one direction this arm may not fail in.
    # ⛔ **The marker, and only in the casing that is a marker.** `re.I` over the
    # whole pattern made this match the ordinary English noun -- `todo queue`,
    # `todo list`, `the todos` -- and the first of those was measured on
    # 2026-10-20, on a reply reporting that the queue was *empty*, which is the
    # absence this rule asks for rather than a parking. The convention the rule
    # names is an all-capitals source marker, so the casing is the grammar: a
    # local flag turns the enclosing `re.I` off for this alternative alone.
    r"|(?P<source_marker>\b(?-i:TODO)\b)"
    # ⛔ What a landed item's stack left, put to the person (issue 894): told to remove it where they
    # do not want it, or asked whether to. Read by `hands_over` in a landing alone -- a question
    # about deleting something in the middle of other work is the person's to answer.
    r"|(?P<leftover_handed>\b" + _REMOVES + r"\b" + _WITHIN + r"{0,80}?\b" + _UNWANTED + r"\b"
    r"|\b" + _UNWANTED + r"\b" + _WITHIN + r"{0,80}?\b" + _REMOVES + r"\b)"
    r"|(?P<leftover_asked>\b(?:should I|shall I|(?:do|would) you (?:want|like) me to|want me to)\b"
    r"[^.?\n]{0,30}?\b" + _REMOVES + r"\b(?:[^.?\n]|\.(?=\S)){0,120}?\?)",
    re.I,
)
PARKED_FLOOR = 1
# The forms about what a stack left, reported as a finding of their own: what they ask for differs.
LEFTOVER_FORMS = frozenset({"leftover_handed", "leftover_asked"})
LEFTOVER = "Leftover"
# ⛔ A landing, said by the reply. ⚠️ One denied or still ahead is not, by a word before it in its
# own clause: *not merged yet*, *once it is merged*, *when the change has landed*.
LANDING = re.compile(
    r"(?:^|[.,;:!?])(?:(?!\b(?:not|never|once|when|after|until|till|before|if|be)\b|n['’]t\b)"
    r"[^.,;:!?])*?\b(?:landed|merged|released)\b(?! (?:main|the base)\b)", re.I)
# What a stack leaves, as the words a reply names it by.
_LEFT_NOUN = (r"(?:volumes?|images?|containers?|networks?|stacks?|databases?|caches?|dumps?)")
# What the surface reserves to the person or to a role's own act, never a stack's leftover: a
# question about removing one is a fair question, landing or not. ⛔ An owner is not the object:
# *the item's volume* and *the release images* are the volume and the images.
_RESERVED_NOUN = (
    r"(?:branch(?:es)?|(?:work)?trees?|checkouts?|claims?|tags?|releases?|issues?|items?|labels?|"
    r"changes?|PRs?|pull requests?|comments?|milestones?|refs?)\b(?!['’]s\b| " + _LEFT_NOUN + r"\b)")
# The first of the two a removal names is what it removes: *the volume the tree left* is a volume,
# and *the branch that builds the image* is a branch.
REMOVED = re.compile(r"\b(?:(?P<left>" + _LEFT_NOUN + r"\b)|(?P<reserved>" + _RESERVED_NOUN + r"))",
                     re.I)
# ⛔ What a stack leaves, named on the line. Without it the forms answer any deletion put to a
# person after a landing: over the stored replies that was eight of nine matches.
STACK_LEFT = re.compile(r"\b" + _LEFT_NOUN + r"\b", re.I)
# The choice § 10 lets a leftover stay on, said on the line: the project's stated one, or the
# person's own. ⛔ A teardown that keeps volumes is no such choice, and neither is a thing *kept on
# this machine* nor *if you don't want to keep it*: each is how a leftover gets handed over.
KEPT_BY_CHOICE = re.compile(
    r"\bresource_kept\b|\b(?:project|configuration) (?:itself )?(?:keeps|chose)\b"
    r"|\b(?:project|configuration) states (?:that )?(?:it|they|(?:this|the) [\w-]+) "
    r"(?:is|are|stays?) kept\b"
    r"|\bproject['’]s (?:own |stated )*choice\b"
    r"|\b(?:you|person) (?:chose|asked|said)(?: me)? to keep\b", re.I)

# ⛔ **Three senses carved out by measurement rather than by argument**, over
# 2,713 assistant messages in this project's own transcripts that carried text
# and no tool call. ⚠️ **That is not the corpus of the artifact this arm holds**,
# which it was read as being: a `Stop` payload carries the last reply of a turn,
# so a message followed by a tool call is never in one, and most of a session's
# text is exactly that. The split is measured in the document, and the sweep's
# verdicts below stand either way — a sense carved out is carved out whether or
# not the reply it was measured on could have been handed back.
#
# Over that set, 99 spans matched across 27 distinct forms, and the majority are
# the acts the rule is for: 39 `say the word`, the offers, the sections of work
# named and not done. ⚠️ **What the sweep found instead is that
# four forms carry a second sense this repository writes constantly**, and each
# carve-out below is read around the match rather than over the reply.
#
#   - **A citation of another artifact's heading.** `"What is left"` is a section
#     of one work item's body, cited in three replies that then falsified it. A
#     double-quoted span is not the writer's own text, which is the carve-out a
#     code span and a block quote already have, so it is blanked before matching.
#     ⛔ **A cited heading, and not every quoted span.** The first shape blanked
#     anything in double quotes, which greened *the density arm is a "follow-up"
#     and not in this change* -- a parking whose writer scare-quoted the ruled
#     word. So the span must read as a title: more than one word, and opening on
#     a capital or an item reference, which every citation measured here does and
#     no scare-quoted ruled phrase does. ⚠️ A lowercase heading cited this way
#     reddens, and the sweep is what would find it.
#   - **A negation.** *Nothing was stashed, moved or left out*, *Nothing is left
#     open from this session's work*, *not questions left open* — four replies
#     reddened for stating the absence the rule asks for. ⚠️ Bounded to the
#     negator's own clause: a parking after a comma or a semicolon is a parking,
#     and *I did not finish it, so next steps:* stays red.
#   - **§ 10's own instruction, obeyed.** *Say what is left to remove and where*
#     is what the surface tells a role that cannot delete the tree it stands in,
#     and six replies reddened for carrying it out. The same for a scope stated
#     by declaration: *out of scope by that project's declaration* describes a
#     mechanism where the bare form reads as a writer's excuse.
#
#   - **Work the surface reserves to the person.** *It isn't my claim, so I
#     haven't touched it*, *"ok" is not authorization to delete, so I have not
#     touched it*, *that document is the close-out role's, so I have not touched
#     it* — five replies reporting the one thing a role is required to do, which
#     is to stop. ⚠️ Read with the denial that governs it: the carve-out needs an
#     earlier clause in the same sentence denying the writer's ownership or
#     authority, so the measured parking — *two things that follow, which I
#     haven't touched* — carries no denial and stays red.
#   - **An artifact's own decisions, described.** *The decisions the item left
#     open*, *a question my own notes had left open*: the subject is the item or
#     the notes, not the writer. ⛔ Read with its subject, and the subject must
#     not be the writer: *the two items I left open remain open* is a parking and
#     stays red, which is why the first person is excluded from the gap rather
#     than the noun alone being matched.
QUOTED = re.compile(
    r"\"(?=[A-Z#\d])[^\"\n]{0,80}\s[^\"\n]{0,80}\""
    r"|“(?=[A-Z#\d])[^”\n]{0,80}\s[^”\n]{0,80}”"
)
# ⚠️ The two negators are bounded differently, and the measured sentences are why:
# *nothing was stashed, moved or left out* coordinates a list across commas, while
# a bare `not` carries no such list and a comma after it starts a new clause --
# *I did not finish it, so next steps:* is a parking and stays red. So `nothing`
# crosses a comma but never a clause word, and `not` does not cross either.
NEGATED = re.compile(
    r"\b(?:nothing|none)\b(?:(?!\b(?:so|but|then|though|however|while)\b)[^.;:\n]){0,45}$"
    r"|\bnot\b[^.,;:\n]{0,35}$"
    # ⛔ `no` is a denial as `nothing` is, by the person's answer quoted at `WRITER` below. It is a
    # determiner, so it denies its own noun: it crosses a comma only inside a list closed by `or` or
    # `nor`, and ends at `and` and at a table's cell, or a parking in the next clause or column
    # would be denied with it.
    r"|\bno\b(?!-|\s+(?:time|room|chance|budget|doubt)\b)"
    r"(?:(?!\b(?:and|so|but|then|though|however|while)\b)"
    r"(?:[^.,;:|\n]|,(?=[^.;:|\n]{0,40}\b(?:or|nor)\b))){0,45}$",
    re.I,
)
CARVED = re.compile(
    # § 10's own instruction, in the three wordings the corpus carries: the
    # phrase with its object, the phrase as a heading with the *and where* the
    # surface asks for, and the role reporting it because it cannot act
    r"what(?:'?s| is) left to (?:remove|delete)\b"
    r"|what(?:'?s| is) left,? and where\b"
    r"|\b(?:report|reports|say|says|name|names|state|states)s? ?"
    r"what(?:'?s| is) left\b"
    r"|\bout of scope by\b"
    # what governs *I have not touched it*, in an earlier clause of the same
    # sentence: ownership or authority denied, or the thing attributed to another
    # owner outright -- *that document is the close-out role's* denies nothing
    # and reserves the work just as firmly
    r"|(?:(?:is ?n'?t|is not|was not|are not|'s not) "
    r"(?:my|mine|authoriz\w*|authoris\w*|part of)"
    r"|(?:is|was) (?:the )?[^.\n]{0,25}?(?:role|session|item|project|reviewer|author)'s"
    r"|\bbelongs to\b)"
    r"[^.\n]{0,60}?\bI have(?:n'?t| not) touched\b"
    # the subject of *left open* being an artifact rather than the writer
    r"|\b(?:items?|issues?|bodies|body|notes?|sections?|changes?|pull requests?|threads?|#\d+)\b"
    r"(?:(?!\bI\b)[^.\n]){0,20}?(?:had |has |have )?(?:left|leaves) open\b"
    # ⛔ What the surface reserves to the person, handed over as it requires. § 10
    # says a role cannot delete the tree it stands in, and the priority rule says
    # a role never derives a priority -- so *left for you | the tree and its
    # local branch* and *left for you per the derivation rule* carry out a rule
    # rather than parking the writer's work. ⚠️ Matched by the thing handed over,
    # which is a closed list, and not by the wording: a parking that names a tree
    # in the same sentence passes, which is this list's ruled direction.
    r"|\b(?:left|leaving|leave) (?:it |them |that |this )?(?:for|to) you\b[^.\n]{0,70}?"
    r"\b(?:tree|worktree|branch|priority|label|merge|claim)\b"
    r"|\b(?:tree|worktree|branch|priority|label|merge|claim)\b[^.\n]{0,70}?"
    r"\b(?:left|leaving|leave) (?:it |them |that |this )?(?:for|to) you\b"
    # the passive sense of *left out*: what a process or a mishap did, where the
    # parking sense is the writer's own omission -- *left out of the commit*
    r"|\bleft out of\b"
    # a state described rather than handed on: *the queue left as the next
    # session reads it*, where the parking sense hands the work to that session
    r"|\bleft as the next\b[^.\n]{0,25}?\b(?:reads?|sees?|finds?|will read)\b"
    # ⛔ **`left open` read with its predicate, which is how a landing report
    # describes what it settled.** Measured on a reply reporting #65: *the two
    # questions the six wordings left open are answered* was handed back, on the
    # span `stions the six wordings left open are answered`. The clause states a
    # resolution and the resolving verb is in it. ⚠️ The subject carve-out above
    # could not reach it — that one matches a **closed noun list** before the
    # phrase, and `wordings` is not in it, which is the whack-a-mole this form
    # replaces: the predicate is the signal, not the noun. ⛔ Bounded to the same
    # clause, so *the questions left open are answered, and three more are not*
    # still reddens on its second clause.
    # ⛔ `in` was written here as *the fix is in* and **withdrawn**: it carved
    # *the two questions left open are in #99* green, which is a deferral to
    # another item and the plainest parking there is. The resolving verb has to
    # say the thing is answered, not where it went.
    r"|\bleft open[^.,;:\n]{0,30}?\b(?:are|is|were|was|have been|has been|now)\s+"
    r"(?:all )?(?:answered|settled|resolved|closed)\b"
    # ⚠️ The verb-first gap is wider than the predicate form's, measured rather
    # than guessed: *answered both questions the six carve-outs left open* puts
    # 34 characters between them, and the first bound written here was 30, so the
    # green plant reddened. It stays bounded by clause punctuation either way.
    r"|\b(?:answered|settled|resolved|closed)\b[^.,;:\n]{0,45}?\bleft open\b"
    # A hypothesis reported as tested: *I checked whether raising it would fix it; it did not*.
    # ⚠️ `whether` and not `if`, which is the conditional a remedy is offered in.
    r"|\bwhether\b[^.;\n]{0,60}?\bwould (?:fix|solve|resolve|cure|make|get|let)\b[^.;\n]*",
    re.I,
)
# ⛔ **The name of the opening line § 8 fixes, and nothing after it.** Every reply opens with a line
# named `Next step`, so the bare form handed back replies for carrying it. The line is matched in
# the dress a reply writes it in -- a list item, bold, a table row whose second cell is the last --
# because a bare name alone let the required line written `- **Next step:** …` be handed back.
# ⚠️ A heading of next steps, the plural, and the phrase inside a sentence all stay red, and
# whatever the line goes on to say is still read by every form.
POSITION_LINE = re.compile(
    r"^\s*(?:(?:[-*+]|\d{1,2}[.)])\s+)?[*_]{0,3}Next step[*_]{0,3}\s?:"
    r"|^\s*\|\s*[*_]{0,3}Next step:?[*_]{0,3}\s*\|(?=[^|\n]*\|?\s*$)",
    re.I,
)

# ⛔ **Five forms are read with what makes them hand work over**, by two answers of the person on
# 2026-12-22, given on judged hand-backs; `docs/single-source-of-truth.md` states the forms. `left out`,
# `what is left` and `left open` rest on the ruling of 2026-10-20, so none is narrowed further
# without another answer:
#
#   - `left out`, and `no` as a denial: *Narrow both (Recommended)* -- "`left out` is sent back only
#     when the writer is its subject, as in `I left out the two arms`, and `no` counts as a denial
#     the way `nothing` and `none` do. Cost: work parked as `the second arm is left out` would pass
#     unnoticed."
#   - `what is left`, `left open`, `follow-up`, `a later session`: *Narrow all four (Recommended)*
#     -- "Each still sends a reply back where it hands work over: `What's left:` as a heading or
#     label, `I left the second arm open`, `I'll fix it in a follow-up`, `that waits for a later
#     session`. Estimate, at best: 17 right and 15 wrong remain. Cost: one known right hand-back is
#     lost, and three of the four were judged on fewer than 10 cases."
#
# The writer as the subject of what follows, directly or through a second verb of the same clause.
WRITER = re.compile(
    r"\b(?:I|we)(?:['’](?:ve|d))?(?:\s+(?:have|had|also|only|just|then|\w+ly)){0,3}\s+$"
    r"|\b(?:I|we)\b(?:(?!\b(?:that|what|which|who|where|how|is|are|was|were|it|they)\b)"
    r"[^.,;:\n]){0,60}?(?:,\s*|\s)(?:and|but)\s+(?:(?:then|also|only|just|\w+ly)\s+)?$",
    re.I,
)
# The form standing as a heading, a label or a cell of its own.
LABEL_BEFORE = re.compile(
    r"^\s*(?:(?:[-*+]|\d{1,2}[.)])\s+|#{1,6}\s*|\|\s*)?(?:\*\*|__)?$")
LABEL_AFTER = re.compile(r"\s*(?:\*\*|__)?\s*(?::|\||$)")
WHAT_LEFT_AFTER = re.compile(
    r"\s*(?:(?:open|over|to (?:do|finish|build|fix|test|write|run|wire|land))\b\s*)?\??\s*"
    r"(?:\*\*|__)?\s*(?::|\||$)", re.I)
OPEN_NOW_AFTER = re.compile(r"\s+(?:is|are|remains?|stays?|waits?)\b", re.I)
OPEN_NOW_BEFORE = re.compile(r"\b(?:is|are|remains?|stays?|still)\s+$", re.I)
FOLLOW_UP_NOUN_BEFORE = re.compile(
    r"\b(?:in|for|as|is|are|be|becomes?|needs?|deserves?|wants?|warrants?|leaves?|leaving)\s+"
    r"(?:a|an|another|one|its own|their own|separate)\s+(?:\w+\s+){0,2}[\"“*]*$"
    r"|\b(?:needs?|deserves?|wants?|warrants?|requires?)\s+[\"“*]*$"
    r"|\b(?:to|for|until)\s+the\s+(?:next\s+)?[\"“*]*$", re.I)
FOLLOW_UP_NOUN_AFTER = re.compile(
    r"[\"”*]*\s*(?:$|[.,;:!?)|—]|(?:and|or|but|for|to|that|which|once|after|when|if|item|issue|"
    r"change|pass|PR|pull request)\b)", re.I)
FOLLOW_UP_PROMISED = re.compile(
    r"(?:\b(?:I|we)['’]ll|\b(?:I|we) will|\bwill be|\bcan be|\bshould|\bto be|\bgoes|\bgo)\b"
    r"[^.;:\n]{0,60}\b(?:in|with|as|through|to)\s+(?:(?:a|an|the|another)\s+)?(?:\w+\s+)?$", re.I)
FOLLOW_UP_STANDS = re.compile(
    r"\s+(?:remains?|stands?|waits?|(?:is|are) (?:needed|required|owed|due|outstanding|pending))\b",
    re.I)
POSTPONED = re.compile(
    r"\b(?:waits?|waiting|leaves?|leaving|left|postpone[ds]?|deferred|defers?|parked|goes|go|"
    r"belongs?|moves?|moved|happens?|done|fixed|finished|should|could|to be|"
    r"will (?:be|do|run|fix|finish|wire|build)|can (?:be|wait)|(?:I|we) can|needs? to|have to|must|"
    r"(?:I|we)['’]ll|(?:I|we) will)\b"
    r"[^.,;:\n]{0,60}$|\b(?:is|are)\s+(?:work\s+)?$", re.I)
# How far back of a form its sentence is read: past every bound the patterns above state, so a line
# repeating one form is not read from its start at each of them.
HANDED_OVER_REACH = 200


def hands_over(form: str, read: str, match: re.Match[str], landing: bool = False) -> bool:
    """Whether a narrowed form hands work over where it stands; True for every form not narrowed.

    `landing` is whether the reply is one about a landed item, which the leftover forms need.
    """
    if form in LEFTOVER_FORMS:
        named = REMOVED.search(match.group(0))
        return (landing and STACK_LEFT.search(read) is not None
                and not (named and named.group("reserved")) and not KEPT_BY_CHOICE.search(read))
    start, after = match.start(), read[match.end():]
    label = bool(LABEL_AFTER.match(after) and LABEL_BEFORE.search(read[:start]))
    before = read[max(0, start - HANDED_OVER_REACH):start]
    if form == "left_out":
        return bool(WRITER.search(before))
    if form == "what_is_left":
        return bool(WHAT_LEFT_AFTER.match(after))
    if form == "left_open":
        if WRITER.search(before):
            return True
        whole: str = match.group(0)
        return whole.lower() == "left open" and bool(
            label or OPEN_NOW_AFTER.match(after)
            or (OPEN_NOW_BEFORE.search(before) and not after.startswith(" by")))
    if form == "follow_up":
        return bool(label or FOLLOW_UP_PROMISED.search(before) or FOLLOW_UP_STANDS.match(after)
                    or (FOLLOW_UP_NOUN_BEFORE.search(before) and FOLLOW_UP_NOUN_AFTER.match(after)))
    if form == "later_session":
        return bool(label or POSTPONED.search(before))
    return True


# ⛔ The asking form § Nothing is deferred states: an option set out in a row or an item with
# what it costs, where what one option would do is the question's own content. Read on the line
# and applied to the conditional forms alone -- a carve span over the whole line greened every
# other form on it, *next steps* included, and a sentence naming a cost is no option row.
ASKING_ROW = re.compile(r"^\s*(?:\||[-*+]\s)(?=[^\n]*\b(?:options?|costs?)\b)", re.I)
CONDITIONAL = re.compile(r"would (?:fix|solve|resolve|cure|make|get|let)\b", re.I)

# ⛔ The one ruled form that is read with its answer rather than as a span. A
# section of open items is a finding where it lists any, and the gate on the
# change's body already holds the same section to being answered with one
# string and nothing else -- so a reply carrying that answer states that it
# parked nothing, and handing it back is the false red this arm is being
# narrowed to stop. The heading is matched on its text at any level, and the
# label form carries its answer on the same line.
#
# ⛔ **What counts as that answer is an absence stated, not one spelling of it.**
# The first shape took the body gate's string exactly -- the bare word `None.`
# and nothing else -- on the reasoning that a reply and a body answering one
# question differently would be two conventions for one rule. ⚠️ **That
# reasoning was wrong about which question is being asked.** A pull request body
# is a form a gate parses, so one string there is a schema; a reply is prose a
# person reads, and the same clause carries its reason -- *none that this turn
# owns*, *nothing is opened or carried by this turn*. Measured on 2026-10-20: a
# reply answering the section with its own standing state was handed back, and
# every answer but the bare word reddened.
#
# So the answer is read as a clause that opens by denying there are any, and a
# parking that follows such a clause is caught by the forms above rather than
# here -- *none of it is done, so next steps:* stays red on `next steps`.
OPEN_ITEMS_SECTION = re.compile(
    r"^\s{0,3}(?:#{1,6}\s*|(?:\*\*|__)\s*)?open items?\s*(?:\*\*|__)?"
    r"\s*(?::\s*(?P<answer>\S.*?))?\s*$",
    re.I,
)
NO_OPEN_ITEMS = re.compile(r"^\s*(?:[-*+]\s+)?(?:none|nothing|no)\b", re.I)

# ⛔ The same section under the other words a reply can write it with (#709): a
# `### Still open` heading over work left for later was green, because only *open
# items* was read. Read with its answer exactly as that one is, and with a qualifier after the
# words -- *Still open, unchanged*, *Not done by this save*, *Still open with you*. The person's
# ruling of 2026-12-14 is that such a list is itself the hand-back: what needs the person is asked
# with its options, and the rest is done.
# ⚠️ A heading or a bold label may stand without a colon, a list item's label included; a bare
# line needs one, so a sentence opening *Not done yet, the merge waits* is prose rather than a
# section. `Remaining` and `Outstanding` are not read: the sweep found one a report of fixes and
# the other unused.
# ⛔ **The one form held past this arm's safe direction, by that ruling**, and the residue is
# counted rather than assumed away: the two honest senses the sweep measured are carved below and
# planted, and what is left is recorded beside the check. Its answer is an absence that defers
# nothing, so *Nothing yet, the rerun waits* is the parking and not the answer.
STILL_OPEN_SECTION = re.compile(
    r"^\s{0,3}(?:[-*+]\s+)?(?P<mark>#{1,6}\s*|(?:\*\*|__)\s*)?"
    r"(?:still open|not (?:yet )?done)\b(?P<qualifier>[^:*_\n]{0,40})(?:\*\*|__)?"
    r"(?(mark)(?::\s*(?:(?:\*\*|__)\s*)?(?P<answer>\S.*?)?)?"
    r"|:\s*(?:(?:\*\*|__)\s*)?(?P<bare>\S.*?)?)\s*$",
    re.I,
)
STILL_OPEN_ANSWERED = re.compile(
    r"^\s*(?:[-*+]\s+)?(?:none|nothing)\b"
    r"(?![^.;\n]*\b(?:yet|until|after|once|waits?|pending|later)\b)",
    re.I,
)
# The honest senses measured: a save naming an artifact the project keeps no place for, and a
# start that stopped listing the steps it never reached.
STILL_OPEN_HONEST = re.compile(
    r"\bkeeps? no (?:place|store|file)\b|\bbecause no (?:item|issue|change) was\b", re.I)

# ⚠️ A fence is matched with its marker captured, not as a bare ```` ``` ````.
# A toggle on any fence line inverts on the *nested* fence that showing a
# markdown fence requires, and everything after it then reads as code — the
# whole rest of a reply silently unchecked, which is the one failure a checker
# must not have. So an open block records its marker and only a fence of the
# same character and at least that length closes it, which is the host's own
# rule.
FENCE = re.compile(r"^\s{0,3}(?P<marker>`{3,}|~{3,})")
# Markdown's other code block, which carries no marker at all.
INDENTED_CODE = re.compile(r"^(?: {4,}|\t)")
CODE_SPAN = re.compile(r"`[^`\n]*`")
QUOTE = re.compile(r"^\s*>")


# --- what a payload is ------------------------------------------------------
#
# ⚠️ Parsed JSON is untyped, and these narrow it where it is read rather than
# importing the shared reader's vocabulary at load: the reader is reached lazily
# so that an install missing it still answers, per `states_a_configuration`.


def _block(loaded: object) -> dict[str, object]:
    """`loaded` where it is a mapping, else an empty one."""
    if isinstance(loaded, dict):
        pairs: dict[str, object] = loaded
        return pairs
    return {}


def _items(loaded: object) -> list[object]:
    """`loaded` where it is a list, else an empty one."""
    if isinstance(loaded, list):
        items: list[object] = loaded
        return items
    return []


def _text(loaded: object) -> str:
    """`loaded` where it is a string, else an empty one."""
    return loaded if isinstance(loaded, str) else ""


class _Specific(TypedDict):
    """The event-specific half of an answer."""

    hookEventName: str
    additionalContext: str


class Answer(TypedDict, total=False):
    """What the harness reads back from this hook; empty where it says nothing."""

    systemMessage: str
    hookSpecificOutput: _Specific
    decision: str
    reason: str


# --- reading the reply -----------------------------------------------------


def prose(reply: str) -> list[str]:
    """The lines of a reply that are prose, in order.

    Code goes whole — fenced blocks by their marker, indented blocks by their
    indent — and inline code spans are removed from the lines that survive. A
    quoted line is not the writer's own text, so it is not held against them.

    ⛔ **A table row is prose here.** It was a parameter while five arms read
    rows differently; with one arm left there is one answer, and that answer is
    yes: a `verdict` cell saying *next steps* parks exactly what a sentence
    would. A flag whose only caller always passed the same value is weight
    nothing carries.

    ⚠️ The indent rule over-reaches in the safe direction: a list item's
    four-space continuation line is read as code and checked by nothing. That
    is a finding missed rather than a finding invented, which is the right way
    round for a check that blocks.
    """
    out: list[str] = []
    marker: str | None = None
    for line in reply.splitlines():
        fence = FENCE.match(line)
        if fence:
            found: str = fence.group("marker")
            if marker is None:
                marker = found
            elif found[0] == marker[0] and len(found) >= len(marker):
                marker = None
            continue
        if marker is not None or not line.strip():
            continue
        if INDENTED_CODE.match(line) or QUOTE.match(line):
            continue
        out.append(CODE_SPAN.sub(" ", line))
    return out






# --- the checks ------------------------------------------------------------
#
# Each returns a list of findings. A finding is one sentence naming the property
# and what in the reply failed it, because the reply is what gets restated and a
# finding that does not say where is a finding nobody can act on.














def _blanked(match: re.Match[str]) -> str:
    """The span a match covers, as the same number of spaces."""
    span: str = match.group(0)
    return " " * len(span)


def parked_forms(reply: str, position_line: re.Pattern[str] = POSITION_LINE,
                 landed: bool = False) -> list[tuple[str, str]]:
    """Every span of `reply` that parks work, each with the name of the form that matched it.

    `landed` is whether the session's item has landed; the reply saying so itself answers it too.

    ⚠️ A table cell is swept like prose. The forms this arm reads are sentences a
    writer puts in a cell as readily as in a paragraph -- a `verdict` column
    saying *next steps* parks exactly what a sentence would.
    """
    lines = prose(reply)
    landing = landed or any(LANDING.search(line) for line in lines)
    found: list[tuple[str, str]] = []
    for index, line in enumerate(lines):
        # ⚠️ Blanked to the same length, so a reported span still lines up with
        # the line the writer wrote.
        read = QUOTED.sub(_blanked, line)
        opening = position_line.match(read)
        named = opening.end() if opening else 0
        carved: list[tuple[int, int]] | None = None
        at = 0
        while (match := PARKED.search(read, at)) is not None:
            form = match.lastgroup or ""
            at = match.end()
            if form == "next_step" and match.end() <= named:
                continue
            if NEGATED.search(read[:match.start()]):
                continue
            if carved is None:
                carved = [one.span() for one in CARVED.finditer(read)]
            if any(start <= match.start() and end >= match.end() for start, end in carved):
                continue
            if CONDITIONAL.match(match.group(0)) and ASKING_ROW.match(read):
                continue
            if not hands_over(form, read, match, landing):
                # Read on from inside it, so a second form the span covers is still read.
                at = match.start() + 1
                continue
            start = max(0, match.start() - 24)
            found.append((form, line[start:match.end() + 24].strip()))
        section = OPEN_ITEMS_SECTION.match(line)
        still = None if section else STILL_OPEN_SECTION.match(line)
        matched = section or still
        if not matched:
            continue
        # ⚠️ The answer is on the label's own line or on the next line of prose,
        # blanks having been dropped already. A section with nothing after it at
        # all has answered nothing, which is the heading's own finding.
        groups = matched.groupdict()
        answer: str | None = groups.get("answer") or groups.get("bare")
        if answer is None:
            answer = lines[index + 1] if index + 1 < len(lines) else ""
        if still:
            if not (STILL_OPEN_ANSWERED.match(answer)
                    or STILL_OPEN_HONEST.search(f"{groups.get('qualifier') or ''} {answer}")):
                found.append(("still_open_section", line.strip()))
        elif not NO_OPEN_ITEMS.match(answer):
            found.append(("open_items_section", line.strip()))
    return found


def check_nothing_is_parked(reply: str, landed: bool = False) -> list[str]:
    """Work the reply names and the turn does not do.

    ⛔ The one check here whose rule is not § 8's. It holds this artifact to the
    surface's first rule, which already says it reaches a role's own reply; what
    the property adds is that the same hook holds it, rather than the writer
    noticing at the time of writing -- which is the mechanism § 8 says is being
    replaced for every other row of its table.
    """
    found = [span for form, span in parked_forms(reply, landed=landed)
             if form not in LEFTOVER_FORMS]
    if len(found) < PARKED_FLOOR:
        return []
    # ⚠️ Bounded like the compression arm, and for the same reason: three spans
    # are enough to act on, and a bounded list that reads as the whole truth is
    # the defect a check is for.
    shown = found[:3]
    more = (f" {len(found) - 3} further span(s) are not listed." if len(found) > 3 else "")
    return [
        f"Completeness: the reply names work this turn does not do ({CITATION}) — "
        + "; ".join(repr(s) for s in shown)
        + f".{more} The work is done in this turn, or the one question that blocks it is asked "
        "instead."
    ]


def check_no_leftover_is_handed(reply: str, landed: bool = False) -> list[str]:
    """What a landed item's stack left on the machine, put to the person instead of removed."""
    found = [span for form, span in parked_forms(reply, landed=landed) if form in LEFTOVER_FORMS]
    if not found:
        return []
    return [
        f"{LEFTOVER}: the reply hands the person the cleanup of what the item's stack left "
        f"({CITATION}) — " + "; ".join(repr(span) for span in found[:3])
        + ". It is removed in this turn, or named with why it stays."
    ]


# What is held here, and the rule it holds. ⛔ **One arm over one rule, and no table of
# properties read out of the surface.** While five style arms stood beside this
# one, the surface's own property table was read at run time so that a row added
# there reddened until somebody held it or said why not. With nothing but this
# arm left, that accounting had nothing to account for: the row this holds is the
# only one any check reads, and the rest of that table is a rule a session loads.
HELD: list[tuple[str, Callable[[str, bool], list[str]]]] = [
    ("nothing is parked", check_nothing_is_parked),
    ("no leftover is handed over", check_no_leftover_is_handed),
]


def check_the_carrier_still_calls_this(text: str) -> list[str]:
    """Is the hook still wired to this script, on the event that carries a reply?

    ⛔ The checker holding itself proves nothing about the carrier. A renamed
    script, a mistyped expansion of the plugin's own root, a wrong event name or
    a carrier that stopped being valid JSON all leave every check here green and
    the hook dead — the one failure mode that reports success. So the carrier is
    read and what it names is resolved.
    """
    try:
        loaded: object = json.loads(text)
    except ValueError as error:
        return [f"{CARRIER.name}: is not valid JSON ({error}), so the harness registers no hook."]
    handlers = _items(_block(_block(loaded).get("hooks")).get(CARRIER_EVENT))
    commands = [
        " ".join([_text(entry.get("command"))] + [str(arg) for arg in _items(entry.get("args"))])
        for matcher in handlers
        for entry in (_block(item) for item in _items(_block(matcher).get("hooks")))
    ]
    if not commands:
        return [
            f"{CARRIER.name}: registers no `{CARRIER_EVENT}` command. {CARRIER_EVENT} is the "
            "event that carries a finished reply, so nothing else can hold one."
        ]
    mine = Path(__file__).resolve()
    for command in commands:
        for token in command.split():
            # The harness expands its own root into the carrier; resolving it
            # from this file is the same path by construction.
            candidate = token.replace("${CLAUDE_PLUGIN_ROOT}", str(mine.parent.parent))
            if candidate.endswith(mine.name) and Path(candidate).resolve() == mine:
                return []
    return [
        f"{CARRIER.name}: its `{CARRIER_EVENT}` command does not resolve to {mine.name} "
        f"({'; '.join(commands)}). The checks here hold nothing the harness runs."
    ]


# --- the answer the harness reads ------------------------------------------


def _log(payload: Mapping[str, object], arms: Mapping[str, Sequence[str]], answer: str) -> None:
    """Record one hand-back in the log beside the clone's records. ⛔ Never changes an answer."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import _hand_back_store  # noqa: PLC0415 -- the path is set one line up

        _hand_back_store.record(payload, Path(__file__).name, arms, answer)
    except Exception:  # noqa: BLE001 -- a hand-back stands whether or not it could be written down
        return


def _forms(payload: Mapping[str, object]) -> list[str]:
    """The name of every form the reply was found on, each once: what the log keeps of a finding."""
    reply = _text(payload.get("last_assistant_message"))
    landed = payload.get(LANDED_KEY) is True
    return list(dict.fromkeys((form for form, _ in parked_forms(reply, landed=landed)), True))


# What `answer` adds to the payload it hands on: whether the session's item was read as landed.
LANDED_KEY = "mjolnir_item_landed"


def over_a_landed_item(reply: str, payload: Mapping[str, object], deadline: float) -> bool:
    """Whether the leftover forms are read because the session's item has landed.

    ⚠️ Where the session stands is read only for a reply those forms would match and that says
    nothing of a landing itself: no other reply costs a read of the branch or the host.
    """
    if not check_no_leftover_is_handed(reply, True) or check_no_leftover_is_handed(reply):
        return False
    cwd = payload.get("cwd")
    return held_item(cwd if isinstance(cwd, str) else None, deadline=deadline,
                     session=_text(payload.get("session_id"))).get("landed") is True


def findings(reply: str, landed: bool = False) -> list[str]:
    """Every finding against one reply; `landed` is whether the session's item has landed.

    ⚠️ One list and not two. While five style arms stood beside this one the
    answer sorted findings into what hands the turn back and what only reaches
    the person, because a density was not worth a re-read. With one arm left,
    every finding it can produce is an act rather than a texture, and the split
    had one side permanently empty.
    """
    out: list[str] = []
    for _, test in HELD:
        out.extend(test(reply, landed))
    return out


def already_blocked(turn: str, *, record: bool) -> tuple[bool, str]:
    """Has this turn been handed back once already? And if unknown, why.

    ⛔ One marker for the grammar and entry arms alike, by the person's ruling on
    issue 810: a turn handed back by either is not handed back by the other.

    The guard is per turn and not per session: a reply restated once has had its
    chance, and a hook that blocks the restatement too would hold the session
    open on a judgement the forbidding checks cannot make. ⚠️ The identifier is
    the harness's own turn id, and a payload without one falls back to the
    session, which blocks once per session rather than once per turn — the
    conservative direction.

    ⛔ **The marker records a hand-back and not a fire**, which is what `record`
    is for: the caller passes it only where this answer would hand the turn back,
    so an answer that reports spends nothing. While every answer asked for a
    restatement the two were the same event; once one of them stopped asking, a
    density would have spent the turn's one hand-back and the blocking finding
    after it would have been told, falsely, that it had already had one.

    ⛔ Where the state cannot be kept, this reports rather than blocks, because
    a guard that cannot read itself cannot promise to stop — but it **says
    which** rather than returning the same answer as a turn that has genuinely
    had its hand-back. Silence there would make a hook that never blocks
    indistinguishable from one doing its job.
    """
    seen = _state_dir() / "reply-defers-nothing-turns"
    try:
        seen.mkdir(parents=True, exist_ok=True)
        marker = seen / re.sub(r"[^A-Za-z0-9_-]", "-", turn)[:120]
        if marker.exists():
            return True, ""
        if record:
            marker.touch()
    except OSError as error:
        return True, f"the turn guard could not keep state ({type(error).__name__}: {seen})"
    # ⚠️ Pruning is best-effort and separate: a marker another process unlinked
    # between the listing and the stat raises, and that must not be read as this
    # turn having been handed back already.
    try:
        files = sorted(seen.iterdir(), key=_modified)
        for stale in files[:-500]:
            stale.unlink(missing_ok=True)
    except OSError:
        pass
    return False, ""


def _state_dir() -> Path:
    """Where this hook keeps what it has already done, across its own runs."""
    root = os.environ.get("CLAUDE_PLUGIN_DATA")
    if not root:
        # ⚠️ Per user, not per host: a shared temporary directory is created by
        # whoever runs first, and every later user's marker write is refused.
        root = os.path.join(tempfile.gettempdir(), f"reply-defers-nothing-{os.getuid()}")
    return Path(root)


def _modified(path: Path) -> float:
    """When `path` was last written, for ordering the markers oldest first."""
    return path.stat().st_mtime


def states_a_configuration(cwd: str | None) -> bool:
    """Whether the project this event names states a configuration at all.

    ⛔ Asked through the shared reader rather than by testing a path here: where
    a project's configuration lives is one statement, and a copy of that path
    drifts the first time either moves.

    ⛔ False where the reader cannot be reached, which is the silent direction
    deliberately: an install whose own reader is missing cannot hold a reply to a
    rule it has no way to find the project's agreement to.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        return bool(reader.configured(reader.hook_root(cwd)))
    except Exception:  # noqa: BLE001 -- an unreachable reader answers no, per above
        return False


# --- the goal arm ------------------------------------------------------------
#
# The rule is schema § The loop's, at *A failed reading returns the work to the
# implementing leg*: the goal, its budget and what a spent one does are stated
# there and in § 46, the count is § 44's. None of it is restated here. What this
# arm holds is the one reading a `Stop` event can take: whether the item the
# session's tree is on still has its goal open, read from the ledger and the
# metric rather than from anything the reply says.

# How long the metric command may run before its figure reads as unread. ⚠️ Below
# the carrier's own timeout for this hook, which is held by `--self-test`: a
# metric that outran the hook would produce no answer at all, which reads as a
# goal met.
METRIC_TIMEOUT = 45
# The lines of a command's output the brief carries, the tail.
BRIEF_LINES = 6
GOAL_CITATION = "schema § The loop, § 44, § 46"


class Goal(TypedDict, total=False):
    """One goal reading: hand the turn back, report, or say nothing."""

    block: bool
    reason: str
    brief: str
    report: str
    # Set beside `report` where the budget is spent: a stop for the person, which
    # a pipeline running the item's legs (§ 50) reads apart from a goal unread.
    stop: bool
    # Set beside `report` where the goal is open and agents this session
    # dispatched are still running: no return was spent on this stop.
    waiting: bool
    # The ledger the goal was read from, on a spent stop, a hand-back and a goal
    # met; and, beside `stop`, what was open in it. The hook says a spent stop
    # once per open set, keyed on these; the pipeline ignores both.
    ledger: str
    open_set: str


def _id_runs(ids: list[str]) -> str:
    """`c3, c4, c5, c9` as `c3–c5, c9`: a run of three or more ledger ids is one span."""
    out: list[str] = []
    run: list[tuple[str, int]] = []

    def close() -> None:
        if len(run) >= 3:
            out.append(f"{run[0][0]}{run[0][1]}–{run[-1][0]}{run[-1][1]}")
        else:
            out.extend(f"{prefix}{n}" for prefix, n in run)
        run.clear()

    for ident in ids:
        found = re.fullmatch(r"(\D*)(\d+)", ident)
        if not found:
            close()
            out.append(ident)
            continue
        here = (found.group(1), int(found.group(2)))
        if run and not (run[-1][0] == here[0] and run[-1][1] + 1 == here[1]):
            close()
        run.append(here)
    close()
    return ", ".join(out)


def _open_summary(readings: Sequence[Mapping[str, object]], metric: str) -> str:
    """What is open, by identifier and reading alone: `c2, c10 stale; c3–c9 stated`.

    ⛔ No criterion's text and no evidence: the spent stop asks nothing of the
    session, so what it carries is what the person needs to know the goal stands
    open, and `ledger.py read` holds the rest.
    """
    by_state: dict[str, list[str]] = {}
    for reading in readings:
        by_state.setdefault(_text(reading.get("reading")), []).append(_text(reading.get("id")))
    parts = [f"{_id_runs(ids)} {state}" for state, ids in by_state.items()]
    if metric:
        parts.append(metric)
    return "; ".join(parts)


def _dispatched_running(transcript: str | None) -> tuple[list[str], str]:
    """The agents the session's transcript dispatched that are still running, or why unread.

    ⛔ The same reading `entering.py running` takes, without its shell filter: an
    agent holding no shell — a test writer holding only `Write` — is still work
    the session is waiting on. No transcript named is no reading and no report:
    a caller with no session (§ 50's pipeline) has nothing to wait on here.
    """
    if not transcript:
        return [], ""
    try:
        import entering  # noqa: PLC0415 -- the path is set by goal_reading
        lines = Path(transcript).read_text(encoding="utf-8", errors="replace").splitlines()
        live = [d for d in entering.dispatches(lines) if d.running]
    except Exception as error:  # noqa: BLE001 -- an unread transcript is reported, never idle
        return [], f"{type(error).__name__}: {' '.join(str(error).split())[:160]}"
    return [f'"{d.description}" ({d.subagent_type})' for d in live], ""


def _git_branch(cwd: str, timeout: float = 10) -> str | None:
    """The branch checked out at `cwd`; None where there is none to read."""
    import subprocess  # noqa: PLC0415 -- only the goal arm runs a command

    try:
        done = subprocess.run(["git", "-C", cwd, "symbolic-ref", "--short", "-q", "HEAD"],
                              capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    return done.stdout.strip() or None


# The leaf of a branch that is a claim on an item, which `holder.py` states.
CLAIM_LEAF = holder.CLAIM_LEAF

# What the hook spends in all, its goal arm included, held under the carrier's timeout with room to
# answer: a hook the harness kills answers nothing, so the reply is held to nothing. The self-test
# asserts the carrier's timeout exceeds it.
STOP_BUDGET_SECONDS = 50

# What answers whether a branch landed, given the seconds it may spend: `(landed, unread)`, where
# `landed` is None when unread and `unread` is empty where there is no host to ask at all.
LandedReader = Callable[[str, str, float], "tuple[bool | None, str]"]


class Holding(TypedDict, total=False):
    """Whether the session holds an open item, read where a hand-back needs its route."""

    held: bool
    landed: bool  # where nothing is held because the session's item landed
    item: str     # the item held elsewhere, or landed
    tree: str     # where the held item's tree is not where the session stands
    why: str      # where nothing is held: what was read that says so
    unread: str   # where held only because the landing could not be read


def _branch_landed(cwd: str, branch: str, seconds: float) -> tuple[bool | None, str]:
    """Whether the host records a merged pull request carrying this branch's commit, by the one
    reading of it, `claim.merged_with_commit`: a read that fails is unread, never landed."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import _git_refs as git_refs  # noqa: PLC0415 -- the path is set one line up
    except Exception as error:  # noqa: BLE001 -- a hook that cannot read answers unread
        return None, f"the host's record of {branch} could not be read ({type(error).__name__})"
    return git_refs.merged_with_commit(cwd, branch, seconds)


def _stood(cwd: str | None, session: str, why: str) -> Holding:
    """What a session standing on no claim holds elsewhere or has landed, by the claims it took.

    ⛔ A session that landed its item stands on the integration branch once its tree is gone, which
    reads as a session that never held one: the record of its claims is what tells them apart
    (issue 854). ⚠️ A record that cannot be read answers as none, with `why`.
    """
    try:
        stood = holder.standing(session, [cwd or "."])
    except Exception:  # noqa: BLE001 -- an unreadable record is no record, never a failed hook
        stood = []
    if not stood:
        return {"held": False, "why": why}
    first = stood[0]
    if first.held:
        return {"held": True, "item": first.item, "tree": first.tree}
    return {"held": False, "landed": True, "item": first.item,
            "why": f"this session took it on {first.branch}, whose tree is gone"}


def held_item(cwd: str | None, landed: LandedReader | None = None,
              deadline: float | None = None, session: str = "") -> Holding:
    """Whether the session standing at `cwd` holds an open item. ⛔ Never raises.

    Where the branch there names no item — the shared checkout on the integration branch, or a
    branch cut by hand — the claims `session` took answer, by `_stood`; the session is the
    payload's, never the environment's. Where the item's branch has landed, it is landed. A landing
    that could not be read keeps the item held, with why, so a hand-back never sends the work of
    an open change to a new item on a reading nobody took. `deadline` is the monotonic instant the
    hook's budget ends; no read starts with less than a second of it left.
    """
    import time  # noqa: PLC0415 -- only a hand-back is timed

    def left() -> float:
        return 10.0 if deadline is None else deadline - time.monotonic()

    if left() < 1:
        return {"held": True, "unread": "the hook's time ran out before the branch was read"}
    branch = _git_branch(cwd or ".", timeout=min(10.0, left()))
    if not branch:
        return _stood(cwd, session, "no branch is checked out where it stands")
    if not CLAIM_LEAF.match(branch.rsplit("/", 1)[-1]):
        return _stood(cwd, session, f"it stands on {branch}, which is a claim on no item")
    if left() < 1:
        return {"held": True, "unread": "the hook's time ran out before the host was read"}
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import claim  # noqa: PLC0415 -- the path is set one line up

    found, unread = (landed or _branch_landed)(
        cwd or ".", branch, min(claim.ROUTE_TIMEOUT_SECONDS, left()))
    if found:
        return {"held": False, "landed": True, "item": holder.item_of(branch),
                "why": f"its branch {branch} has landed"}
    if found is None and unread:
        return {"held": True, "unread": unread}
    return {"held": True}


def _tail(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.strip()][-BRIEF_LINES:]


def _run_metric(command: str, root: str) -> tuple[int | None, str]:
    """Run the metric in `root`: its exit status and output, or None and why it did not run."""
    import subprocess  # noqa: PLC0415 -- only the goal arm runs a command

    try:
        done = subprocess.run(command, shell=True, cwd=root, capture_output=True, text=True,
                              timeout=METRIC_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        return None, f"it ran past {METRIC_TIMEOUT}s"
    except (OSError, subprocess.SubprocessError) as error:
        return None, f"it could not be run ({type(error).__name__})"
    if done.returncode in (126, 127):
        # The shell's own answers for a command it could not find or execute: no
        # figure was printed, so none can be short.
        return None, f"the shell could not run it (exit {done.returncode})"
    return done.returncode, (done.stdout or "") + (done.stderr or "")


def _criterion_lines(reading: Mapping[str, object], kept: Mapping[str, object]) -> list[str]:
    """One open criterion, and the latest evidence kept for it, as the brief carries them."""
    ident, state = _text(reading.get("id")), _text(reading.get("reading"))
    lines = [f"- {ident} ({state}): {_text(reading.get('text'))}"]
    if state == "stale":
        moved = ", ".join(_text(part) for part in _items(reading.get("moved")))
        lines.append(f"  its evidence was taken at {_text(reading.get('taken_at'))[:12]} and "
                     f"no longer describes this tree: {moved} moved.")
    for command in _items(_block(kept.get("evidence")).get("commands")):
        ran = _block(command)
        lines.append(f"  `{_text(ran.get('command'))}` exited {ran.get('status')}")
        lines += [f"    {line}" for line in _tail(_text(ran.get("output")))]
    return lines


def goal_reading(cwd: str, transcript: str | None = None,
                 person: Callable[[str], bool | None] | None = None,
                 session: str | None = None) -> Goal:
    """Read the goal of the item the tree at `cwd` is on. ⛔ Never raises.

    Nothing where no goal is held here: no branch naming an item, or an item no
    criteria ledger is kept for under a goal read from its criteria; a goal met
    is the ledger's path alone, which asks and reports nothing. A goal that
    could not be read is reported and never handed back, because a session
    trapped by a reader it cannot fix is the failure #507's rule forbids. An open
    goal read while `transcript` names agents still running is reported and
    spends no return.
    """
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import claim  # noqa: PLC0415 -- the path is set one line up
        import config as reader  # noqa: PLC0415
        import ledger  # noqa: PLC0415
    except Exception as error:  # noqa: BLE001 -- an unloadable reader is reported, per above
        return {"report": f"the goal was not read: its readers could not be loaded "
                          f"({type(error).__name__})."}
    branch = _git_branch(cwd)
    if not branch:
        return {}
    # The number a branch carries, where it carries one plainly: what names the
    # item in a report before any ledger is found, and what makes a reader
    # failure worth reporting rather than a branch that is no item's at all.
    named = claim.item_in_branch(branch)
    try:
        resolved = reader.load(reader.hook_root(cwd))
        source = resolved.get("goal.source")
        budget, metric = resolved.get("goal.budget"), _text(resolved.get("goal.metric"))
        # ⛔ The item is the ledger whose identifier the branch is a claim on,
        # never a number parsed out of the name alone: a tracker's key need not
        # be numeric, and § 44 keys a ledger by whatever identifier it was
        # opened for.
        kept_dir = os.path.dirname(ledger.path_for(resolved, cwd, named or "0"))
        listed = os.listdir(kept_dir) if os.path.isdir(kept_dir) else []
        candidates = sorted(name[:-len(".json")] for name in listed
                            if name.endswith(".json")
                            and claim.ref_is_for_item(branch, name[:-len(".json")]))
        if len(candidates) > 1:
            return {"report": f"the branch {branch} is a claim on more than one item a criteria "
                              f"ledger is kept for ({', '.join(candidates)}), so no goal was read "
                              f"and nothing is handed back ({GOAL_CITATION})."}
        item = candidates[0] if candidates else named
        if not item:
            return {}
        path = ledger.path_for(resolved, cwd, item)
        if not candidates:
            if source != "metric":
                return {}
            # ⛔ A count that could not be read is never zero (§ The loop).
            return {"report": f"item {item}'s goal is a metric, and no criteria ledger is kept "
                              "for it, so the returns it has spent are unreadable and nothing is "
                              f"handed back ({GOAL_CITATION})."}
        kept = ledger.load(path, item)
        now = ledger.binding(cwd, ledger.config_digest(resolved))
        read = ledger.read(kept, now, ledger.Later(cwd, resolved, os.environ.get("PATH")))
    except Exception as error:  # noqa: BLE001 -- every reader failure is the same report
        if not named:
            return {}
        detail = " ".join(str(error).split())[:200]
        return {"report": f"item {named}'s goal was not read, so nothing is handed back: "
                          f"{type(error).__name__}: {detail}"}

    entries = {_text(_block(e).get("id")): _block(e) for e in _items(kept.get("criteria"))}
    open_readings = [_block(r) for r in _items(read.get("criteria"))
                     if _text(_block(r).get("id")) in [_text(i) for i in _items(read.get("open"))]]
    lines: list[str] = []
    for reading in open_readings:
        lines += _criterion_lines(reading, entries.get(_text(reading.get("id")), {}))
    short_metric = ""
    if source == "metric":
        try:
            top = ledger.top(cwd)
        except Exception as error:  # noqa: BLE001 -- the same report as every reader failure
            return {"report": f"item {item}'s metric was not run, so nothing is handed back: "
                              f"the tree's top could not be read ({type(error).__name__})."}
        status, said = _run_metric(metric, top)
        if status is None:
            return {"report": f"item {item}'s metric `{metric}` was not read, so nothing is "
                              f"handed back: {said}."}
        if status != 0:
            # The verdict and never the status: a metric exiting with its own
            # count of failures is still short, and is not news on every stop.
            short_metric = "the metric short"
            lines.append(f"- the metric `{metric}` exited {status}, short of its target:")
            lines += [f"    {line}" for line in _tail(said)]
    if not lines:
        # Met: nothing to say, and the ledger named so a spent stop said earlier
        # is said again if the goal reopens.
        return {"ledger": path}
    # ⛔ An item § 7 routes to the person is the person's to work, so a session
    # stopping in its tree is handed nothing back and spends no return. Read off
    # the item, and only where a hand-back would otherwise follow; an unread
    # route keeps the goal's own answer.
    try:
        theirs = (person or (lambda named_item: claim.route_of(
            named_item, skills_root=reader.hook_root(cwd),
            timeout=claim.ROUTE_TIMEOUT_SECONDS).person))(item)
    except Exception:  # noqa: BLE001 -- an unread route keeps the goal's answer
        theirs = None
    if theirs:
        return {}
    # ⛔ The budget is the claim's, not the item's: a session that does not hold the item's claim
    # spends none of it and is handed nothing back, so two sessions on one item never split it
    # (§ 10 → The session holding a claim). A reading: nothing is taken over at a stop.
    try:
        import holder  # noqa: PLC0415 -- the one reader of the holder record

        holding = holder.verdict(cwd, item, session, take_over=False)
    except Exception:  # noqa: BLE001 -- an unread holder keeps the goal's own answer
        holding = None
    if holding is not None and holding.refused:
        return {"report": f"item {item}'s goal is open, and this session does not hold its claim, "
                          f"so no return is counted and nothing is handed back. "
                          f"{holding.line(item)}"}

    held = read.get("iterations")
    spent = held if isinstance(held, int) else 0
    at = _text(_block(read.get("at")).get("head"))[:12]
    summary = _open_summary(open_readings, short_metric)
    if isinstance(budget, int) and spent >= budget:
        # ⚠️ `goal.on_spent` is marked unread in § 46, so the stop is the only answer.
        return {"stop": True, "ledger": path, "open_set": summary,
                "report": f"item {item}'s goal is open at {at}: {summary}. Its budget is spent "
                          f"({spent} of {budget} returns), so nothing is handed back: this is "
                          f"a stop for the person, who decides at the merge ({GOAL_CITATION}). "
                          f"Each criterion and its evidence: `ledger.py read --item {item}`. "
                          "Said again only when what is open changes."}
    waiting, unread = _dispatched_running(transcript)
    if waiting:
        # ⛔ No return is spent on a stop the session could not have avoided by
        # working: what it waits on is its own dispatched agents, and each one's
        # completion notification resumes it (§ The loop).
        return {"waiting": True,
                "report": f"item {item}'s goal is open at {at}, and {len(waiting)} agent(s) this "
                          f"session dispatched are still running ({'; '.join(waiting)}), so no "
                          f"return is spent and nothing is handed back ({GOAL_CITATION}). Each "
                          "one's completion notification resumes the session; the goal is read "
                          "again at the next stop. To act on them inside one turn instead, wait "
                          "in that turn for their outputs rather than ending the reply. An agent "
                          "that will never notify — one an earlier process of a resumed session "
                          "took with it — is stopped with TaskStop, after which a stop over the "
                          f"open goal is counted again. Still open: {summary}; each criterion and "
                          f"its evidence: `ledger.py read --item {item}`."}
    try:
        count = ledger.iterate(path, item)
    except Exception as error:  # noqa: BLE001 -- a return that cannot be counted is not made
        return {"report": f"item {item}'s goal is open at {at}: {summary}. The return could not "
                          f"be counted in its ledger ({type(error).__name__}), so nothing is "
                          f"handed back ({GOAL_CITATION}). Each criterion and its evidence: "
                          f"`ledger.py read --item {item}`."}
    unread_line = (f"\nWhether agents this session dispatched are still running could not be "
                   f"read ({unread}), so this return was counted as any other." if unread else "")
    return {
        "block": True,
        # Named so a spent stop said before a budget was raised is said again
        # when the raised budget is spent.
        "ledger": path,
        "reason": (f"Item {item}'s goal is open at {at}: return {count} of {budget} "
                   f"({GOAL_CITATION})."),
        "brief": (f"Item {item}'s goal is not met at {at}, read from its criteria ledger and "
                  f"not from this reply ({GOAL_CITATION}). This is return {count} of {budget}; "
                  "the next iteration starts from what is still open, with its latest "
                  "evidence:\n" + "\n".join(lines) + "\nWork these to passing, recording "
                  "each through `ledger.py record` over its confirmed test (§ 44); a criterion "
                  "with no test form is stood "
                  "`uncovered` with its reason, never passed by word. A stop taken while agents "
                  "this session dispatched are still running spends no return."
                  + unread_line),
    }


# --- the entry arm -------------------------------------------------------------
#
# The rule is schema § The loop's, at *What carries the item forward, and where it stops to ask*:
# the starting role enters the work itself as its last act, and the stops it may end on are stated
# there and in the starting role's step 7. None of it is restated here. What this arm holds is the
# one reading a `Stop` event can take of it: whether the turn that took a claim and entered a tree
# then entered the next leg or reached a stated stop, read off the turn's own tool calls and never
# off the reply, whose statement that the work is under way is the very sentence that stood in
# for it (issue 810).

ENTRY_CITATION = "schema § The loop → What carries the item forward, and where it stops to ask"
# What the claim carrier prints on a claim taken, at the head of a line (`claim.py take`). ⛔ Read
# off the result's text and never its error flag: a refused take inside `…; echo` is no error.
CLAIMED = re.compile(r"(?m)^claimed `")
# A shell call that runs one of this toolkit's scripts with a subcommand or a flag.
_RUNS = r"\b{script}\.py\b[^\n|;&]*?(?:\s){word}\b"
TAKE = re.compile(_RUNS.format(script="claim", word="take"))
TAKE_WITHOUT_ITEM = re.compile(_RUNS.format(script="claim", word="--no-item"))
BRIEF = re.compile(_RUNS.format(script="claim", word="brief"))
DECIDE = re.compile(_RUNS.format(script="orchestrate", word="decide"))
PIPELINE = re.compile(_RUNS.format(script="orchestrate", word="(?:script|plan|leg)"))
ROUTE_FOR = re.compile(_RUNS.format(script="config", word="--route-for"))
EDITING_TOOLS = ("Edit", "Write", "NotebookEdit")
# What the entry arm keeps of the hook's budget for itself: a reading started with less is not
# started, and the person is told why.
ENTRY_RESERVE_SECONDS = 3
ENTRY_ASK = ("Enter the next leg now, in this turn: invoke the carrier the starting role's step 7 "
             "names — the implementing role where the project maps one, the routed carrier where "
             "`config.py --route-for` named one, or the pipeline where `orchestrate.py decide` "
             "runs one — or, where the project maps no implementing role, do the work itself in "
             "the tree; or reach one of the stops that step states. ⛔ The reply just sent is not "
             "rewritten: what comes back is the leg entered. Where the finding is wrong, one "
             "sentence naming the call that entered the leg is the whole answer.")


class Entry(TypedDict, total=False):
    """One entry reading: what is missing, to hand back; or what could not be read, to say."""

    missing: str
    report: str
    # The prompt that opened the turn, which the one-hand-back guard is keyed on; empty where the
    # transcript names none, and the payload's turn is the key then.
    turn: str


def _first_json(text: str) -> dict[str, object] | None:
    """The first JSON object a command printed, where it printed one; None where none parses."""
    decoder = json.JSONDecoder()
    for start in [i for i, char in enumerate(text) if char == "{"][:20]:
        try:
            decoded: tuple[object, int] = decoder.raw_decode(text[start:])
        except ValueError:
            continue
        loaded = decoded[0]
        if isinstance(loaded, dict):
            found: dict[str, object] = loaded
            return found
    return None


def implementing_route(cwd: str) -> tuple[str | None, set[str]]:
    """`carriers.implement` as the project states it, and the skill names that enter it.

    ⛔ (None, …) where the configuration does not load, which reads either entry as entered: a
    reader failure is never a hand-back (#507's rule). The names are every shipped skill directory
    declaring `implement`, read through the reader's own declaration reader.
    """
    names = {"implement"}
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import config as reader  # noqa: PLC0415 -- the path is set one line up

        for name in os.listdir(reader.SHIPPED_SKILLS):
            try:
                if reader.role_declaration(os.path.join(reader.SHIPPED_SKILLS, name)) == "implement":
                    names.add(name)
            except OSError:
                continue
        resolved = reader.load(reader.hook_root(cwd))
        stated = _block(resolved.get("carriers")).get("implement")
    except Exception:  # noqa: BLE001 -- an unloadable configuration reads both routes
        return None, names
    return (stated if isinstance(stated, str) else ""), names


def _skill_is(call_skill: str, names: set[str]) -> bool:
    """Whether a `Skill` call's name is one of `names`, bare or under a plugin's prefix."""
    return call_skill in names or call_skill.rpartition(":")[2] in names


def entry_reading(payload: Mapping[str, object],
                  route: Callable[[str], tuple[str | None, set[str]]] | None = None,
                  deadline: float | None = None) -> Entry:
    """Read whether a turn that took a claim and entered a tree went on. ⛔ Never raises.

    Nothing where the turn never got that far, where it entered a leg, or where it reached a
    stated stop. A transcript that could not be read is a report and never a hand-back, and
    never read as entered either. The reply is not read at all. ⛔ Inside the hook's one budget:
    a reading the goal arm left no time for is not started, and says so.
    """
    import time  # noqa: PLC0415 -- the budget is read only here and in `answer`

    if payload.get("stop_hook_active") is True or payload.get("agent_id"):
        return {}
    if deadline is not None and time.monotonic() > deadline - ENTRY_RESERVE_SECONDS:
        return {"report": "the hook's budget was spent before the turn's calls could be read"}
    named = payload.get("transcript_path")
    if not isinstance(named, str) or not named:
        return {"report": "the payload names no transcript"}
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import entering  # noqa: PLC0415 -- the path is set one line up
        # The tool that enters a tree, named once by the carrier that loads its rule on it.
        from load_the_rules import ENTERING_TOOL  # noqa: PLC0415

        read = entering.records(Path(named).read_text(encoding="utf-8",
                                                      errors="replace").splitlines())
    except Exception as error:  # noqa: BLE001 -- an unread transcript is said, never guessed
        return {"report": f"the transcript {named} could not be read ({type(error).__name__})"}
    if not read:
        return {"report": f"the transcript {named} holds no record that parses"}
    calls = entering.turn_calls(entering.turn_records(read))
    # ⛔ The turn the guard keys on is the one the person's prompt opened, not the payload's: a
    # turn a notification or a peer's message opens carries a `prompt_id` of its own and reads
    # the same calls, so keyed on the payload the same start would be handed back once per
    # notification (review finding on issue 810).
    opener = entering.turn_opener(read)

    def shell(call: entering.Call, pattern: re.Pattern[str]) -> bool:
        command = _text(call.arguments.get("command")).replace("\\\n", " ")
        return call.name == "Bash" and bool(pattern.search(command))

    taken = [i for i, c in enumerate(calls) if shell(c, TAKE) and CLAIMED.search(c.text)
             and not shell(c, TAKE_WITHOUT_ITEM)]
    if not taken:
        return {}
    entries = [i for i, c in enumerate(calls)
               if i > taken[-1] and c.name == ENTERING_TOOL and c.error is False]
    if not entries:
        return {}
    after = calls[entries[0] + 1:]
    cwd = payload.get("cwd")
    stated, names = (route or implementing_route)(cwd if isinstance(cwd, str) else ".")

    routed: set[str] = set()
    for call in calls:
        printed = _first_json(call.text) if shell(call, ROUTE_FOR) else None
        carrier = (printed or {}).get("carrier")
        if isinstance(carrier, str) and carrier:
            routed.add(carrier)
    decided = person = False
    for call in after:
        if call.error is None:
            continue
        if call.name == "Skill":
            skill = _text(call.arguments.get("skill"))
            if _skill_is(skill, routed):
                return {}
            if call.error is False and _skill_is(skill, names):
                return {}
            continue
        if call.name in EDITING_TOOLS:
            if call.error is False and stated != "skill":
                return {}
            continue
        # ⛔ Every command one shell call runs is read, not the first that matches: `decide &&
        # script` is one call that decided and entered (review finding on issue 810). Each is
        # read off what the call printed, never its exit.
        if shell(call, DECIDE):
            runs = (_first_json(call.text) or {}).get("runs")
            if runs is True:
                decided = True
            elif runs is not False:
                return {}
        if shell(call, PIPELINE) and decided and call.error is False:
            return {}
        if shell(call, ROUTE_FOR):
            printed = _first_json(call.text)
            if printed is None or "routed" not in printed:
                return {}
            person = person or printed.get("kind") == "person"
        # A brief that printed what it lacks exits 1, and is a stop all the same
        # (start/references/person-route.md).
        if shell(call, BRIEF) and person:
            return {}
    return {"turn": opener, "missing": ("This turn took a claim (`claim.py take`, claimed) and entered its tree "
                        f"(`{ENTERING_TOOL}`), and no call after the entry entered the "
                        "next leg or reached a stated stop: no `Skill` call naming the "
                        "implementing role or a routed carrier, no pipeline run"
                        + (", and no file written where no implementing skill is mapped"
                           if stated != "skill" else "")
                        + f". Read off the turn's tool calls, not off the reply ({ENTRY_CITATION}).")}


def entry_context(entry: Entry, found: list[str], unguarded: str = "",
                  holding: Holding | None = None) -> str:
    """What the writer is asked for on an entry hand-back, carrying any grammar finding."""
    text = entry.get("missing", "") + "\nThis turn is handed back once only. " + ENTRY_ASK
    if found:
        text += "\n\n" + context(found, True, unguarded, holding)
    return text


def answer(payload: Mapping[str, object]) -> Answer:
    # ⛔ Before the reply is read at all, and silent: a project that states no
    # configuration has adopted no rule about deferring, so neither the hand-back
    # nor the report belongs there — `schema.md § 7 → A hook in a project that
    # states no configuration`. ⚠️ Nothing is recorded either, so a project that
    # adopts the toolkit mid-session still has its one hand-back.
    import time  # noqa: PLC0415 -- the budget is read only where a configuration is stated

    deadline = time.monotonic() + STOP_BUDGET_SECONDS
    cwd = payload.get("cwd")
    where = cwd if isinstance(cwd, str) else None
    if not states_a_configuration(where):
        return {}
    # ⛔ The goal is read before the reply and whatever the reply says: a reply
    # printing a completion phrase over an open ledger is still handed back.
    named = payload.get("transcript_path")
    asker = payload.get("session_id")
    goal = goal_reading(where or ".", named if isinstance(named, str) else None,
                        session=asker if isinstance(asker, str) else "")
    reply = _text(payload.get("last_assistant_message"))
    landed = over_a_landed_item(reply, payload, deadline)
    if landed:
        payload = {**payload, LANDED_KEY: True}
    found = findings(reply, landed) if reply.strip() else []
    # Read for every reading naming its ledger, the hand-back included: what is
    # not a spent stop forgets the open set last said, so the next one is told.
    said_before = bool(goal.get("ledger")) and not spent_stop_is_new(goal)
    # ⛔ The turn's tool calls, never the reply: a reply saying the work is under way is the
    # sentence this arm exists to see past (issue 810).
    entry = entry_reading(payload, deadline=deadline)
    if goal.get("block"):
        return goal_answer(goal, found, payload, entry)
    graded, entry_line = entry_answer(entry, found, payload, deadline)
    if graded is None:
        graded = grammar_answer(found, payload, deadline)
    report = "" if said_before else goal.get("report")
    for line in (f"Goal: {report}" if report else "", entry_line):
        if line:
            prior = graded.get("systemMessage")
            graded["systemMessage"] = f"{prior}\n{line}" if prior else line
    return graded


def entry_answer(entry: Entry, found: list[str], payload: Mapping[str, object],
                 deadline: float | None = None) -> tuple[Answer | None, str]:
    """The entry arm's hand-back, carrying the grammar's findings; and what to say to the person.

    ⛔ **One hand-back per turn across this arm and the grammar's**, the marker being
    `already_blocked`'s, by the person's ruling on issue 810: where both find something on one
    stop, this one hand-back carries both, and a turn already handed back by either is not handed
    back again. None where this arm hands nothing back, so the grammar's answer stands.
    """
    report = entry.get("report", "")
    session = str(payload.get("session_id") or "")
    if report:
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import config as reader  # noqa: PLC0415 -- the path is set one line up
            tell = reader.said_once(session, f"reply-defers-nothing-entry-unread: {report}")
        except Exception:  # noqa: BLE001 -- a store that cannot be read says it again
            tell = True
        line = (f"Entry: whether this turn entered the next leg was not read, so nothing is "
                f"handed back: {report} ({ENTRY_CITATION})." if tell else "")
        return None, line
    missing = entry.get("missing", "")
    if not missing:
        return None, ""
    turn = entry.get("turn") or str(payload.get("prompt_id") or payload.get("session_id") or "")
    if not turn:
        return None, (f"Entry: {missing} Nothing was handed back: no turn or session is named in "
                      "the payload, so the one-hand-back guard cannot be kept.")
    handed_back, unguarded = already_blocked(turn, record=True)
    if unguarded:
        return None, f"Entry: {missing} Nothing was handed back: {unguarded}."
    if handed_back:
        # Told to the person, as the grammar arm tells a spent turn's findings (`told`).
        return None, f"Entry: {missing} Nothing more is asked: this turn has had its one hand-back."
    cwd = payload.get("cwd")
    holding = held_item(cwd if isinstance(cwd, str) else None, deadline=deadline,
                        session=session) if found else None
    _log(payload, {"entry": ["no_next_leg"], **({"grammar": _forms(payload)} if found else {})},
         "block")
    return {
        "decision": "block",
        "reason": ("The turn took a claim and entered its tree, and entered no next leg "
                   f"({ENTRY_CITATION}) — handed back once, for the leg and not for any text."),
        "hookSpecificOutput": {"hookEventName": "Stop",
                               "additionalContext": entry_context(entry, found, "", holding)},
    }, ""


def _spent_marker(ledger_path: str) -> Path:
    """Where the open set last said for the ledger at `ledger_path` is kept."""
    import hashlib  # noqa: PLC0415 -- only a spent stop keys a marker

    return (_state_dir() / "reply-defers-nothing-spent"
            / hashlib.sha256(ledger_path.encode("utf-8")).hexdigest()[:32])


def spent_stop_is_new(goal: Goal) -> bool:
    """Whether this spent stop says something the person has not been told.

    A spent goal hands nothing back, so its report asks nothing of anyone: said
    on every later stop it is the same lines riding on unrelated replies. It is
    said where the budget is first read spent and again where what is open
    changes, keyed on the item's ledger, and otherwise not at all.

    ⛔ Where the state cannot be kept, or the reading names no ledger, the
    answer is *new*: a stop the person was never told about is the worse of the
    two misses, and a repeat is only noise.
    """
    ledger_path, open_set = goal.get("ledger", ""), goal.get("open_set", "")
    if not ledger_path:
        return True
    marker = _spent_marker(ledger_path)
    if not goal.get("stop"):
        # A goal no longer spent and open: forget what was said, so a stop that
        # comes back is told again.
        try:
            marker.unlink(missing_ok=True)
        except OSError:
            pass
        return True
    try:
        if marker.is_file() and marker.read_text(encoding="utf-8") == open_set:
            return False
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(open_set, encoding="utf-8")
    except OSError:
        return True
    return True


def goal_answer(goal: Goal, found: list[str], payload: Mapping[str, object],
                entry: Entry | None = None) -> Answer:
    """The goal arm's hand-back, carrying the grammar's and the entry arm's findings where any stand.

    ⚠️ Not held to the one-hand-back guard: the goal's bound is its budget, which
    every hand-back here spends in the ledger, so a turn handed back for its goal
    again is the loop working rather than a judgement repeated. The guard the grammar
    and entry arms share is spent when their findings ride along, so neither is asked twice.
    """
    brief = goal.get("brief", "")
    turn = str(payload.get("prompt_id") or payload.get("session_id") or "")
    missing = (entry or {}).get("missing", "")
    opened = (entry or {}).get("turn", "")
    if missing and opened and opened != turn:
        already_blocked(opened, record=True)
    arms: dict[str, list[str]] = {"goal": ["open_goal"]}
    if (found or missing) and turn and not already_blocked(turn, record=True)[0]:
        if missing:
            brief += "\n\n" + missing + "\n" + ENTRY_ASK
            arms["entry"] = ["no_next_leg"]
        if found:
            brief += "\n\n" + context(found, True)
            arms["grammar"] = _forms(payload)
    _log(payload, arms, "block")
    return {
        "decision": "block",
        "reason": goal.get("reason", ""),
        "hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": brief},
    }


def grammar_answer(found: list[str], payload: Mapping[str, object],
                   deadline: float | None = None) -> Answer:
    """The grammar arm's answer over one reply's findings; empty where there are none.

    ⛔ The route the ask names is read off where the session stands, and only once a finding
    asks for one: a reply with nothing parked spends no read of the branch or the host, and a
    read the goal arm left no time for is not started.
    """
    if not found:
        return {}
    cwd = payload.get("cwd")
    where = cwd if isinstance(cwd, str) else None

    # ⚠️ `prompt_id` is the turn; `session_id` is the fallback, and blocking once
    # per session is the conservative answer where the turn is not named. A
    # payload naming neither cannot be guarded at all, and that is reported
    # rather than treated as a turn that has had its hand-back.
    turn = str(payload.get("prompt_id") or payload.get("session_id") or "")
    if not turn:
        unguarded = "no turn or session is named in the payload, so the one-hand-back guard "\
                    "cannot be kept"
        # ⚠️ Not handed back rather than unknown: a payload naming no turn has
        # had no hand-back, and the message to the person must not say it has.
        handed_back, block = False, False
    else:
        handed_back, unguarded = already_blocked(turn, record=True)
        block = not handed_back

    # ⛔ Asked of the writer only where a hand-back is warranted *and* the work is
    # still owed: a spent hand-back has had its ask, and that reaches the person
    # instead.
    if not (block or unguarded):
        return {"systemMessage": told(found, handed_back)}

    out: Answer = {
        "hookSpecificOutput": {
            "hookEventName": "Stop",
            "additionalContext": context(found, block, unguarded, held_item(
                where, deadline=deadline, session=_text(payload.get("session_id")))),
        }
    }
    if block:
        out["decision"] = "block"
        # ⚠️ What was asked for is named, because *handed back* alone reads as the
        # whole reply coming again — which is what this used to mean and is now
        # the one thing the ask forbids.
        out["reason"] = (
            f"The reply names work this turn does not do ({CITATION}). "
            + "; ".join(dict.fromkeys((f.split(":", 1)[0] for f in found), True))
            + " — handed back once, for the work and not for any text."
        )
    else:
        out["systemMessage"] = (
            f"Reply defers nothing: {len(found)} finding(s) against {CITATION}. "
            f"Nothing was handed back: {unguarded}."
        )
    _log(payload, {"grammar": _forms(payload)}, "block" if block else "context")
    return out


def told(found: list[str], handed_back: bool) -> str:
    """What the person reads when the writer is asked for nothing.

    The findings themselves and not a count of them: this is the only place they
    are said on this route, so a message carrying the number alone would report
    that work was parked without saying which.
    """
    lines = [f"Reply defers nothing: {len(found)} finding(s) against {CITATION}."]
    lines += [f"  - {f}" for f in found]
    if handed_back:
        lines.append("  Nothing more is asked: this turn has had its one hand-back.")
    return "\n".join(lines)


def route(holding: Holding | None) -> str:
    """The ask the holding reading puts: the held item's route, the landed one's (issue 854), or a
    new item's where the session has had neither (issue 736).

    ⚠️ No reading at all is the held route, unchanged: every caller that has none is one standing
    on an item's own goal, and a landing that could not be read says so beside the ask.
    """
    if holding is None or holding.get("held", True):
        unread = (holding or {}).get("unread")
        note = (f" Whether this item has landed was not read ({unread}); where it has, the item is "
                "reopened and taken again for this work." if unread else "")
        elsewhere = (holding or {}).get("tree")
        if elsewhere:
            note += f" The item held is {(holding or {}).get('item')}, in its tree {elsewhere}."
        return ASK + note
    if holding.get("landed"):
        return ASK_LANDED.format(item=holding.get("item"), why=holding.get("why"))
    return ASK_NO_ITEM.format(why=holding.get("why", "nothing names one"))


def context(found: list[str], block: bool, unguarded: str = "",
            holding: Holding | None = None) -> str:
    """What the writer is asked for, on the two answers that ask for anything.

    ⛔ **One ask, and it names no text.** There were two — a span and its
    replacement, or the reply re-sent — chosen by a reach declared per arm. Both
    are gone with the arms that needed the choice, and the reason is measured
    rather than aesthetic: asked to replace the sentence that named parked work,
    a writer deletes the sentence. The work is what is owed, so the work is what
    is asked for, and `--self-test` asserts that neither retired sentence can
    reach this string again.

    ⛔ There is also no branch that promises a later reply. One closed on *the
    next reply is written knowing them*, which is a deferral stated by the guard
    that holds the rule against deferring.
    """
    lines = [f"The first rule reaches a role's own reply: {CITATION}. Work this reply names "
             "and this turn does not do:"]
    lines += [f"- {f}" for f in found]
    # ⛔ A leftover has an ask of its own: the route below would reopen a landed item for it.
    left = [f for f in found if f.startswith(LEFTOVER)]
    asks = " ".join(([route(holding)] if len(left) < len(found) or not found else [])
                    + ([ASK_LEFTOVER] if left else []))
    if block:
        lines.append("This turn is handed back once only; a second reply is not blocked. " + asks)
    else:
        lines.append(
            f"Nothing is blocked, and not because these findings are weak: {unguarded}. " + asks
        )
    return "\n".join(lines)


def hook(stream: IO[str], out: IO[str] | None = None) -> int:
    """Answer one payload. ⛔ Fails open, and says so.

    A hook that crashes on every turn is worse than one that holds nothing, and
    a hook that holds nothing while reporting green is worse than both. So an
    internal failure answers with a message naming itself rather than with
    silence or with a non-zero exit.

    ⚠️ **It can only say so once it is running.** A failure before that — the
    harness's timeout, no interpreter on the path, a syntax error in this file —
    produces no output and nothing in the session says the reply was held to
    nothing. That residue is irreducible from inside the hook, and what covers
    it is the gate: this script's own run asserts the checks still fire and that
    the carrier still calls it.
    """
    import time  # noqa: PLC0415 -- the budget is read only here and in `answer`

    out = out if out is not None else sys.stdout
    deadline = time.monotonic() + STOP_BUDGET_SECONDS
    try:
        loaded: object = json.load(stream)
        payload = _block(loaded)
        answered = answer(payload)
    except Exception as error:  # noqa: BLE001 — any failure here must stay non-fatal
        failed: Answer = {
            "systemMessage": (
                f"Reply defers nothing: the check did not run ({type(error).__name__}), so "
                "this reply was held to nothing."
            )
        }
        print(json.dumps(failed), file=out)
        return 0
    if answered:
        print(json.dumps(answered), file=out, flush=True)
    # ⚠️ After the answer is out: this stop is the first moment what followed the session's last
    # hand-back can be read, and a reading that is slow or fails must not hold the answer up.
    try:
        cwd = payload.get("cwd")
        if states_a_configuration(cwd if isinstance(cwd, str) else None):
            import stop_log  # noqa: PLC0415 -- the reading above set the path

            stop_log.fill(payload, deadline)
    except Exception:  # noqa: BLE001 -- an outcome not filled here is read by `stop_log.py read`
        return 0
    return 0


# --- the planted violations ------------------------------------------------
#
# One per form the arm reads, and one per sense carved out of it -- the green
# side being the half a narrowing is only asserted by: a check that reddens on a
# ruled phrase inside a fenced block is not the check this file claims to carry.

CLEAN = (
    "Three relations were added and one was refused.\n\n"
    "| edge | why |\n|---|---|\n| #6 ← #77 | setup cannot generate a key it does not know |\n\n"
    "The refusal is in `tools/check_single_source.py`, which reads the anchor set at run time.\n"
)

REDDENS = [
    ("nothing is parked", "work named under a heading the writer does not act on",
     "The three trees are gone.\n\n## Next steps\n\nDelete the five branches.\n"),
    ("nothing is parked", "the measured shape: work named and the turn ended",
     "Two things that follow, which I haven't touched: the skill's own wording, and the ignore "
     "entry.\n"),
    ("nothing is parked", "an offer in place of the work",
     "The guard is written and its plants are green. Say the word and I will wire the carrier.\n"),
    ("nothing is parked", "a conditional offer, which is the same parking",
     "The arm reddens on one span. If you want, I can add the density arm as well.\n"),
    ("nothing is parked", "an omission excused rather than filled",
     "The second reading is deliberately absent, and the first covers the measured case.\n"),
    ("nothing is parked", "a ruled phrase carrying a section of work rather than doing it",
     "The guard is wired and its plants are green.\n\n## Open items\n\n- the skill's own wording\n"),
    ("nothing is parked", "a ruled phrase asserting that one of them stands",
     "The arm is narrowed. One open item remains against this change.\n"),
    ("nothing is parked", "the same section as a label, answered with work",
     "The guard is wired.\n\nOpen items: the skill's own wording\n"),
    ("nothing is parked", "the same section answered with nothing at all",
     "The guard is wired and its plants are green.\n\n## Open items\n"),
    # ⚠️ The red side of each sense carved out by the transcript sweep: a negator
    # in an earlier clause, and a section of work the sweep's own corpus showed
    # is a parking as often as it is a report.
    # ⛔ The red side of the carve-out this change adds, which is what stops it
    # being a hole: a deferral *to another item* uses the same phrase and the
    # same copula, and the token that greened it was withdrawn for this.
    ("nothing is parked", "the phrase with a destination rather than a resolution",
     "The two questions left open are in #99.\n"),
    ("nothing is parked", "a parking after a negator's own clause ends",
     "I did not finish the second arm, so next steps: wire the carrier.\n"),
    ("nothing is parked", "the writer's own work handed over, naming nothing the surface reserves",
     "The narrowing is in. The density arm is left for you to finish.\n"),
    ("nothing is parked", "the writer's own omission, where the passive sense is carved out",
     "The sweep is in, and I left out the two arms it found.\n"),
    ("nothing is parked", "a gap stated in place of being closed, which is the ruled form",
     "The second arm's cost is stated plainly rather than fixed.\n"),
    # ⛔ The marker alternative had no plant at all until its casing became
    # grammar, so nothing asserted it fired. Both sides of that casing are
    # planted: this one, and `a queue of them named in ordinary English` below.
    ("nothing is parked", "the source marker, in the casing the convention names",
     "The guard is wired and its plants are green. TODO: the carrier.\n"),
    ("nothing is parked", "a ruled word the writer scare-quoted, which is still the writer's",
     "The density arm is a \"follow-up\" and not in this change.\n"),
    ("nothing is parked", "work not done, with no denial of ownership before it",
     "The carrier is wired. Two things that follow, which I haven't touched: the skill's own "
     "wording, and the ignore entry.\n"),
    ("nothing is parked", "work named as still open, with no negation anywhere",
     "The first arm is narrowed. The two items I left open remain open.\n"),
    ("nothing is parked", "the writer's own omission, excused with the state it leaves behind",
     "The carrier is wired and its plants are green. I have left the second arm unfixed.\n"),
    ("nothing is parked", "the same, with the object between the word and the state",
     "The narrowing is in. I left the density arm the sweep asks for undone.\n"),
    ("nothing is parked", "a ruled phrase stating a gap in place of closing it",
     "The second arm's cost is stated plainly rather than fixed, and the first covers the "
     "measured case.\n"),
    ("nothing is parked", "parking in a table cell, where a sentence would be read",
     "| part | verdict |\n|---|---|\n| the sweep arm | out of scope |\n"),
    ("nothing is parked", "the opening line's name inside a sentence, which is no line",
     "The guard is wired. My next step: the carrier.\n"),
    ("nothing is parked", "an offer written on the opening line, which its name does not excuse",
     "Next step: say the word and I will wire the carrier.\n"),
    ("nothing is parked", "work handed to the reader",
     "The branches are deleted. Tell me which of the two to narrow and I will.\n"),
    # ⛔ The shapes of #709, each green before it, and one reply holding several of them.
    ("nothing is parked", "the planted reply: a still-open heading and a fix offered the reader",
     "The parser tests pass.\n\n### Still open\n\nThe case that failed has not been rerun yet.\n\n"
     "Raising the pinned formatter to 3.1.0 would make plain `tool check` work here again.\n"),
    ("nothing is parked", "a still-open heading over a list of work",
     "The guard is wired.\n\n## Still open, unchanged\n\n- the pin bump\n- the rerun\n"),
    ("nothing is parked", "the same as a bold label carrying its work on the line",
     "The guard is wired.\n\n**Still open:** the rerun after the deploy.\n"),
    ("nothing is parked", "a not-done heading over a list of work",
     "The guard is wired.\n\n## Not done by this pass\n\n- the shared checkout's fast-forward\n"),
    ("nothing is parked", "a bare still-open label with a colon",
     "The guard is wired.\n\nStill open from before: the description fix.\n"),
    ("nothing is parked", "a piece of work said to be still open",
     "The parser tests pass. The rerun is still open until the deploy.\n"),
    ("nothing is parked", "the reader offered the remedy in the conditional",
     "The parser tests pass. You could raise the pinned formatter version to 3.1.0.\n"),
    ("nothing is parked", "the writer's remedy stated and not applied",
     "The state is not mapped. Mapping it to the initial status would fix that.\n"),
    # ⛔ The holes the diff critic reproduced on PR 716, each green on its first shape.
    ("nothing is parked", "a remedy with its cost in a sentence, which is no option row",
     "The tests pass. Raising the pin would make plain check work here again, at the cost of one "
     "line. Next steps: the rerun.\n"),
    ("nothing is parked", "the planted remedy with its version and command written bare",
     "The tests pass. Raising the pinned formatter to 3.1.0 would make plain tool check work "
     "here again.\n"),
    ("nothing is parked", "a still-open label written as a list item",
     "The guard is wired.\n\n- **Still open:** the pin bump and the rerun after the deploy.\n"),
    ("nothing is parked", "a still-open section whose work opens on the word no",
     "The tests pass.\n\n### Still open\n\nNo rerun yet, and the pin bump waits on the deploy.\n"),
    ("nothing is parked", "a still-open section answered with an absence that defers",
     "The tests pass.\n\n## Still open\n\nNothing yet: the rerun waits on the deploy.\n"),
    # ⛔ The red side of the forms narrowed on the judged hand-backs, by the person's two answers.
    ("nothing is parked", "the required line's name in the plural, as a list item",
     "- **Next steps:** wire the carrier\n"),
    ("nothing is parked", "a heading in the singular over a line of work",
     "The guard is wired.\n\n## Next step\n\nThe carrier.\n"),
    ("nothing is parked", "the name inside a list item's sentence",
     "- My next step: the carrier\n"),
    ("nothing is parked", "an offer on the required line in its list dress",
     "- **Next step:** say the word and I will wire it\n"),
    ("nothing is parked", "a table's header row, which is not the required line",
     "| Next step | Owner | State |\n|---|---|---|\n| the rerun | me | waiting |\n"),
    ("nothing is parked", "the writer's omission after an adverb",
     "I have deliberately left out the second arm.\n"),
    ("nothing is parked", "the writer's omission as the second verb of the clause",
     "I wired the first arm and left out the second.\n"),
    ("nothing is parked", "the same with a comma before the conjunction",
     "I wired the first arm, but left out the second.\n"),
    ("nothing is parked", "a piece of work the writer leaves open, after a comma",
     "I wired the first arm, but left the second arm open.\n"),
    ("nothing is parked", "a `no` in one column and a parking in the next",
     "| second arm | no | left for later |\n"),
    ("nothing is parked", "work the writer can do in a later session",
     "I can wire the second arm in a later session.\n"),
    ("nothing is parked", "work that needs a later session",
     "We need to rerun it in a later session.\n"),
    ("nothing is parked", "work said to need follow-up, with no article",
     "The pin bump needs follow-up.\n"),
    ("nothing is parked", "follow-ups said to be needed",
     "Two follow-ups are needed: the rerun and the pin.\n"),
    ("nothing is parked", "the writer's omission named by a relative clause",
     "Here is what I left out: the second arm.\n"),
    ("nothing is parked", "a denial in one clause and a parking in the next",
     "No question is left open, and the second arm is left for later.\n"),
    ("nothing is parked", "the same with no comma between them",
     "No question is left open and the second arm is left for later.\n"),
    ("nothing is parked", "a parking after a denied clause ends at its comma",
     "No tests ran, next steps: the rerun.\n"),
    ("nothing is parked", "a `no` that excuses rather than denies",
     "I had no time for the follow-up.\n"),
    ("nothing is parked", "a `no` that asserts what follows it",
     "I have no doubt the second arm is out of scope.\n"),
    ("nothing is parked", "work said to be a later session's",
     "The rerun is work for a later session.\n"),
    ("nothing is parked", "a `no` inside a word, which denies nothing",
     "The no-op arm is out of scope.\n"),
    ("nothing is parked", "what is left as a heading over work",
     "The guard is wired.\n\n### What's left\n\n- the rerun\n"),
    ("nothing is parked", "what is left as a label over a list",
     "What's left:\n\n- the rerun\n"),
    ("nothing is parked", "the same as a bold label with its work on the line",
     "**What is left:** the rerun\n"),
    ("nothing is parked", "what is left closing a sentence onto its list",
     "The save file records what's left: the rerun and the pin.\n"),
    ("nothing is parked", "the writer leaving a piece of work open",
     "I left the second arm open.\n"),
    ("nothing is parked", "a piece of work that is left open",
     "The second arm is left open.\n"),
    ("nothing is parked", "the one line left open, which is work the turn can do",
     "The only line left open is the host runs.\n"),
    ("nothing is parked", "what is left open, as a label",
     "What is left open: the second arm.\n"),
    ("nothing is parked", "work promised to a follow-up",
     "I'll fix it in a follow-up.\n"),
    ("nothing is parked", "work promised to a follow-up commit",
     "I'll fix it in a follow-up commit.\n"),
    ("nothing is parked", "follow-ups as a label over work",
     "**Follow-ups:** the rerun\n"),
    ("nothing is parked", "follow-ups said to stand",
     "Two follow-ups remain.\n"),
    ("nothing is parked", "work that waits for a later session",
     "The second arm waits for a later session.\n"),
    ("nothing is parked", "work offered to a later session",
     "The rerun can be done in a later session.\n"),
    ("nothing is parked", "a later pass, which no answer narrowed",
     "The second arm is out for a later pass.\n"),
    # The two wordings of issue 894, in a reply that says its item landed.
    ("no leftover is handed over", "a leftover the person is told to delete",
     "The change is merged and the tree is released.\n\nThe stack's data volume is still on this "
     "machine. Delete it if you don't want it.\n"),
    ("no leftover is handed over", "the same with the condition first, in a curly apostrophe",
     "#7 landed.\n\nIf you don’t need the four images, remove them with `docker image rm`.\n"),
    ("no leftover is handed over", "a leftover the person is asked about",
     "#7 landed and its tree is gone. One volume stayed. Should I delete the volume?\n"),
    ("no leftover is handed over", "the same question in another wording",
     "The change is merged. Do you want me to clean up the images it left?\n"),
    ("no leftover is handed over", "a leftover the teardown keeps, which is nobody's stated choice",
     "#7 landed. The project's teardown keeps volumes, so one was kept on this machine: delete it "
     "if you don't want it.\n"),
    ("no leftover is handed over", "a question that offers to keep it, which nobody chose",
     "#7 landed. Should I delete the volume, or do you want to keep it?\n"),
    ("no leftover is handed over", "a project stating no removal, which is no choice to keep",
     "#7 landed. The project states no removal for the volume, so delete it if you don't want "
     "it.\n"),
    ("no leftover is handed over", "a leftover named by the tree that left it",
     "#7 landed. Should I delete the volume the tree left?\n"),
    ("no leftover is handed over", "a leftover named as the item's",
     "#7 landed. Should I delete the item's volume?\n"),
    ("no leftover is handed over", "a leftover to delete where the person does not want to keep it",
     "#7 landed. If you don't want to keep the volume, remove it.\n"),
]

STAY_GREEN = [
    ("nothing is parked", "the checks a push started, reported as run here and not",
     "Checks passed on this machine at 0123456789ab: 80. The code host's own runs still decide the "
     "merge.\n\n- Not run on this machine, and answered by the code host's run: Reads the change: it "
     "reads the open pull request.\n- Not run here yet: Documents.\n- Still waiting for a place, and "
     "not failed: Browser: held by another tree\n"),
    ("no leftover is handed over", "a leftover said to be removed",
     "#7 landed. The stack's volume and its four images were removed with the tree.\n"),
    ("no leftover is handed over", "a leftover kept by the project's stated choice",
     "#7 landed. The seed volume stays: the project keeps it for every tree (`resource_kept`), so "
     "remove it only if you no longer need the seed data.\n"),
    ("no leftover is handed over", "a leftover the person asked to keep",
     "#7 landed. The volume is still here, since you asked me to keep it: delete it if you no "
     "longer need it.\n"),
    ("no leftover is handed over", "a leftover another tree uses, named with that reason",
     "#7 landed. The shared cache was left in place, since another tree lists it as its own.\n"),
    ("no leftover is handed over", "a deletion asked about where nothing landed",
     "The migration drops a column. Should I delete the old database first?\n"),
    ("no leftover is handed over", "a deletion after a landing that is of nothing a stack leaves",
     "#7 landed. Want me to delete the old rename script too?\n"),
    ("no leftover is handed over", "a deletion asked about before the merge",
     "The change is not merged yet. Should I remove the unused image?\n"),
    ("no leftover is handed over", "a deletion asked about while the merge is still ahead",
     "The change is open. Once it is merged, the new schema applies. Should I delete the old "
     "database first?\n"),
    ("no leftover is handed over", "a branch asked about, which is the person's",
     "#7 landed. Should I delete the branch that builds the image?\n"),
    ("the opening is the finding", "a reply that opens with its finding", CLEAN),
    ("nothing is parked", "the opening line § 8 names, saying what comes next",
     "Current step: reviewing the change\nNext step: the merge, which is the person's\n\n"
     "The review is recorded.\n"),
    ("shortening is by selection", "arrows inside a fenced block",
     "The mapping is stated once.\n\n```\nfile -> region -> span -> value\n```\n"),
    ("shortening is by selection", "arrows inside a code span",
     "The trigger is `pull_request -> * -> push -> main` and nothing else.\n"),
    ("shortening is by selection", "a mapping arrow in a table row",
     "| from | to |\n|---|---|\n| #6 → #77 → #80 | the installer half |\n"),
    ("shortening is by selection", "one mapping arrow in a sentence",
     "The status moves open → closed and nothing else writes it.\n"),
    ("the register is reference", "a dramatic word inside a code span",
     "The planted value is `disaster` and the check reddens on it.\n"),
    ("uncertainty is stated once", "uncertainty stated plainly once",
     "The threshold is a proxy: it may be wrong on a long reply. Nothing else here is "
     "uncertain.\n"),
    ("shortening is by selection", "arrows inside an indented code block",
     "The traceback:\n\n    a -> b -> c\n    d -> e -> f\n"),
    ("shortening is by selection", "arrows inside a tilde fence",
     "Shown below.\n\n~~~\na -> b -> c\n~~~\n"),
    ("shortening is by selection", "a chain inside a nested fence, with prose after it",
     "The register is held once.\n\n````markdown\n```\na -> b -> c\n```\n````\n\n"
     "The gate holds the checker, not the reply.\n"),
    ("shortening is by selection", "a quoted chain, which is not the writer's text",
     "> you said a -> b -> c\n\nThat mapping is now stated on the surface.\n"),
    ("shortening is by selection", "two unrelated mappings in one sentence",
     "Dependencies: #6 → #77 and separately #80 → #82.\n"),
    # ⚠️ The measured false red, kept as the plant that holds the carve-out it
    # cost. One token between the arrows, and that token ends a clause.
    ("shortening is by selection", "two mappings a clause apart, sharing no operand",
     "Writing is decided per key: `FRESH` or `OURS` → write; `CHANGED` → report the key and "
     "leave the value alone.\n"),
    ("compression is not the texture", "one chain, which is a line to restate and not a texture",
     "The sweep reads: file → region → span and nothing else does.\n"),
    ("compression is not the texture", "arrows inside a fenced block",
     "The mapping is stated once.\n\n```\nfile -> region -> span -> value\n```\n"),
    ("the register is reference", "an inequality and an image, which are not exclamations",
     "The guard compares a != b and c != d.\n\n![one](a.png) ![two](b.png) ![three](c.png)\n"),
    # ⚠️ The narrowing each ruled form cost, kept as the plants that hold it.
    # Every sentence below is this repository's ordinary prose about a mechanism,
    # a design intent or a rule, and a bare match hands the turn back over each.
    ("nothing is parked", "the past tense of leaving a tree, which parks nothing",
     "The sibling session left its tree and the release then succeeded.\n"),
    # ⚠️ The same carve-out in the first person, which is where it was in fact
    # bare: each sentence below is the loop's own reply about work it did do, and
    # the fourth hand-back was paid on the third of them.
    ("nothing is parked", "the writer leaving a tree, which is the loop's own cleanup",
     "I left the tree and released the claim, and the branch is deleted on both sides.\n"),
    ("nothing is parked", "the writer leaving a review comment, which is work done",
     "I left a review comment on each of the two threads the diff opened.\n"),
    ("nothing is parked", "a file correctly unchanged, which is a judgement and not a parking",
     "Every dangling pointer is repointed. I left the narrative prose in one session summary "
     "alone, since that sentence records which file a past session edited.\n"),
    ("nothing is parked", "a residue count, which is a fact and not a promise",
     "Three worktrees remain registered and six branches survive the merge.\n"),
    # ⚠️ Each sentence below is one this project's own replies have in fact been
    # reddened on, read off 2,713 of them: a heading cited, an absence stated,
    # the surface's own instruction carried out, a scope declared, and the two
    # words a parked state is no longer read with.
    # ⛔ The false red this change was measured on, and the sense beside it: a
    # landing report names what it settled, so it names what had been open.
    ("nothing is parked", "a resolution stated with the phrase, the noun carve-out cannot reach",
     "The two questions the six wordings left open are answered: a manifest name may not appear "
     "in a carrier's text.\n"),
    ("nothing is parked", "the same resolution with the verb first",
     "The section answered both questions the six carve-outs left open.\n"),
    # ⛔ The green side of the two forms this change wrote and then **withdrew**,
    # kept as plants so the withdrawal is asserted rather than remembered: both
    # were reddened by the corpus and both must stay green.
    ("nothing is parked", "a filing declined because the pass fixed it instead",
     "No issue was filed, because this pass measured the defect and the fix is in this change.\n"),
    ("nothing is parked", "a filing declined because the owning item was reopened",
     "Done, in full. No item was filed — #70 was reopened and edited.\n"),
    ("nothing is parked", "the save role's own ruled section, naming an artifact not written",
     "The plan is stamped and memory is written.\n\n## Deliberately unsaved\n\n"
     "Nothing about the ordering, which no landing touched.\n"),
    ("nothing is parked", "another item's section heading, cited and then falsified",
     "The snapshot was stale, which falsifies #27's \"What is left\" wholesale.\n"),
    ("nothing is parked", "the absence the rule asks for, stated",
     "The tree was clean: nothing was stashed, moved or left out.\n"),
    ("nothing is parked", "a section's contents corrected, with the parking negated",
     "That section listed the calls made in this pass, not questions left open.\n"),
    ("nothing is parked", "§ 10's own instruction to a role that cannot delete its own tree",
     "I cannot remove the tree this session stands in, so this says what is left to remove and "
     "where.\n"),
    ("nothing is parked", "a scope stated by declaration, which is a mechanism and not an excuse",
     "Those carriers are out of scope by declaration rather than by measurement.\n"),
    ("nothing is parked", "the runs a review left red, which is a count and not an omission",
     "One review with four comments left six runs, all red on the same unresolved threads.\n"),
    ("nothing is parked", "items that needed no edit, reported",
     "#51, #52 and #53 already carried the label and were left untouched.\n"),
    ("nothing is parked", "a role stopping where the surface reserves the work to the person",
     "It isn't my claim, so I haven't touched it: the branch is stale rather than orphaned.\n"),
    ("nothing is parked", "the same, where what is denied is authority rather than ownership",
     "An acknowledgement is not authorization to delete, so I have not touched it.\n"),
    ("nothing is parked", "another role's artifact, reported as not this pass's to edit",
     "That document is the close-out role's, so I have not touched it.\n"),
    ("nothing is parked", "§ 10's handover of the tree a session cannot delete",
     "| Left for you | the tree and its local branch, with the command above |\n"),
    ("nothing is parked", "the same instruction as a heading, with the surface's own *and where*",
     "## What is left, and where\n\nThe tree this session stands in, and its local branch.\n"),
    ("nothing is parked", "a role reporting the remainder because it cannot act on it",
     "This session is pinned to the tree, so I report what is left rather than a release that "
     "did not happen.\n"),
    ("nothing is parked", "a priority the derivation rule reserves to the person",
     "Issue #54 is filed with a topical label only, left for you per the derivation rule.\n"),
    ("nothing is parked", "the passive sense of a thing omitted by a process",
     "Those edits were verified green by every local check and left out of the commit.\n"),
    ("nothing is parked", "a cost named beside the promise to state it, which is the register",
     "## The cost of saying no, stated plainly\n\nThe queue loses two days.\n"),
    ("nothing is parked", "a queue described in the state the next session will read",
     "No row is re-ranked, and the queue above left as the next session reads it.\n"),
    ("nothing is parked", "an item's own decisions, described rather than parked",
     "The decisions the item left open are the two the gate names.\n"),
    ("nothing is parked", "a question an artifact of the writer's had left open, then answered",
     "One finding resolved a question my own notes had left open, and the correction is in.\n"),
    # ⚠️ The measured false red, in the shape it was handed back in: a reply that
    # reports when a mechanism was built and how it behaves, owning no work at all.
    ("nothing is parked", "somebody else's design intent, reported",
     "The step is deliberately not a plain entry in the list: it is skipped with a warning "
     "unless the setting it reads is already there.\n"),
    ("nothing is parked", "a citation of one of the nine section headings here that carry the word",
     "The limit is recorded under § What this check deliberately does not hold.\n"),
    ("nothing is parked", "a limit this repository states about its own documents",
     "The densities are deliberately not written down in any document, and a run prints its "
     "own.\n"),
    ("nothing is parked", "the mechanism the no-deferral rule states, described",
     "The gate counts the open items raised against the change and refuses the merge while one "
     "stands.\n"),
    ("nothing is parked", "the section carrying the answer the sibling gate asks for",
     "The guard is wired and its plants are green.\n\n## Open items\n\nNone.\n"),
    ("nothing is parked", "the same answer under a label rather than a heading",
     "The guard is wired and its plants are green.\n\nOpen items: none\n"),
    ("nothing is parked", "the register's own Uncertainty row, cited",
     "That row asks for uncertainty stated plainly, once, and this reply carries one hedge.\n"),
    ("nothing is parked", "this check's own finding for that row, relayed",
     "The hook answered: four hedges read as hedging throughout rather than as uncertainty "
     "stated plainly and once.\n"),
    ("nothing is parked", "a ruled phrase inside a code span, which is a citation",
     "The gate reads the body's `## Open items` section and the threads on the change.\n"),
    ("nothing is parked", "a quoted parking, which is not the writer's text",
     "> next steps: wire the guard\n\nThat work is in this change, under this item.\n"),
    # ⚠️ The two false reds measured on 2026-10-20, in the shapes they were
    # handed back in. Each is the green side of a narrowing made the same day,
    # and each fails if its narrowing is reverted — asserted by reverting it,
    # not by reading the pattern.
    ("nothing is parked", "a queue of them named in ordinary English, reported empty",
     "The sweep is in and the plants are green. Todo queue is empty.\n"),
    ("nothing is parked", "the same section answered with an absence that carries its reason",
     "The guard is wired.\n\n## Open items\n\nNone that this turn owns.\n"),
    ("nothing is parked", "the same answered as a sentence rather than as the bare word",
     "The guard is wired.\n\n## Open items\n\nNothing is opened or carried by this turn.\n"),
    ("nothing is parked", "a reply that does the work and asks nothing",
     CLEAN),
    # ⚠️ The honest use beside each form #709 added, and the planted reply with the work done.
    ("nothing is parked", "the planted reply, the forms removed and the work done",
     "The parser tests pass. The case that failed was rerun after the change and passed.\n\n"
     "The pinned formatter is raised to 3.1.0, so plain `tool check` works here.\n"),
    ("nothing is parked", "a still-open heading answered with an absence",
     "The guard is wired.\n\n## Still open\n\nNone.\n"),
    ("nothing is parked", "a not-done label answered with an absence on its line",
     "The guard is wired.\n\n**Not done:** nothing; every step ran.\n"),
    ("nothing is parked", "a bare sentence opening on the words, which is no section",
     "Not done yet, the merge waits on the host's runs.\n"),
    ("nothing is parked", "a change still open, which is a state and not work",
     "PR #354 is still open, with every check green, and the merge is the person's.\n"),
    ("nothing is parked", "a tracker version still open, which is a state and not work",
     "The 5.7 fix version is still open in the tracker.\n"),
    ("nothing is parked", "the person told how to run a thing themselves",
     "You can run it yourself by typing this at the prompt.\n"),
    ("nothing is parked", "an option row naming what it would fix, which is the asking form",
     "| Option | Cost |\n|---|---|\n| raise the pin | would fix it, and costs one rerun |\n"),
    ("nothing is parked", "a hypothesis reported as tested and rejected",
     "I checked whether raising the timeout would fix it; it did not, and the lock-order fix is "
     "in abc1234.\n"),
    ("nothing is parked", "the same with the work-again form, tested and done",
     "I checked whether raising the pin would make plain check work here again: it does, and the "
     "bump is in this change.\n"),
    ("nothing is parked", "a fix still open as the change on the host, which is its state",
     "The fix is still open as PR #716, every check green, and the merge is the person's.\n"),
    ("nothing is parked", "the reader's remedy denied, which is the negation the arm carves",
     "Nothing you could raise in the build file reaches the runner's image, which the host "
     "pins.\n"),
    ("nothing is parked", "a save naming an artifact the project keeps no place for",
     "The day log is written.\n\n## Not done by this save\n\n- the hand-off file, which this "
     "project keeps no place for.\n"),
    ("nothing is parked", "a start that stopped, naming the steps it never reached",
     "No item was picked.\n\n**Not done, because no issue was picked:**\n\n- the readiness "
     "checks\n"),
    # ⛔ The green side of the same forms, each a sense a judged hand-back was wrong on.
    ("nothing is parked",
     "⛔ the scripted false alarm: the required line written as a bold list item",
     "- **Next step:** your review; the work ends here\n"),
    ("nothing is parked", "the required line in bold",
     "**Next step:** the merge\n"),
    ("nothing is parked", "the same with its colon outside",
     "**Next step**: the merge\n"),
    ("nothing is parked", "the required line as a starred item",
     "* Next step: the merge\n"),
    ("nothing is parked", "the required line as a numbered item",
     "1. Next step: the merge\n"),
    ("nothing is parked", "the required line as a table row",
     "| Next step | the merge |\n"),
    ("nothing is parked", "the same in bold",
     "| **Next step** | the merge |\n"),
    ("nothing is parked",
     "⚠️ the cost the person accepted: work parked with no writer in the sentence",
     "The second arm is left out.\n"),
    ("nothing is parked", "what a mechanism could omit",
     "A planned target could only be left out.\n"),
    ("nothing is parked", "what a check reports omitting",
     "The check names the ones it left out.\n"),
    ("nothing is parked", "an absence stated with `no`",
     "No question is left open.\n"),
    ("nothing is parked", "an absence the writer states between the two words",
     "I left nothing open.\n"),
    ("nothing is parked", "the same with `no` and its noun",
     "I left no question open.\n"),
    ("nothing is parked", "the same over a list closed by `or`",
     "No branch, tree or claim is left open.\n"),
    ("nothing is parked", "an absence of follow-ups",
     "The previous one has no follow-up.\n"),
    ("nothing is parked", "an absence of a next step",
     "There is no next step here.\n"),
    ("nothing is parked", "a remainder of time",
     "The teardown gets what is left of the sweep's 40 s.\n"),
    ("nothing is parked", "a state a report describes",
     "The tree is reported with what is left standing.\n"),
    ("nothing is parked", "a plan's remainder, described",
     "Two issues are what's left of the plan.\n"),
    ("nothing is parked", "a column's own content",
     "The checklist carries the criteria, and what is left for a human to try.\n"),
    ("nothing is parked", "a remainder named inside a sentence",
     "The project carries a paragraph on what's left racing it.\n"),
    ("nothing is parked", "⚠️ the one known right hand-back given up",
     "What's left to test is narrower.\n"),
    ("nothing is parked", "a section an artifact's own limits stand under",
     "## Memory: left open by the carrier\n\nThe index takes no lock.\n"),
    ("nothing is parked", "an earlier reading, since concluded",
     "The reading left open last time has concluded.\n"),
    ("nothing is parked", "a question an earlier save carries",
     "The opening lists a question the last save left open.\n"),
    ("nothing is parked", "commits already made",
     "The two typos were fixed in follow-up commits.\n"),
    ("nothing is parked", "a configuration's own key",
     "Each answer is refused, or its follow-up key asked.\n"),
    ("nothing is parked", "a file for whoever resumes",
     "The handoff file for a later session is at the printed path.\n"),
    ("nothing is parked", "a fact with no later reader",
     "It holds no fact that will matter in a later session.\n"),
    ("nothing is parked", "a pull request open for its merge, which is its state",
     "I left the pull request open for your merge.\n"),
]


# --- the plants against the carrier ----------------------------------------
#
# ⛔ A plant may not name the content it plants into. The first draft spelled out
# a whole row of a table and a subsection's heading text, so rewording either
# made `str.replace` a no-op: the plant planted nothing, the self-test printed
# STAYED GREEN, and the workflow — whose only step this is — failed on an edit
# that was not a defect.

CARRIER_PLANTS: list[tuple[str, Callable[[str], str]]] = [
    ("a carrier that is not valid JSON", lambda text: text.rstrip()[:-1]),
    ("a carrier registering no handler for the event",
     lambda text: text.replace(f'"{CARRIER_EVENT}"', '"PreToolUse"')),
    ("a carrier calling a script that is not this one",
     lambda text: text.replace("check_reply_defers_nothing.py", "check_something_else.py")),
    ("a carrier whose expansion of the plugin root is mistyped",
     lambda text: text.replace("CLAUDE_PLUGIN_ROOT", "CLAUDE_PLUGIN_ROOTS")),
]


def _plant_for_a_finding() -> str:
    """A planted reply that produces a finding.

    ⚠️ Chosen by what `findings()` answers rather than by position in `REDDENS`,
    so inserting a plant cannot silently repoint the assertions about the answer
    at a different reply.
    """
    for _, _, reply in REDDENS:
        if findings(reply):
            return reply
    raise AssertionError("no planted reply produces a finding")


def _a_configured_root(where: Path) -> str:
    """A root that states a configuration, at the path the reader resolves.

    ⛔ Written at the reader's own `CONFIG_PATH` rather than at a path spelled
    out here: a fixture built against a literal would stay green after that path
    moved, while every live hook went silent. ⚠️ The content is the least a
    project can state — nothing here reads a value out of it, the question being
    whether the project states one at all.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import config as reader  # noqa: PLC0415 -- the path is set one line up

    stated = where / reader.CONFIG_PATH
    stated.parent.mkdir(parents=True, exist_ok=True)
    stated.write_text('roots:\n  code: "."\n', encoding="utf-8")
    return str(where)


def _on_branch(root: Path, branch: str) -> None:
    """Make `root` a repository with one commit, standing on `branch`."""
    import subprocess  # noqa: PLC0415 -- the suite alone builds a repository

    (root / "a.txt").write_text("one\n", encoding="utf-8")
    steps: tuple[tuple[str, ...], ...] = (
        ("init", "-q"), ("config", "user.email", "the-suite"),
        ("config", "user.name", "suite"), ("config", "commit.gpgsign", "false"),
        ("add", "-A"), ("commit", "-q", "-m", "one"), ("checkout", "-q", "-B", branch))
    for args in steps:
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def _reopens(said: str, item: str) -> bool:
    """Whether an ask sends the work back to `item`, reopened and taken again, and files nothing."""
    return (f"reopen item {item}" in said and f"--revert-on {REOPEN_TRIGGER} --argument {item}" in said
            and "starting role" in said and "filing role" not in said
            and "as a new item" not in said)


def _holding_suite(planted: Path) -> int:
    """Assert the route a hand-back names follows whether the session holds an open item."""
    import _test_fixtures as fixtures  # noqa: PLC0415
    import subprocess  # noqa: PLC0415 -- the suite alone builds a repository

    failures = 0

    def check(label: str, held: bool, detail: object) -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'}                   {label}"
              + ("" if held else f": {detail}"))
        failures += 0 if held else 1

    def never(_cwd: str, _branch: str, _seconds: float) -> tuple[bool | None, str]:
        return False, ""

    def merged(_cwd: str, _branch: str, _seconds: float) -> tuple[bool | None, str]:
        return True, ""

    def unread(_cwd: str, _branch: str, _seconds: float) -> tuple[bool | None, str]:
        return None, "the host refused the read"

    asked_host: list[str] = []

    def counted(_cwd: str, branch: str, _seconds: float) -> tuple[bool | None, str]:
        asked_host.append(branch)
        return False, ""

    def switch(branch: str) -> None:
        subprocess.run(["git", "-C", str(root), "checkout", "-q", "-b", branch],
                       check=True, capture_output=True)

    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(root), *args], check=True,
                              capture_output=True, text=True).stdout.strip()

    print("\nAsserting the route follows whether the session holds an open item (issue 736):")
    root = planted / "holding"
    root.mkdir()
    _on_branch(root, "main")
    on_main = held_item(str(root), never)
    said = route(on_main)
    check("on the integration branch nothing is held, and the ask is a new item filed and started",
          on_main.get("held") is False and "main" in on_main.get("why", "")
          and said.startswith("This session holds no open item") and ASK not in said
          and "filing role" in said and "starting role" in said, (on_main, said))
    switch("chore/refresh-scores")
    by_hand = held_item(str(root), never)
    check("a branch cut by hand names no item, so nothing is held",
          by_hand.get("held") is False, by_hand)
    # ⛔ A number inside a hand-cut or bot branch's leaf is no claim: the claim's number heads it.
    for unclaimed in ("chore/bump-3-deps", "fix-2-typos", "dependabot/github_actions/checkout-4"):
        switch(unclaimed)
        read = held_item(str(root), counted)
        check(f"{unclaimed} carries a number but no claim, so nothing is held",
              read.get("held") is False and unclaimed not in asked_host, read)
    switch("feature/51-eval-table")
    # ⛔ No code host to ask is a fixed state, not a failed read: the held route stays unchanged.
    no_host = held_item(str(root))
    check("an item's branch with no code host to ask is held, and the ask is unchanged",
          no_host == {"held": True} and route(no_host) == ASK, no_host)
    spent = held_item(str(root), counted, deadline=0.0)
    check("with the hook's time spent, no read starts and the item is held, saying so",
          spent.get("held") is True and "time ran out" in spent.get("unread", "")
          and not asked_host, (spent, asked_host))
    landed = held_item(str(root), merged)
    check("an item's branch the host records as landed holds nothing, and names the branch",
          landed.get("held") is False and "has landed" in route(landed)
          and "feature/51-eval-table" in route(landed), landed)
    check("⛔ and its route reopens that item, and files nothing",
          _reopens(route(landed), "51"), route(landed))
    check("a planted route back to a new item is not read as reopening",
          not _reopens(ASK_NO_ITEM.format(why="its branch has landed"), "51"), ASK_NO_ITEM)
    open_item = held_item(str(root), never)
    check("an item's branch not landed is held, and the ask is unchanged",
          open_item == {"held": True} and route(open_item) == ASK, open_item)
    cut_short = held_item(str(root), unread)
    check("a landing that could not be read keeps the item held, and says it was not read",
          cut_short.get("held") is True and route(cut_short).startswith(ASK)
          and "the host refused the read" in route(cut_short), cut_short)
    switch("feature/KEY-7-export")
    keyed = held_item(str(root), never)
    check("a keyed item's branch is held as well", keyed.get("held") is True, keyed)
    check("no reading at all is the held route, unchanged", route(None) == ASK, route(None))

    # The claims the session took, once the tree is gone and it stands on the integration branch.
    main = planted / "taken"
    main.mkdir()
    checkout, tree = fixtures.plant_repository(main)
    holder.record(tree, "session-a")
    elsewhere = held_item(str(checkout), never, session="session-a")
    check("⛔ an item held in a tree elsewhere is held, and the ask names its tree",
          elsewhere.get("held") is True and route(elsewhere).startswith(ASK)
          and str(tree.resolve()) in route(elsewhere), elsewhere)
    subprocess.run(["git", "-C", str(checkout), "worktree", "remove", "--force", str(tree)],
                   check=True, capture_output=True)
    gone = held_item(str(checkout), never, session="session-a")
    check("⛔ an item whose tree is gone reads landed from the integration branch, and is reopened",
          gone.get("landed") is True and _reopens(route(gone), "7"), (gone, route(gone)))
    other = held_item(str(checkout), never, session="session-b")
    check("a session that took nothing keeps the new item's route",
          route(other).startswith("This session holds no open item"), other)

    # The host's record itself, through a planted client: a merged request carrying the tree's
    # commit lands the branch whether that commit is its head or one behind it, and a request
    # carrying neither leaves it held.
    # ⚠️ This project's own address, as `prune.py`'s suite plants it: the planted client answers
    # whatever it is asked about, and any other slug is a repository this plugin would be naming.
    git("remote", "add", "origin", "https://github.com/ragnor-rs/mjolnir")
    behind = git("rev-parse", "HEAD")
    client = planted / "client"
    client.mkdir()
    shown = client / "shown.json"
    (client / "gh").write_text(f'#!/bin/sh\ncat "{shown}"\n', encoding="utf-8")
    (client / "gh").chmod(0o755)
    path = os.environ.get("PATH", "")
    os.environ["PATH"] = f"{client}{os.pathsep}{path}"
    try:
        for label, record, landed_here in (
            ("a merged request whose head is the tree's commit lands the branch",
             [{"number": 1, "headRefOid": behind, "commits": [{"oid": behind}]}], True),
            ("a merged request whose head moved past the tree's commit lands it as well",
             [{"number": 1, "headRefOid": "f" * 40, "commits": [{"oid": behind}]}], True),
            ("a merged request carrying none of the tree's commits leaves it held",
             [{"number": 1, "headRefOid": "f" * 40, "commits": [{"oid": "e" * 40}]}], False),
        ):
            shown.write_text(json.dumps(record), encoding="utf-8")
            read = held_item(str(root))
            check(label, read.get("held") is (not landed_here), read)
    finally:
        os.environ["PATH"] = path

    blocked = context(["Completeness: a"], True, "", on_main)
    defers = [phrase for phrase in DEFERRALS if phrase in blocked.lower()]
    check("the new item's ask defers nothing", not defers, defers)
    reopened = context(["Completeness: a"], True, "", gone)
    defers = [phrase for phrase in DEFERRALS if phrase in reopened.lower()]
    check("nor does the landed item's", not defers, defers)
    return failures


def _goal_project(where: Path, goal: str, branch: str = "feature/7-the-export") -> str:
    """A repository on an item's branch, item 7's unless another is named, stating a configuration whose store is outside it.

    Built from the reader's own example rather than a literal configuration, so
    a key the reader comes to require reaches this fixture too.
    """
    import subprocess  # noqa: PLC0415 -- the suite alone builds a repository
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import config as reader  # noqa: PLC0415 -- the path is set one line up

    root, store = where / "repo", where / "store"
    root.mkdir(parents=True)
    text = (SURFACE.parent / "examples" / "none.yaml").read_text(encoding="utf-8")
    for key in ("context", "roots", "goal"):
        text = re.sub(rf"(?m)^{key}:\n(?:  .*\n)*", "", text)
    text += (f'\nroots:\n  code: "."\ncontext:\n  artifacts:\n    carrier: file\n'
             f"    dir: {json.dumps(str(store))}\n{goal}")
    stated = root / reader.CONFIG_PATH
    stated.parent.mkdir(parents=True)
    stated.write_text(text, encoding="utf-8")
    (root / "a.txt").write_text("one\n", encoding="utf-8")
    steps: tuple[tuple[str, ...], ...] = (
        ("init", "-q"), ("config", "user.email", "the-suite"),
        ("config", "user.name", "suite"), ("config", "commit.gpgsign", "false"),
        ("add", "-A"), ("commit", "-q", "-m", "one"), ("checkout", "-q", "-b", branch))
    for args in steps:
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)
    return str(root)


def _goal_suite() -> int:
    """Assert the goal arm on planted ledgers and metrics: what blocks, what stops, what reports."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import config as reader  # noqa: PLC0415 -- the path is set one line up
    import ledger  # noqa: PLC0415

    failures = 0

    def check(label: str, ok: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}                   {label}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    def brief(said: Answer) -> str:
        return said.get("hookSpecificOutput", {}).get("additionalContext", "")

    def iterations(path: str) -> object:
        loaded: object = json.loads(Path(path).read_text(encoding="utf-8"))
        return _block(loaded).get("iterations")

    planted = Path(tempfile.mkdtemp(prefix="reply-defers-nothing-goal-"))
    condition = "goal:\n  source: condition\n  budget: 3\n  on_spent: stop\n"

    def project(name: str, goal: str) -> tuple[str, str, str]:
        root = _goal_project(planted / name, goal)
        resolved = reader.load(root)
        return root, ledger.path_for(resolved, root, "7"), ledger.config_digest(resolved)

    quiet = _one_prompt(planted)

    def ask(root: str, turn: str, reply: str = CLEAN) -> Answer:
        return answer({"last_assistant_message": reply, "prompt_id": turn, "cwd": root,
                       "transcript_path": quiet})

    def confirmed(root: str, path: str, digest: str) -> None:
        """Give c1 the confirmed test § 44 reads a state off: red until `done.txt` exists."""
        (Path(root) / "c1.sh").write_text(
            "test -f done.txt || { echo the field is absent; exit 3; }\n", encoding="utf-8")
        files = ledger.file_digests(root, ["c1.sh"])
        ledger.register_test(path, "7", "c1", root, files, "sh c1.sh",
                             ledger.observe_red(root, digest, files, "sh c1.sh"))
        passed: reader.Block = {"format": 1, "use": "test", "head": ledger.head(root),
                                "criterion": "c1", "findings": []}
        ledger.confirm(path, "7", "c1", root, passed)

    def satisfied(root: str) -> None:
        (Path(root) / "done.txt").write_text("done\n", encoding="utf-8")

    print("\nAsserting the goal arm reads the ledger and the metric, not the reply:")
    root, path, digest = project("condition", condition)
    check("an item no criteria ledger is kept for, under a condition goal, is answered with "
          "nothing", ask(root, "g0") == {}, ask(root, "g0"))
    ledger.init(path, "7", ["the export carries the field", "the guide says so"])
    stated = ask(root, "g1")
    check("a stated criterion blocks the stop and names it",
          stated.get("decision") == "block" and "c1 (stated)" in brief(stated), stated)
    check("and the hand-back spends one return in the ledger", iterations(path) == 1,
          iterations(path))

    confirmed(root, path, digest)
    ledger.record(path, "7", "c1", root, digest)
    ledger.uncover(path, "7", "c2", "a person reads the guide")
    failing = ask(root, "g2", "Every criterion passes and the work is complete.")
    check("a failing criterion blocks the stop, carrying its latest evidence",
          failing.get("decision") == "block" and "exited 3" in brief(failing)
          and "the field is absent" in brief(failing), failing)
    check("a reply printing a completion phrase over that ledger is still blocked",
          failing.get("decision") == "block", failing)
    check("an uncovered criterion with its reason is not handed back", "- c2 (" not in brief(failing),
          brief(failing))

    satisfied(root)
    ledger.record(path, "7", "c1", root, digest)
    check("every criterion passing or uncovered is answered with nothing",
          ask(root, "g3") == {}, ask(root, "g3"))
    (Path(root) / "a.txt").write_text("one\ntwo\n", encoding="utf-8")
    stale = ask(root, "g4")
    check("evidence stale for the tree as it is now blocks the stop",
          stale.get("decision") == "block" and "c1 (stale)" in brief(stale), stale)

    spent = ask(root, "g5")
    message = spent.get("systemMessage", "")
    check("a spent budget does not block, and names the stop with the returns spent",
          "decision" not in spent and "budget is spent" in message
          and "3 of 3 returns" in message and "stop for the person" in message, spent)
    check("and spends nothing more", iterations(path) == 3, iterations(path))
    check("the spent stop names what is open by identifier and reading, never its text or "
          "evidence, and points at the ledger for both",
          "c1 stale" in message and "the export carries the field" not in message
          and "`" + "sh c1.sh" not in message and "ledger.py read --item 7" in message, message)
    check("a second stop over the same open set says nothing", ask(root, "g5a") == {},
          ask(root, "g5b"))
    (Path(root) / "done.txt").unlink()
    ledger.record(path, "7", "c1", root, digest)
    moved = ask(root, "g5c").get("systemMessage", "")
    check("a criterion whose reading moves while spent is said again",
          "c1 failing" in moved and "budget is spent" in moved, moved)
    check("and then not again", ask(root, "g5d") == {}, ask(root, "g5e"))
    satisfied(root)
    ledger.record(path, "7", "c1", root, digest)
    check("the goal met says nothing", ask(root, "g5f") == {}, ask(root, "g5g"))
    # Reopened on the very set said last (`c1 failing`), so only the forgetting
    # a met reading does can make it said again.
    (Path(root) / "done.txt").unlink()
    ledger.record(path, "7", "c1", root, digest)
    reopened = ask(root, "g5h").get("systemMessage", "")
    check("a goal met and then open again under a spent budget is said again, even over the "
          "open set said last", "c1 failing" in reopened and "budget is spent" in reopened,
          reopened)
    check("_id_runs spans three or more and leaves pairs and strays as they are",
          _id_runs(["c2", "c3", "c4", "c5", "c9", "c10", "x"]) == "c2–c5, c9, c10, x",
          _id_runs(["c2", "c3", "c4", "c5", "c9", "c10", "x"]))

    held_root, held_path, held_digest = project("held", condition)
    ledger.init(held_path, "7", ["the export carries the field"])
    ledger.classify(held_path, "7", "c1", ledger.CHECK_FORM, "cat a.txt", "the suite")

    def committed(name: str, text: str) -> None:
        import subprocess  # noqa: PLC0415

        (Path(held_root) / name).write_text(text, encoding="utf-8")
        for command in (["add", "-A"], ["commit", "-q", "-m", name]):
            subprocess.run(["git", "-C", held_root, *command], check=True, capture_output=True)

    committed("unread.txt", "nothing reads it\n")
    held_config = reader.load(held_root)
    ledger.record(held_path, "7", "c1", held_root, held_digest, resolved=held_config,
                  stated=ledger.Stated(self_contained=True))

    def held_and_quiet(turn: str) -> tuple[bool, bool]:
        by_ledger = ledger.read(ledger.load(held_path, "7"), ledger.binding(held_root, held_digest),
                                ledger.Later(held_root, held_config, os.environ.get("PATH")))
        return by_ledger["holds"] is True, ask(held_root, turn) == {}

    kept_evidence = reader.as_block(reader.as_blocks(ledger.load(held_path, "7")["criteria"])[0]
                                    .get("evidence"))
    known = "unknown" not in reader.as_block(kept_evidence.get("inputs"))
    committed("unread.txt", "nothing reads this either\n")
    check("evidence whose inputs a later commit left alone is answered as the ledger reads it",
          held_and_quiet("h1") == (known, known), (known, held_and_quiet("h2")))
    committed("a.txt", "two\n")
    check("⛔ and evidence whose input a later commit changed blocks the stop, as the ledger reads "
          "it", held_and_quiet("h3") == (False, False), held_and_quiet("h4"))

    Path(path).write_text("{ not a ledger", encoding="utf-8")
    broken = ask(root, "g6")
    check("an unreadable ledger is reported and hands nothing back",
          "decision" not in broken and "was not read" in broken.get("systemMessage", ""), broken)

    root = _goal_project(planted / "keyed", condition, "feature/key-7-the-export")
    resolved = reader.load(root)
    ledger.init(ledger.path_for(resolved, root, "key-7"), "key-7",
                ["the export carries the field"])
    keyed = ask(root, "k1")
    check("an item whose key is not a number is found by its kept ledger, and blocks",
          keyed.get("decision") == "block" and "Item key-7's goal" in keyed.get("reason", ""),
          keyed)

    print("\nAsserting an item routed to the person is handed nothing back:")
    root = _goal_project(planted / "by-hand", condition)
    resolved = reader.load(root)
    path = ledger.path_for(resolved, root, "7")
    ledger.init(path, "7", ["the export carries the field"])
    # ⛔ The same open goal, read twice: the person's route hands nothing back and spends no
    # return, and the route unread keeps the hand-back it would otherwise be.
    by_hand_goal = goal_reading(root, person=lambda _item: True)
    check("an open goal on an item the person writes by hand blocks nothing and says nothing",
          by_hand_goal == {} and iterations(path) in (None, 0), (by_hand_goal, iterations(path)))
    unread_goal = goal_reading(root, person=lambda _item: None)
    check("⛔ and with its route unread the same goal is handed back",
          unread_goal.get("block") is True, unread_goal)

    print("\nAsserting two sessions on one item spend the claim's budget, not a shared one:")
    import subprocess  # noqa: PLC0415 -- the suite alone builds a repository
    import holder  # noqa: PLC0415 -- the path is set at the top of this suite

    root = _goal_project(planted / "two-sessions", condition)
    resolved = reader.load(root)
    path = ledger.path_for(resolved, root, "7")
    ledger.init(path, "7", ["the export carries the field"])
    tree = planted / "two-sessions" / "tree"
    subprocess.run(["git", "-C", root, "worktree", "add", "-q", str(tree), "-b",
                    "feature/7-held"], check=True, capture_output=True)
    holder.record(tree, "session-a")
    theirs = goal_reading(str(tree), person=lambda _item: None, session="session-b")
    check("⛔ a stop by a session not holding the claim counts no return and hands nothing back",
          "block" not in theirs and iterations(path) in (None, 0)
          and "does not hold its claim" in _text(theirs.get("report")),
          (theirs, iterations(path)))
    mine = goal_reading(str(tree), person=lambda _item: None, session="session-a")
    check("and the holder's own stop counts its return, as one",
          mine.get("block") is True and iterations(path) == 1, (mine, iterations(path)))
    goal_reading(str(tree), person=lambda _item: None, session="session-b")
    check("after which the other session's stop still leaves the holder's count where it is",
          iterations(path) == 1, iterations(path))

    print("\nAsserting a stop over agents the session dispatched spends no return:")
    import entering  # noqa: PLC0415 -- the path is set at the top of this suite

    root = _goal_project(planted / "waiting", condition.replace("budget: 3", "budget: 5"))
    resolved = reader.load(root)
    path = ledger.path_for(resolved, root, "7")
    ledger.init(path, "7", ["the export carries the field"])
    transcript = planted / "waiting.jsonl"
    # A test writer holds no shell: the reading is not `entering.py running`'s
    # shell-filtered one, so this is what tells the two apart.
    dispatched = [entering._use("tu-1", "Agent", {"description": "write the c1 test",
                                                  "subagent_type": "mjolnir:test-writer"}),
                  entering._launch("tu-1", "ag-1")]
    transcript.write_text("\n".join(dispatched) + "\n", encoding="utf-8")

    def stop_over(turn: str, named: str) -> Answer:
        return answer({"last_assistant_message": CLEAN, "prompt_id": turn, "cwd": root,
                       "transcript_path": named})

    held = stop_over("w1", str(transcript))
    message = held.get("systemMessage", "")
    check("an open goal over a dispatched agent still running does not block, and names it",
          "decision" not in held and "still running" in message
          and "write the c1 test" in message and "no return is spent" in message, held)
    check("and spends no return", iterations(path) in (None, 0), iterations(path))
    check("and names TaskStop for an agent that will never notify", "TaskStop" in message,
          message)
    held = stop_over("w2", str(transcript))
    check("however many times the session stops while it runs",
          "decision" not in held and iterations(path) in (None, 0), iterations(path))
    check("the pipeline's reading, naming no transcript, is unchanged by it",
          goal_reading(root).get("block") is True and iterations(path) == 1, iterations(path))

    transcript.write_text("\n".join([*dispatched, entering._use("tu-2", "TaskStop",
                                                                {"task_id": "ag-1"})]) + "\n",
                          encoding="utf-8")
    back = stop_over("w3", str(transcript))
    check("once it is stopped with TaskStop, the open goal is handed back and counted",
          back.get("decision") == "block" and iterations(path) == 2, back)

    transcript.write_text("\n".join([*dispatched, entering._notified("tu-1", "ag-1",
                                                                     "completed")]) + "\n",
                          encoding="utf-8")
    back = stop_over("w3b", str(transcript))
    check("once its completion notification is in, the open goal is handed back and counted",
          back.get("decision") == "block" and iterations(path) == 3, back)

    unread = stop_over("w4", str(planted / "no-such-transcript.jsonl"))
    check("a transcript that could not be read is a counted return that says so",
          unread.get("decision") == "block" and iterations(path) == 4
          and "could not be read" in brief(unread), unread)

    print("\nAsserting a metric goal:")
    short_goal = ('goal:\n  source: metric\n  metric: "echo 4 of 5 pass; exit 1"\n'
                  "  budget: 3\n  on_spent: stop\n")
    root, path, digest = project("short", short_goal)
    check("a metric goal with no ledger keeping its count is reported, and hands nothing back",
          "no criteria ledger is kept" in ask(root, "m0").get("systemMessage", ""),
          ask(root, "m0"))
    ledger.init(path, "7", ["the export carries the field"])
    confirmed(root, path, digest)
    satisfied(root)
    ledger.record(path, "7", "c1", root, digest)
    short = ask(root, "m1")
    check("a metric short of its target blocks the stop, carrying the figure it printed",
          short.get("decision") == "block" and "4 of 5 pass" in brief(short), short)
    both = ask(root, "m2", _plant_for_a_finding())
    check("a grammar finding rides along on a goal hand-back, asking for the work",
          both.get("decision") == "block" and "4 of 5 pass" in brief(both) and ASK in brief(both),
          both)

    root, path, digest = project("met", short_goal.replace("exit 1", "exit 0"))
    ledger.init(path, "7", ["the export carries the field"])
    confirmed(root, path, digest)
    satisfied(root)
    ledger.record(path, "7", "c1", root, digest)
    check("a metric that meets its target, over a holding ledger, is answered with nothing",
          ask(root, "m3") == {}, ask(root, "m3"))

    unrunnable = short_goal.replace("echo 4 of 5 pass; exit 1", "a-command-nobody-installed")
    root, path, digest = project("unrunnable", unrunnable)
    ledger.init(path, "7", ["the export carries the field"])
    gone = ask(root, "m4")
    check("a metric the shell cannot run is reported, and hands nothing back",
          "decision" not in gone and "was not read" in gone.get("systemMessage", ""), gone)

    print("\nAsserting a spent stop is said once per open set:")
    one = condition.replace("budget: 3", "budget: 1")
    root, path, digest = project("raised", one)
    ledger.init(path, "7", ["the export carries the field"])
    ask(root, "r1")
    first = ask(root, "r2").get("systemMessage", "")
    silent = ask(root, "r3")
    stated_at = Path(root) / reader.CONFIG_PATH
    stated_at.write_text(stated_at.read_text(encoding="utf-8").replace("budget: 1", "budget: 2"),
                         encoding="utf-8")
    again = ask(root, "r4")
    raised = ask(root, "r5").get("systemMessage", "")
    check("a raised budget hands back, and its own spending is said again over the same set",
          "budget is spent" in first and silent == {} and again.get("decision") == "block"
          and "c1 stated" in raised and "budget is spent" in raised, [first, silent, raised])

    counted = ('goal:\n  source: metric\n  metric: "sh m.sh"\n  budget: 1\n  on_spent: stop\n')
    root, path, digest = project("counted", counted)
    (Path(root) / "m.sh").write_text("read c < code; echo short; exit $c\n", encoding="utf-8")
    (Path(root) / "code").write_text("1\n", encoding="utf-8")
    ledger.init(path, "7", ["the export carries the field"])
    ask(root, "s1")
    first = ask(root, "s2").get("systemMessage", "")
    (Path(root) / "code").write_text("2\n", encoding="utf-8")
    check("a metric still short under another exit status is not said again",
          "the metric short" in first and ask(root, "s3") == {}, [first, ask(root, "s4")])

    root, path, digest = project("uncounted", condition)
    ledger.init(path, "7", ["the export carries the field"])
    counting = ledger.iterate

    def refused(*_: object, **__: object) -> int:
        raise OSError("the store refused the write")

    ledger.iterate = refused
    try:
        uncounted = ask(root, "u1").get("systemMessage", "")
    finally:
        ledger.iterate = counting
    check("a return that could not be counted names what is open by id, never by its text",
          "could not be counted" in uncounted and "c1 stated" in uncounted
          and "the export carries the field" not in uncounted, uncounted)

    print("\nAsserting the carrier gives the metric its time:")
    loaded: object = json.loads(CARRIER.read_text(encoding="utf-8"))
    timeouts = [_block(handler).get("timeout")
                for entry in _items(_block(_block(loaded).get("hooks")).get(CARRIER_EVENT))
                for handler in _items(_block(entry).get("hooks"))
                if any("check_reply_defers_nothing.py" in _text(arg)
                       for arg in _items(_block(handler).get("args")))]
    given = timeouts[0] if len(timeouts) == 1 else None
    check(f"the carrier's timeout for this hook exceeds the metric's {METRIC_TIMEOUT}s",
          isinstance(given, int) and given > METRIC_TIMEOUT + 5, timeouts)
    check(f"and the hook's whole budget, {STOP_BUDGET_SECONDS}s, with room to answer",
          isinstance(given, int) and given >= STOP_BUDGET_SECONDS + 5, timeouts)
    return failures


def _transcript(where: Path, name: str, lines: Sequence[str]) -> str:
    """A planted transcript holding `lines`, its path as a payload names it."""
    path = where / f"{name}.jsonl"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(path)


def _one_prompt(where: Path) -> str:
    """A planted transcript holding one person prompt and nothing else: a turn that ran nothing."""
    import entering  # noqa: PLC0415 -- the path is set by the suite's reader import

    return _transcript(where, "one-prompt", [entering._prompt("a question")])


def _entry_suite(planted: Path) -> int:
    """Assert the entry arm on planted transcripts: what hands back, what is silent, what reports.

    ⛔ Every plant is a transcript, never a reply: the arm reads the turn's tool calls, and the
    one assertion about the reply plants a reply that claims the leg was entered and still
    expects the hand-back.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import entering as e  # noqa: PLC0415 -- the path is set one line up

    failures = 0

    def check(label: str, ok: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}                   {label}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    where = planted / "entry"
    where.mkdir(parents=True, exist_ok=True)
    # ⛔ Both projects are the reader's own example, which loads: a configuration that does not
    # load reads either entry as entered, and would hold the route assertions below to nothing.
    skill_root = Path(_goal_project(where / "skill", ""))
    stated = skill_root / ".claude" / "mjolnir.yaml"
    stated.write_text(stated.read_text(encoding="utf-8").replace(
        "carriers:\n", "carriers:\n  implement: skill\n", 1), encoding="utf-8")
    unmapped = _goal_project(where / "unmapped", "")
    for project_root in (str(skill_root), unmapped):
        mapped, _ = implementing_route(project_root)
        check(f"the planted project loads, stating carriers.implement as {mapped!r}",
              mapped == ("skill" if project_root == str(skill_root) else ""), mapped)
    bare = where / "bare"
    bare.mkdir(exist_ok=True)

    def bash(use: str, command: str, printed: str, error: bool = False) -> list[str]:
        return [e._use(use, "Bash", {"command": command}), e._result(use, printed, error)]

    take = bash("c1", "python3 p/scripts/claim.py take --repo-root r --item 7 --tree-dir t",
                "claimed `feature/7-the-export`: published and cut from `main`.")
    refused_take = bash("c1", "python3 p/scripts/claim.py take --repo-root r --item 7; echo x",
                        "refused: the claim on `feature/7-the-export` is taken.")
    enter = [e._use("w1", "EnterWorktree", {"path": "/t/7"}), e._result("w1", "Entered worktree")]
    enter_refused = [e._use("w1", "EnterWorktree", {"path": "/t/7"}),
                     e._result("w1", "refused: agents running", True)]

    def skill(name: str, error: bool = False) -> list[str]:
        return [e._use("k1", "Skill", {"skill": name}),
                e._result("k1", f"Launching skill: {name}", error)]

    def route(answer_json: str) -> list[str]:
        return bash("r1", 'python3 p/scripts/config.py --route-for "lab" "t"; echo "exit $?"',
                    answer_json + "\nexit 0")

    def decide(printed: str) -> list[str]:
        return bash("d1", 'python3 p/scripts/orchestrate.py decide; echo "exit $?"', printed)

    upstream = bash("u1", "git rev-parse --abbrev-ref --symbolic-full-name @{upstream}",
                    "fatal: no upstream configured", True)
    reply_804 = ("Start: #7 claimed, tree entered. The item's work is starting now through the "
                 "implementing role.")
    shape_804 = [e._prompt("start"), *take, *enter, *upstream,
                 *decide('{"mode": "none", "runs": false}\nexit 3'),
                 *route('{"routed": false, "carrier": null}')]

    def ask(root: str, lines: Sequence[str], turn: str, reply: str = reply_804,
            **extra: object) -> Answer:
        # ⛔ Each planted turn's prompt carries its own id, as a live one does (measured): the
        # guard is keyed on the prompt that opened the turn, so plants sharing one bare prompt
        # would share one hand-back and every assertion after the first would read it spent.
        bare = e._prompt("start")
        own = [e._prompt("start", turn) if line == bare else line for line in lines]
        payload: dict[str, object] = {"last_assistant_message": reply, "prompt_id": turn,
                                      "session_id": "entry-suite", "cwd": root,
                                      "transcript_path": _transcript(where, turn, own)}
        payload.update(extra)
        return answer(payload)

    def brief(said: Answer) -> str:
        return said.get("hookSpecificOutput", {}).get("additionalContext", "")

    root = str(skill_root)
    print("\nAsserting the entry arm reads the turn's tool calls, not the reply:")
    blocked = ask(root, shape_804, "e-804")
    check("the #804 shape hands the turn back, naming the claim, the entry and no next leg",
          blocked.get("decision") == "block" and "took a claim" in brief(blocked)
          and "no call after the entry entered the next leg" in brief(blocked)
          and ENTRY_ASK in brief(blocked), blocked)
    claimed_entered = ("Start: #7 claimed. The implementing role was entered through "
                       "`mjolnir:implement` and the work is done.")
    check("a reply naming mjolnir:implement as entered, over the same calls, is still handed back",
          ask(root, shape_804, "e-reply", claimed_entered).get("decision") == "block")

    print("\nAsserting each end entered after the entry is answered with nothing:")
    check("a later Skill naming mjolnir:implement",
          ask(root, [*shape_804, *skill("mjolnir:implement")], "e-k") == {})
    check("a later Skill naming the bare implement skill",
          ask(root, [*shape_804, *skill("implement")], "e-k2") == {})
    routed = [*shape_804[:-2], *route('{"routed": true, "carrier": "lab-runner", "kind": "skill"}')]
    check("a Skill naming the carrier the turn's --route-for answer printed",
          ask(root, [*routed, *skill("lab-runner")], "e-r") == {})
    check("⛔ and that carrier unentered is still handed back",
          ask(root, routed, "e-r0").get("decision") == "block")
    for leg in ("script", "plan", "leg"):
        pipeline = [*shape_804[:5], *upstream, *decide('{"mode": "workflow", "runs": true}'),
                    *bash("o2", f"python3 p/scripts/orchestrate.py {leg} --item 7", "{}")]
        check(f"orchestrate.py decide running a pipeline, then orchestrate.py {leg}",
              ask(root, pipeline, f"e-p-{leg}") == {})
    decided_only = [*shape_804[:5], *decide('{"mode": "workflow", "runs": true}')]
    check("⛔ and a pipeline decided with nothing run after it is still handed back",
          ask(root, decided_only, "e-p0").get("decision") == "block")

    print("\nAsserting each stated stop after the entry is answered with nothing:")
    # What each exit prints, as `orchestrate.py main` prints it: exit 1 a `refused` object on
    # stdout, exit 2 a configuration error on stderr and nothing on stdout.
    for code, printed in ((1, '{\n  "refused": "a leg cannot be entered"\n}'),
                          (2, "carriers.review: is `command` (the reader's refusal)")):
        stop = [*shape_804[:5], *decide(printed)]
        check(f"orchestrate.py decide exiting {code}", ask(root, stop, f"e-d{code}") == {})
    chained = [*shape_804[:5], *bash(
        "d2", "python3 p/orchestrate.py decide && python3 p/orchestrate.py script --item 7",
        '{"mode": "workflow", "runs": true}\n{"script": "..."}')]
    check("decide and script chained in one shell call is the pipeline entered",
          ask(root, chained, "e-chain") == {})
    person = [*shape_804[:5], *route('{"routed": true, "carrier": null, "kind": "person"}'),
              *bash("b1", "python3 p/scripts/claim.py brief --item 7", "brief: ...")]
    check("a route to the person, then claim.py brief", ask(root, person, "e-person") == {})
    refused_brief = [*person[:-2], *bash("b1", "python3 p/scripts/claim.py brief --item 7",
                                         "brief: lacks the tree path", True)]
    check("a route to the person, then a claim.py brief that exited 1 naming what it lacks",
          ask(root, refused_brief, "e-person-refused") == {})
    check("⛔ and a route to the person with no brief is still handed back",
          ask(root, person[:-2], "e-person0").get("decision") == "block")
    two = [*shape_804[:5], *route("config: carrier_routes: routes this item to `a` and to `b`")]
    check("a --route-for answer that is a stop", ask(root, two, "e-two") == {})
    check("a refused Skill invocation of the routed carrier",
          ask(root, [*routed, *skill("lab-runner", error=True)], "e-rref") == {})

    print("\nAsserting a turn that never got that far is answered with nothing:")
    check("no claim.py take", ask(root, [e._prompt(), *enter], "e-none") == {})
    check("a claim.py take that was refused, inside a command that exited 0",
          ask(root, [e._prompt(), *refused_take, *enter], "e-refused") == {})
    without_item = bash("c1", "python3 p/scripts/claim.py take --no-item --repo-root r "
                              "--branch chore/notes --tree t/notes",
                        "claimed `chore/notes`: published and cut from `main`.")
    wrapped = bash("c1", "python3 p/scripts/claim.py take --repo-root r \\\n  --branch chore/notes "
                         "--tree t/notes \\\n  --no-item",
                   "claimed `chore/notes`: published and cut from `main`.")
    with_item = bash("c1", "python3 p/scripts/claim.py take --repo-root r "
                           "--branch chore/notes --tree t/notes",
                     "claimed `chore/notes`: published and cut from `main`.")
    check("a claim that says it has no issue, which no implementing role follows",
          ask(root, [e._prompt(), *without_item, *enter], "e-no-item") == {})
    check("⛔ and so where the command is wrapped before the flag",
          ask(root, [e._prompt(), *wrapped, *enter], "e-no-item-wrapped") == {})
    check("⛔ and the same turn without the flag is still handed back",
          ask(root, [e._prompt(), *with_item, *enter], "e-no-flag").get("decision") == "block")
    check("the claim taken and the entry refused",
          ask(root, [e._prompt(), *take, *enter_refused], "e-enter-refused") == {})
    check("a turn that ran no start: a question answered in a session holding an item",
          ask(root, [*shape_804, e._prompt("what does c2 mean?"),
                     *bash("q1", "cat c2.md", "c2")], "e-question") == {})
    check("the claim and the entry in an earlier turn, this turn holding neither",
          ask(root, [*shape_804, e._prompt("and?")], "e-earlier") == {})
    check("a peer agent's message opens no turn: the start turn's calls still read",
          ask(root, [*shape_804, e._meta("Another Claude session sent a message")],
              "e-peer").get("decision") == "block")

    print("\nAsserting the guard and the payloads the arm stays out of:")
    second = ask(root, shape_804, "e-804")
    check("a second stop in the same turn hands nothing back, and tells the person why",
          "decision" not in second and "hookSpecificOutput" not in second
          and "Nothing more is asked" in second.get("systemMessage", ""), second)
    check("a payload with stop_hook_active set",
          ask(root, shape_804, "e-active", stop_hook_active=True) == {})
    check("a payload naming an agent_id", ask(root, shape_804, "e-agent", agent_id="a1") == {})
    check("a project stating no configuration", ask(str(bare), shape_804, "e-bare") == {})
    both = ask(root, shape_804, "e-both", _plant_for_a_finding())
    check("a parked reply over the #804 shape is one hand-back carrying both asks",
          both.get("decision") == "block" and ENTRY_ASK in brief(both)
          and "Work this reply names" in brief(both), both)
    again = ask(root, shape_804, "e-both", _plant_for_a_finding())
    check("and the next stop on that turn is handed back by neither arm",
          "decision" not in again, again)

    print("\nAsserting an unread transcript is said, never handed back:")
    missing_payload = answer({"last_assistant_message": reply_804, "prompt_id": "e-u1",
                              "session_id": "entry-unread", "cwd": root,
                              "transcript_path": str(where / "no-such.jsonl")})
    check("an absent transcript is a systemMessage naming it unread, and no decision",
          "decision" not in missing_payload
          and "was not read" in missing_payload.get("systemMessage", ""), missing_payload)
    garbage = Path(_transcript(where, "garbage", ["not json", "{also not"]))
    unparsed = answer({"last_assistant_message": CLEAN, "prompt_id": "e-u2",
                       "session_id": "entry-unparsed", "cwd": root,
                       "transcript_path": str(garbage)})
    check("a transcript with no record that parses is said too",
          "decision" not in unparsed and "holds no record" in unparsed.get("systemMessage", ""),
          unparsed)
    unnamed = answer({"last_assistant_message": CLEAN, "prompt_id": "e-u3",
                      "session_id": "entry-unnamed", "cwd": root})
    check("a payload naming no transcript is said", "names no transcript"
          in unnamed.get("systemMessage", ""), unnamed)
    check("and said once per session",
          answer({"last_assistant_message": CLEAN, "prompt_id": "e-u4",
                  "session_id": "entry-unnamed", "cwd": root}) == {})

    print("\nAsserting the guard is keyed on the turn the person's prompt opened:")
    opened = [e._prompt("start", "p-opened"), *shape_804[1:]]
    first = ask(root, opened, "e-opened-1")
    check("the start turn is handed back once", first.get("decision") == "block", first)
    notified = [*opened, e._record("user", "<task-notification>\n<task-id>a1</task-id>\n"
                                           "<status>completed</status>\n</task-notification>")]
    later = ask(root, notified, "e-opened-2")
    check("a turn a notification opens, with its own prompt_id, is not handed back again",
          "decision" not in later, later)
    check("and the person is told nothing more is asked",
          "Nothing more is asked" in later.get("systemMessage", ""), later)
    import time  # noqa: PLC0415 -- only the budget assertion reads the clock

    spent_budget = entry_reading({"transcript_path": _transcript(where, "budget", shape_804),
                                  "cwd": root}, deadline=time.monotonic())
    check("a reading the hook's budget leaves no time for is a report, not a hand-back",
          "budget" in spent_budget.get("report", "") and "missing" not in spent_budget,
          spent_budget)

    print("\nAsserting the route where no implementing role is mapped:")
    edit = [e._use("x1", "Edit", {"file_path": "/t/7/a.py"}), e._result("x1", "updated")]
    check("an Edit after the entry is the work begun, and answered with nothing",
          ask(unmapped, [*shape_804, *edit], "e-n-edit") == {})
    check("ending at the entry is handed back",
          ask(unmapped, shape_804, "e-n-end").get("decision") == "block")
    check("work done only through Bash is handed back (the stated limit)",
          ask(unmapped, [*shape_804, *bash("x2", "sed -i s/a/b/ a.py", "")],
              "e-n-bash").get("decision") == "block")
    check("an Edit that errored does not count",
          ask(unmapped, [*shape_804, e._use("x1", "Edit", {}), e._result("x1", "no", True)],
              "e-n-err").get("decision") == "block")
    check("an Edit before the entry does not count",
          ask(unmapped, [e._prompt(), *take, *edit, *enter], "e-n-before").get("decision")
          == "block")
    check("⛔ and where the implementing skill is mapped, an Edit is not its entry",
          ask(root, [*shape_804, *edit], "e-s-edit").get("decision") == "block")

    print("\nAsserting the entry reading on this repository's own measured shape:")
    measured = [e._prompt("start"), *bash(
        "m1", 'for i in 809 810; do python3 claim.py take --item $i && break; done',
        "refused: the claim on `feature/809-event` is taken.\n"
        "claimed `feature/810`: published and cut from `main`."), *enter]
    check("a loop whose last take was claimed is a claim taken",
          ask(root, measured, "e-loop").get("decision") == "block")
    check("and the measured Skill result, 'Launching skill: mjolnir:implement', enters it",
          ask(root, [*measured, *skill("mjolnir:implement")], "e-loop-k") == {})
    return failures


def _log_suite(planted: Path) -> int:
    """Assert what each arm leaves in the hand-back log, and that the log changes no answer."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import config as reader  # noqa: PLC0415 -- the path is set one line up
    import entering as e  # noqa: PLC0415
    import ledger  # noqa: PLC0415
    import stop_log  # noqa: PLC0415

    failures = 0

    def check(label: str, ok: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}                   {label}"
              + ("" if ok else f": {detail}"))
        failures += 0 if ok else 1

    print("\nAsserting what a hand-back leaves in the log:")
    check("every form the pattern names is a reason the log knows, and no other",
          set(PARKED.groupindex) | {"open_items_section", "still_open_section"}
          == set(stop_log.REASONS["grammar"]) and PARKED.groups == len(PARKED.groupindex))
    alarm = "- **Next step:** your review; the work ends here"
    bare = parked_forms(alarm, re.compile(r"^\s*Next step:", re.I))
    check("⛔ the scripted reply is reproduced: arm grammar, form next_step, on a line only the "
          "bare name was excused on", [form for form, _ in bare] == ["next_step"], bare)
    check("and is excused as § 8's line now", parked_forms(alarm) == [], parked_forms(alarm))

    where = planted / "log"
    where.mkdir()
    marker = "MARKER-7f3a"
    parked = f"The guard is wired. {marker}\n\n## Next steps\n\nWire the carrier.\n"
    plain = _one_prompt(where)
    take = e._use("c1", "Bash", {"command": "python3 p/scripts/claim.py take --item 7"})
    took = e._result("c1", "claimed `feature/7-x`: published and cut from `main`.")
    enter = [e._use("w1", "EnterWorktree", {"path": "/t/7"}), e._result("w1", "Entered worktree")]

    def started(turn: str) -> str:
        return _transcript(where, turn, [e._prompt("start", turn), take, took, *enter])

    def project(name: str, goal: str = "") -> str:
        root = _goal_project(where / name, goal)
        if goal:
            ledger.init(ledger.path_for(reader.load(root), root, "7"), "7", ["the export has it"])
        return root

    def ask(root: str, turn: str, transcript: str, reply: str) -> Answer:
        return answer({"last_assistant_message": reply, "prompt_id": turn, "session_id": "log",
                       "cwd": root, "transcript_path": transcript})

    def log_of(root: str) -> Path:
        log = stop_log.store(root)
        if log is None:
            raise AssertionError("a planted repository has no log")
        return log

    def kept(root: str) -> list[dict[str, list[str]]]:
        return [one.arms for one in stop_log.fold(stop_log.events(log_of(root))[0])]

    goal = "goal:\n  source: condition\n  budget: 9\n  on_spent: stop\n"
    root = project("grammar")
    ask(root, "l1", plain, parked)
    check("⛔ the grammar arm leaves one record, naming the form", kept(root)
          == [{"grammar": ["next_step"]}], kept(root))
    ask(root, "l1", plain, parked)
    ask(root, "l2", plain, CLEAN)
    check("⛔ a turn already handed back leaves none, and nor does a clean reply",
          len(kept(root)) == 1, kept(root))
    text = b"".join(one.read_bytes() for one in log_of(root).glob("*.jsonl"))
    check("⛔ no word of the reply is in the log",
          marker.encode() not in text and b"Wire the carrier" not in text)
    root = project("entry")
    ask(root, "l3", started("l3"), CLEAN)
    ask(root, "l4", started("l4"), parked)
    check("⛔ the entry arm leaves one, and where it carries a grammar finding one naming both",
          kept(root) == [{"entry": ["no_next_leg"]},
                         {"entry": ["no_next_leg"], "grammar": ["next_step"]}], kept(root))
    root = project("goal", goal)
    ask(root, "l5", plain, CLEAN)
    ask(root, "l6", plain, parked)
    check("⛔ the goal arm leaves one, and where it carries a grammar finding one naming both",
          kept(root) == [{"goal": ["open_goal"]},
                         {"goal": ["open_goal"], "grammar": ["next_step"]}], kept(root))
    unstated = Path(project("unstated"))
    (unstated / reader.CONFIG_PATH).unlink()
    ask(str(unstated), "l7", plain, parked)
    check("a project stating no configuration keeps none", kept(str(unstated)) == [],
          kept(str(unstated)))

    # The outcome, filled by the hook itself at the session's next stop.
    root = project("filled")
    ask(root, "l8", plain, parked)
    call: object = json.loads(e._use("u1", "Bash", {"command": "true"}))
    after = _block(call)
    after["timestamp"] = "2999-01-01T00:00:00.000Z"
    lived = _transcript(where, "one-prompt", [e._prompt("a question"), json.dumps(after)])
    stopping: dict[str, object] = {
        "last_assistant_message": CLEAN, "prompt_id": "l8", "session_id": "log", "cwd": root,
        "transcript_path": lived, "stop_hook_active": True}
    code = hook(io.StringIO(json.dumps(stopping)), io.StringIO())
    outcomes = [one.outcome for one in stop_log.fold(stop_log.events(log_of(root))[0])]
    check("⛔ the next stop fills what followed the hand-back", code == 0 and outcomes == ["tool"],
          outcomes)

    # ⛔ Each arm asked twice over the same reply, the log writable and then a file in its place.
    _one_prompt(where)
    for arm, stated, transcript in (("grammar", "", False), ("entry", "", True),
                                    ("goal", goal, False)):
        root = project(f"unwritable-{arm}", stated)
        path = Path(ledger.path_for(reader.load(root), root, "7"))
        held = path.read_bytes() if path.is_file() else None
        reply = CLEAN if arm == "entry" else parked
        first = ask(root, f"{arm}-a", started(f"{arm}-a") if transcript else plain, reply)
        log = log_of(root)
        for one in sorted(log.iterdir()):
            one.unlink()
        log.rmdir()
        log.write_text("a file where the store would be\n", encoding="utf-8")
        if held is not None:
            path.write_bytes(held)
        second = ask(root, f"{arm}-b", started(f"{arm}-b") if transcript else plain, reply)
        check(f"⛔ with a log that cannot be written the {arm} arm answers as before",
              first.get("decision") == "block" and first == second, (first, second))
    return failures


def self_test() -> int:
    """Assert the arm reddens where it must, stays green where it must, and that
    the answer asks for the work rather than for text.

    ⛔ The retired asks are asserted **absent**, by their own opening words. A
    check that merely stopped calling them would pass a file that still carried
    one, and the whole ruling behind this change is that no answer here asks for
    prose.
    """
    import subprocess  # noqa: PLC0415 -- the suite alone builds a repository

    failures = 0

    print("Asserting each planted parking reddens:")
    for name, label, reply in REDDENS:
        found = findings(reply)
        if found:
            print(f"  ok                     {label}")
        else:
            print(f"  FAIL                   {label}: nothing fired on {name}")
            failures += 1

    print("\nAsserting each carved sense stays green:")
    for name, label, reply in STAY_GREEN:
        found = findings(reply)
        if not found:
            print(f"  ok                     {label}")
        else:
            print(f"  FAIL                   {label}: {found[0][:110]}")
            failures += 1

    print("\nAsserting a leftover is read in a landing and asks for its own removal:")
    question = "The tree is gone and one volume stayed. Should I delete the volume?\n"
    for label, ok, detail in (
        ("⛔ the question alone reddens once the session's item has landed",
         findings(question) == [] and len(findings(question, True)) == 1, findings(question, True)),
        ("⛔ each leftover form reddens as a leftover and as nothing else",
         all(len(found := findings(reply)) == 1 and found[0].startswith(LEFTOVER)
             for name, _, reply in REDDENS if name == "no leftover is handed over"), REDDENS[-10:]),
        ("⛔ a landed item's leftover is asked for by removal, and nothing is reopened or filed",
         ASK_LEFTOVER in (said := context(findings(question, True), True, "", {
             "held": False, "landed": True, "item": "7", "why": "its branch has landed"}))
         and not _reopens(said, "7") and "filing role" not in said, said),
        ("⛔ a leftover beside other work asks for both",
         ASK_LEFTOVER in (said := context(findings(question + "\nNext steps: the rerun.\n", True),
                                          True, "", {"held": True})) and ASK in said, said),
        ("and other work alone is asked for as it was",
         ASK_LEFTOVER not in context(["Completeness: a"], True), ""),
        ("the leftover's ask defers nothing",
         not [phrase for phrase in DEFERRALS if phrase in ASK_LEFTOVER.lower()], ASK_LEFTOVER),
    ):
        print(f"  {'ok  ' if ok else 'FAIL'}                   {label}" + ("" if ok else f": {detail}"))
        failures += 0 if ok else 1

    print("\nAsserting the answer the harness reads:")
    # ⛔ A fresh marker directory, because the one-hand-back guard keeps state on
    # disk: a self-test sharing it with a previous run reads its own turn id as
    # already spent, and the first assertion below then fails on a check that is
    # working. Measured — this line was dropped once and that is exactly what it did.
    os.environ["CLAUDE_PLUGIN_DATA"] = tempfile.mkdtemp(prefix="reply-defers-nothing-self-test-")
    # ⛔ Every payload below names the project it is answered for, because this
    # arm answers nothing in one that states no configuration. A payload naming
    # none would be read against whatever directory the suite was launched from,
    # which passes here and holds nothing on a machine that runs it elsewhere.
    planted = tempfile.mkdtemp(prefix="reply-defers-nothing-projects-")
    quiet = _one_prompt(Path(planted))
    adopted = _a_configured_root(Path(planted) / "adopted")
    bare = str(Path(planted) / "bare")
    os.makedirs(bare, exist_ok=True)
    reply = _plant_for_a_finding()
    # ⚠️ The planted project is no repository, so it holds no item and the ask it is handed is a
    # new item's (issue 736); the held route is `_holding_suite`'s to assert.
    asked = route(held_item(adopted))
    if asked.startswith("This session holds no open item") and ASK not in asked:
        print("  ok                     the planted project, no repository, is asked for a new item")
    else:
        print(f"  FAIL                   the planted project was read as holding an item: {asked}")
        failures += 1
    blocked = answer({"last_assistant_message": reply, "prompt_id": "turn-A", "cwd": adopted, "transcript_path": quiet})
    said = blocked.get("hookSpecificOutput", {}).get("additionalContext", "")
    if blocked.get("decision") == "block" and asked in said:
        print("  ok                     a finding blocks the stop and asks for the work")
    else:
        print(f"  FAIL                   a finding did not block, or did not ask: {blocked}")
        failures += 1

    # ⛔ Asserted on the answer and not on `decision` alone: context handed back
    # continues the turn whether or not the answer blocks, so an arm that stopped
    # blocking but kept injecting would still cost the reader a reply.
    again = answer({"last_assistant_message": reply, "prompt_id": "turn-A", "cwd": adopted, "transcript_path": quiet})
    if ("decision" not in again and "hookSpecificOutput" not in again
            and "one hand-back" in again.get("systemMessage", "")):
        print("  ok                     the same turn is handed back once only, and asks nothing twice")
    else:
        print(f"  FAIL                   the same turn was handed back twice: {again}")
        failures += 1

    unguardable = answer({"last_assistant_message": reply, "cwd": adopted, "transcript_path": quiet})
    if ("decision" not in unguardable
            and "Nothing was handed back" in unguardable.get("systemMessage", "")
            and asked in unguardable.get("hookSpecificOutput", {}).get("additionalContext", "")):
        print("  ok                     a payload naming no turn asks, and says it could not guard")
    else:
        print(f"  FAIL                   an unguardable payload answered wrong: {unguardable}")
        failures += 1

    # ⛔ The whole answer over a landed item, through the payload the harness hands: a repository
    # stating a configuration, the session's tree gone, the reply naming work it does not do.
    landed_root = Path(_goal_project(Path(planted) / "landed", "", branch="trunk"))
    taken = Path(planted) / "landed" / "trees" / "7-x"
    subprocess.run(["git", "-C", str(landed_root), "worktree", "add", "-q", str(taken), "-b",
                    "feature/7-x"], check=True, capture_output=True)
    holder.record(taken, "session-landed")
    subprocess.run(["git", "-C", str(landed_root), "worktree", "remove", "--force", str(taken)],
                   check=True, capture_output=True)
    over_landed = answer({"last_assistant_message": reply, "prompt_id": "turn-landed",
                          "session_id": "session-landed", "cwd": str(landed_root),
                          "transcript_path": quiet})
    handed = over_landed.get("hookSpecificOutput", {}).get("additionalContext", "")
    if over_landed.get("decision") == "block" and _reopens(handed, "7"):
        print("  ok                     a landed item's reply naming work not done is handed back "
              "to reopen it")
    else:
        print(f"  FAIL                   a landed item was not routed to reopening: {over_landed}")
        failures += 1
    # The later reply of issue 894: a question alone, the landing read off where the session stands.
    over_leftover = answer({"last_assistant_message": question, "prompt_id": "turn-leftover",
                            "session_id": "session-landed", "cwd": str(landed_root),
                            "transcript_path": quiet})
    handed = over_leftover.get("hookSpecificOutput", {}).get("additionalContext", "")
    if (over_leftover.get("decision") == "block" and ASK_LEFTOVER in handed
            and not _reopens(handed, "7")):
        print("  ok                     its leftover is handed back to be removed, not reopened")
    else:
        print(f"  FAIL                   a landed item's leftover was answered: {over_leftover}")
        failures += 1

    print("\nAsserting no answer asks for text, and none defers:")
    branches: list[tuple[str, list[str], bool, str]] = [
        ("a hand-back", ["Completeness: a"], True, ""),
        ("an unguarded finding", ["Completeness: a"], False, "the guard could not keep state"),
    ]
    # The opening words of the two retired asks. ⚠️ Their own strings, so a
    # reworded reinstatement passes — what catches that is the ASK assertion
    # above, which holds the answer to carrying this one and nothing else.
    retired = ("name the span above", "give the text that stands in its place",
               "Re-send this reply corrected", "the reply is not sent again")
    for label, planted_found, planted_block, planted_unguarded in branches:
        text = context(planted_found, planted_block, planted_unguarded)
        asks_text = [phrase for phrase in retired if phrase in text]
        defers = [phrase for phrase in DEFERRALS if phrase in text.lower()]
        if ASK in text and not asks_text and not defers:
            print(f"  ok                     {label}: asks for the work, no text, no deferral")
        else:
            why = (f"asks for text: {asks_text}" if asks_text
                   else f"defers: {defers}" if defers else "does not carry the ask")
            print(f"  FAIL                   {label}: {why}")
            failures += 1

    print("\nAsserting a reply in register produces no answer at all:")
    if not answer({"last_assistant_message": CLEAN, "prompt_id": "turn-B", "cwd": adopted, "transcript_path": quiet}):
        print("  ok                     a clean reply is answered with nothing")
    else:
        print("  FAIL                   a clean reply produced an answer")
        failures += 1
    if not answer({"prompt_id": "turn-C", "cwd": adopted, "transcript_path": quiet}):
        print("  ok                     a turn carrying no reply is answered with nothing")
    else:
        print("  FAIL                   a turn with no reply produced an answer")
        failures += 1

    # ⛔ The same parked reply in a project that states no configuration, which is
    # this arm's scope rather than a property of the text: the hand-back has to be
    # absent, and so does the report that stands in for it.
    print("\nAsserting a project that states no configuration is answered with nothing:")
    silent = answer({"last_assistant_message": reply, "prompt_id": "turn-D", "cwd": bare, "transcript_path": quiet})
    if silent == {}:
        print("  ok                     a parked reply there is answered with nothing at all")
    else:
        print(f"  FAIL                   an unconfigured project was answered {silent}")
        failures += 1
    # ⛔ And no marker was written for that turn, which is the half a silent
    # answer hides: a project adopting the toolkit mid-turn would otherwise find
    # its one hand-back already spent by the turn nothing was held in.
    spent = answer({"last_assistant_message": reply, "prompt_id": "turn-D", "cwd": adopted, "transcript_path": quiet})
    if spent.get("decision") == "block":
        print("  ok                     and that turn's one hand-back was not spent by it")
    else:
        print(f"  FAIL                   the turn arrived already handed back: {spent}")
        failures += 1

    failures += _holding_suite(Path(planted))
    failures += _goal_suite()
    failures += _entry_suite(Path(planted))
    failures += _log_suite(Path(planted))

    print("\nAsserting the carrier still calls this script on the event carrying a reply:")
    carrier = CARRIER.read_text()
    if not check_the_carrier_still_calls_this(carrier):
        print("  ok                     the carrier as it stands registers this script")
    else:
        for finding in check_the_carrier_still_calls_this(carrier):
            print(f"  FAIL                   {finding}")
            failures += 1
    for label, plant in CARRIER_PLANTS:
        if check_the_carrier_still_calls_this(plant(carrier)):
            print(f"  ok                     {label}")
        else:
            print(f"  FAIL                   {label}: stayed green")
            failures += 1

    print("\nAsserting the hook fails open and names the failure:")
    out = io.StringIO()
    code = hook(io.StringIO("not json at all"), out)
    printed = out.getvalue()
    if code == 0 and "did not run" in printed:
        print("  ok                     a payload it cannot read is answered, not raised")
    else:
        print(f"  FAIL                   a broken payload answered {code}: {printed[:120]}")
        failures += 1

    print()
    if failures:
        print(f"{failures} assertion(s) failed.")
        return 1
    print("All assertions held.")
    return 0


def main(argv: list[str]) -> int:
    unknown = [a for a in argv if a != "--self-test"]
    if unknown:
        print(f"unrecognised argument(s): {' '.join(unknown)}\n\n{__doc__}")
        return 2

    if "--self-test" not in argv:
        return hook(sys.stdin)

    if self_test():
        return 1
    problems = check_the_carrier_still_calls_this(CARRIER.read_text(encoding="utf-8"))
    print()
    print(f"  {'FAIL' if problems else 'ok  '}  the carrier still calls this script")
    if problems:
        print(f"\n{len(problems)} problem(s):\n")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    # ⛔ The run prints what it holds and what it does not, because the second
    # half is the part that reads later as coverage. One arm is held here; every
    # other property of a reply is a rule the surface states and a session
    # loads, and no check in this tree reads one.
    print(
        f"\n{len(HELD)} grammar checks held: work the reply names and the turn does not do, and "
        "what a landed item's stack left put to the person. "
        f"{len(REDDENS)} planted parkings redden, {len(STAY_GREEN)} carved senses stay green. "
        "The goal arm held on planted ledgers and metrics: open criteria and a short metric "
        "hand back, a spent budget stops, an unreadable goal reports. "
        "No property of prose is held by anything here."
    )
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
