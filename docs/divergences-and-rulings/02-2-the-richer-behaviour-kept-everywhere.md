## 2. The richer behaviour, kept everywhere

Each row is a behaviour that is easy to leave out, and what goes wrong without it.

| Capability | What is lost without it |
|---|---|
| **Three-layer duplicate search** — keyword axes, a keyword-independent component sweep, semantic tiering by meaning, then a confidence-tiered human gate | Reworded duplicates: keyword search alone lets an item be created despite an existing one |
| **Parent-not-duplicate detection** — the request is a *piece* of an open item, so it becomes a check item rather than a new item | A failure that reads exactly like a clean duplicate check: the parent title is broad, the request is specific, and no query connects them |
| **Non-lossy update path** on a confirmed duplicate | What the existing body said. It contradicts a rewrite-never-append rule, and both have a reason, so this is an eighth contradiction |
| **Multi-item decomposition** with an explicit confirmation of the split | One request silently becomes one item |
| **Push safety** — a bare push only where the branch tracks a remote of **the same name**, because a branch cut without disabling tracking tracks the base and a bare push can write to it | A push that writes to the base |
| **Pagination** — a first-page query is a ceiling, and the host CLI's paginate flag does **not** help, because it follows top-level pagination rather than a nested items connection. A round-100 total is the signature of an unfollowed cursor | Silent truncation of the board |
| **An open pull request already populates the "what would close this" reference** | A sweep that asserts a merge which never happened |
| **Argument resolution** — a bare number, an item URL or a pull request URL, and an argument disagreeing with the branch is a stop reporting both values | Silently working on a different item than the one named |
| **CI-answer preconditions** — the tree is clean, a run exists for this commit, the run *executed steps* (a billing-suspended run fails in seconds having started none), and it concluded green | Treating absence of signal as green |
| **Query alias collision** — each field read in one query needs a unique alias or the query throws | A query that throws, and only when it reads more than one field |
| **Verify the merge landed** — both success and refusal can print nothing, so read the state back from the item or the remote ref, never from the exit status | A merge that *has* landed, reported as not having |
| **Ancestry is trustworthy in one direction only** — a true answer proves content landed; a false answer proves nothing, because the base is rebased and hashes are rewritten | Finished trees reported as carrying unpushed commits |
