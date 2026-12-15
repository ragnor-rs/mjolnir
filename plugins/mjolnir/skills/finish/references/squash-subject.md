# Finish: the squash subject, step 8

**Under `method: squash`, the subject of what lands is this role's to pass.** The squash subject
carries the references, and a host appends none of them to a subject it was given. Where the
project's convention puts the item's number, or the change's own, in the subject line of what
lands, that subject is passed explicitly — a host adds the change reference only to a subject it
generates itself, and omitting the subject on a one-commit branch squashes under *that commit's*
message instead, dropping the item reference. No title check can catch either: it reads the
change, and the squash happens after it passed. The subject is permanent on the integration branch,
so this is also the last chance to correct a title that overstates what the change does.
