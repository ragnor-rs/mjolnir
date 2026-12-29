## A released write, against the change that would rewrite it

`plugins/mjolnir/scripts/check_live_data_record.py --self-test` holds
[schema § 35 → A record of the store's state](../../plugins/mjolnir/config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#a-record-of-the-stores-state-is-never-rewritten)
and runs in the `Live data record` check, with no credential and no network.

**What it compares is one intersection**: the paths a live target's own listing command prints,
against the paths this change modifies or deletes. The listing is the project's command and never a
path pattern this check carries, by
[schema § What the procedure models](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls) —
and it is read from live targets only, a store the session is the only user of being one it can
rebuild.

What it holds: a rewrite and a deletion each a problem naming the file and the target; a new write
no problem; a listing command that exits non-zero and one that is not there each a refusal naming
it rather than an empty set, which would read as a store with nothing applied to it; and the
liveness pairing in both directions, including a project with two targets one of each.

The last section of the suite builds a repository and makes one change in it for real, as
[the end-to-end register's own check](21-the-end-to-end-register-against-the-suite.md#the-end-to-end-register-against-the-suite-and-the-change-against-both)
does: the in-memory arms say nothing about the diff, and
[schema § 35 → A record of the store's state](../../plugins/mjolnir/config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#a-record-of-the-stores-state-is-never-rewritten)
names the file rather than a count, so the check is held to what git actually reports.

The diff filter leaves out additions: *pending* writes can be detected as the
paths added since the last release tag, and an adopter who wrote that as their listing command
would be printing the branch's own new writes, which with additions in the filter would refuse
every change the facet exists for. A planted listing command naming the path the change adds holds
that bound.

**What is not held.** Whether a project's listing command answers the question the surface asks —
*what is already applied* rather than *what is pending* — is unreadable here and is the adopter's to
get right; a command answering the second would print this branch's own writes, and the filter above
keeps that from refusing them. A shallow clone has no merge base to read, which the check reports as
*unchecked* rather than as a clean diff, so the shared job it runs in fetches the whole history.
