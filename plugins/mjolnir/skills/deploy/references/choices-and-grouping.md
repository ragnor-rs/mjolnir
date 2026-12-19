# Deploy: the run's choices and the grouping value, step 2

**What this run chooses, where the entry declares `choices`**
([`§ 33`](../../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#a-choice-made-for-one-run-and-how-its-value-reaches-the-target)):
what the invocation names is handed to the reader in step 3 as it was named, and a choice it
does not name takes the declared default, never a value this role picked. No question of its own
is put for it: step 5's ask shows the values.

**The grouping value, where the entry names a grouping**
([`§ 33`](../../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#the-grouping-value-a-targets-commands-are-handed)):
the value the invocation carries — the one step 4a reads the publishing set by — is handed as
`--grouping-value` to every carrier below step 2, exactly as `--choose` is, so the version the go
names is the one the commands build, migrate and tag. It is omitted on a target naming no
grouping, which refuses one. A command placing `{deploy:grouping}` with no value handed is a
**stop before the go**, asking for the value — never one read off the branch.
