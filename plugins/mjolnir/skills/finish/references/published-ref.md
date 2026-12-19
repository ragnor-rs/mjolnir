# Finish: the published ref under `delete_branch: host` or `never`, step 10

Under `host` the ref is already gone by the time the release runs, and its half reports what was
gone rather than failing on it. A ref still standing when step 10 begins is therefore the
configuration working, not a deletion that failed.

Under `never` the ref is kept deliberately, and step 10 does not reverse that — `--keep-ref` gives
up the tree and the local branch and leaves the ref standing. A landed claim claims no work item, so
the item is takeable again with the ref still standing; the branch *name* goes on answering
*taken*, which is the true answer about a ref that exists.
