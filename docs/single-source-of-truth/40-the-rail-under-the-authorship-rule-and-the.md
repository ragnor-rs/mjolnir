## The rail under the authorship rule, and the three halves it does not reach

`plugins/mjolnir/scripts/strip_attribution.py --self-test` runs in the `Attribution rail` workflow,
with no credential and no network. The rule is
[schema § 6 → The rail](../../plugins/mjolnir/config/schema/09-s6-commit-behaviour.md#the-rail-under-the-authorship-rule-and-the-three-halves-it-cannot-reach)
and the rail is **a hook, not a setting or an instruction**. An agent setting is reported not
honoured when the commit is made by a shell command rather than through an internal commit path —
the common case for a procedure made of commands — and an instruction in a project's rules file
survives neither a compaction nor a new agent. It is a git hook and not one of
[§ 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#7-carrier)'s: a different mechanism with a different
lifecycle, and the two are not merged.

**The install route.** Three answers were available: install the rail into whatever directory git
answers with, install it into a tracked directory selected by `core.hooksPath`, or drop the
capability. The first is what a repository stating nothing gets, and the second is honoured wherever
a repository has already chosen it, by
[§ 6 → The rail](../../plugins/mjolnir/config/schema/09-s6-commit-behaviour.md#the-rail-under-the-authorship-rule-and-the-three-halves-it-cannot-reach)
— the install step reads the repository's own scope and picks neither. Against the first: `.git/` is
not cloned, so the rail is absent in a fresh clone, and the tracked-directory route does carry the
file. But neither route survives a clone: `core.hooksPath` is repository configuration rather than
content, so the tracked route produces a file that is present and **not called** — which reads as
installed to anything that looks — while an absent file reads as absent. Both need one command after
a clone, so what the route changes is the shape of the gap and not whether there is one. Dropping
the capability is refused because the rule binds every commit.

**What the suite holds.** A tool trailer out and the rest of the message unchanged byte for byte; a
human co-author kept; a squashed message with both kinds interleaved losing every tool line and
keeping every human one; a second pass over the first pass's output changing nothing; a message that
is nothing but attribution refused with the file left as it was, rather than written out empty; the
trailing run of blank lines a removed final trailer leaves behind taken off, a message with no final
newline among the shapes; and the hook's own invocation — one argument, written in place — run as a
process against a planted message file. The arm that makes every block load-bearing is asked of the
*first* block, the one a rule scoped to the final paragraph keeps; a count over the whole message
stays green against that defect.

**The address decides and the display name decides nothing.** The vendor product name in use here is
also an ordinary given name, so the suite plants a person carrying it with an address of their own
and asserts the line survives; a match on the product word in the display name reddens that arm and
two others. The domain comparison is held against a domain that *ends* with a vendor's and one that
merely starts with it, both of which belong to whoever registered them; against a subdomain, which
does not; against the host's own marker for an account that is not a person, in the address and in
the display name alike; against a trailer carrying no address at all, which is kept; against the
token's own spellings and spacings; against a `Signed-off-by` naming the same vendor, which is a
person's attestation and is left alone; and against a line that merely quotes a trailer in prose.

That marker is the one read of the whole trailer and is the stated exception to the address rule —
[§ 6 → The rail](../../plugins/mjolnir/config/schema/09-s6-commit-behaviour.md#the-rail-under-the-authorship-rule-and-the-three-halves-it-cannot-reach)'s
own second row. Both placements are held — the suffix in the display name and the suffix in the
address — and a plant reading the address alone reddens four arms, so the read is load-bearing; a
statement that the display name decides nothing for this marker would be a rule contradicted by its
own implementation.

**The recognition list is data and is held as data.** No shape identifies a tool, so what is
recognised is a list — vendor domains for the trailer rule, product and vendor spellings for the
generated-by marker, which has no address to read. Every entry is asserted lower case, unspaced,
stated once, and carrying a reason of at least five words; the domains are additionally asserted to
be domains rather than addresses. The marker rule is held on both halves — the phrase and a
recognised name, which is
[§ 6 → The rail](../../plugins/mjolnir/config/schema/09-s6-commit-behaviour.md#the-rail-under-the-authorship-rule-and-the-three-halves-it-cannot-reach)'s
list rule reaching the one line that carries no address — and the suite plants ordinary sentences
carrying the phrase, one of them a sentence about this very rule, and asserts each is kept.

**The copy an adopting repository is given.** Everything above a sentinel line is the rule and is
what the install step vendors; everything below is the renderer and the suite. The arms assert the
rendered copy parses, carries the rule, carries no renderer and no suite, keeps its shebang on the
first line, imports nothing outside the standard library, and **runs as a separate process** to the
same bytes this module produces. It carries none of the suite's planted spellings, and that arm
derives its forbidden set from the planted trailers rather than naming literals, so renaming a
fixture cannot turn it quietly green. A render of a file with no sentinel is refused, asserted by
pointing the renderer at a planted file: with the split taken out, a human's address was vendored
into every adopting repository while every other arm stayed green.

**What the install step's own suite holds about it.** That the rail is written
under the name git calls and in the directory git answered with, executable, marked after the
shebang, byte-identical on a second run, registering no `host.checks` entry, and asking for nothing
— the one registered artifact that reads no configured value, by § 6 making authorship procedure.
And that it fires: a real `git commit` in a fixture repository, through the installed hook, whose
landed message carries the human co-author and not the tool one, the same commit keeping the trailer
once the rail is removed. It fires on all three paths git gives the hook a message file on — an
ordinary commit, an amend and a `--no-ff` merge — since a landing is made of the latter two. The
merge arm has a precondition of its own, that the merge ran on the trunk: a trunk name that
resolves nothing runs the merge on the side branch, which answers *already up to date* and exits 0.

**The three halves no run reaches.** The author and the committer are headers rather than message
text and no hook is given them. A pull request body is seen by no git hook and by no host
equivalent, so that half of the rule is held by the finishing role composing the body, and stated in
that role. Existing history is outside the rule, which is forward-only, and no run here rewrites
any.

**What this repository is not a subject of: whether any particular clone has the rail installed.**
The hook fires on a developer's machine, no workflow observes one, and what reports an absent rail
is the install step's own per-route answer read in the repository; read in this one, from inside a
worktree, it answers that no rail is installed here, with the route's own gap named. One install
covers every worktree: git answers a worktree with the **common** hooks directory, so a session
standing in one is held by whatever the primary checkout installed. This
repository's own history carries no tool trailer at all, so the recognition list is grounded in the
spelling the harness in use is configured to append and in the host's own bot convention. A tool
whose spelling is on neither keeps its trailer, the direction the rail is built to fail in; closing
it means a list entry, never a wider match. A repository stating a non-default `core.commentChar`
has its comment lines counted as content by the emptiness test, which fails safe: the rail does not
abort, and git's own cleanup then strips the comments and aborts on the empty message itself.
