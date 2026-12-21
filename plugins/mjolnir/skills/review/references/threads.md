# Review: the threads, step 7

## 7. Answer every thread

⛔ **One reply per thread, naming what closed it.** A finding goes where its resolution can be read
back — [*Nothing is deferred*](../../../config/schema/03-the-loop.md#nothing-is-deferred) — so on a host that
distinguishes a resolvable thread from a plain comment it is posted as the first.

Every reply goes through the outward check before it is posted, which is
[`§ 14`](../../../config/schema/17-s14-what-a-role-holds-and-what-may-cross-the.md#nothing-credential-shaped-leaves-for-a-surface-outside-the-project)'s
refusal. A thread reply is the one write in this loop most likely to carry a credential by accident:
it quotes the output of the command that reproduced the finding.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/boundary.py" write --file <the reply> --surface "the thread" \
  --target-root <skills-root> --source-root <the session's opening directory>
```

A refused reply is rewritten, never posted redacted by hand. What the thread needs is the finding,
and the finding is reproducible from the command without its credential.

Collect each thread's identifier before pushing the fix. A fix commit outdates the anchors, and most
threads then report no line at all (eleven of thirteen on one change). The reply still lands by the
comment's own identifier; the thread's is a different one and is what resolution needs. Where the
reply cannot land on the thread at all, it quotes what it is answering, because a client with no
reply-to-thread action writes to the conversation instead.

⛔ **Resolving a thread the same session raised is not this role's act.** Resolution is the host's
record of somebody's judgement, and where the author and the reviewer are one credential, clearing
one's own finding clears the only signal the gate reads with nobody else involved. **Ask**, and
report the refusal as the finding about the gate that it is.

The pass does not end at that ask. A gate reads the host at the moment it runs, so a thread
resolved afterwards re-runs nothing and the stale verdict stands — so this role re-dispatches the
run once the resolution is in, and reports the re-run rather than a check that went green locally.

⛔ **The re-dispatch is [`§ 29`](../../../config/schema/32-s29-the-hosts-run-operations.md#a-dispatch-and-a-re-run-are-the-only-writes-and-each-carries-its-own-go)'s
operation, and it does not happen without a go for *that* dispatch** — the ask above is where that
go is obtained, and an approval given for an earlier ref does not clear this one. The ref is a
branch or a tag, the opposite form from the commit a listing is keyed on:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --port host.runs.kind \
  --invoke dispatch --argument <the workflow> --argument <the branch> \
  --argument <the approval, in the words it was given in> \
  --argument <each input, written name=value>
```

Where the capability is absent the port says what the operator must run by hand, and this role
reports no re-run rather than one it did not make.
