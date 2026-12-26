## The artifacts, against the scripts that write them

[`docs/artifacts.md`](../artifacts.md) lists what the roles write, who reads each and when, by the rule
[schema § 11](../../plugins/mjolnir/config/schema/14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe)
states. `tools/check_artifacts.py` holds it, as the `Artifacts table` run:

- a script under the plugin that names a store's resolver, imports one under another name, calls
  another carrier's path for an item, spells a path into a store, or names the toolkit's folder and
  a store's folder apart, is named in one of the document's two tables;
- a directory such a script names in a `SUBDIR` or `KIND` constant stands in the `Where` column, so
  a second kind of file from a script already listed is seen too;
- a row states its writer, its place and its time, and a reader or a decision opening on `Dropped`,
  `Made smaller` or `Kept`;
- a script the tables name exists, and a document with no table to read is red.

Each has a planted violation beside a green plant, and the tree is held after the plants answer.

### What this check deliberately does not hold

- **A file written to a path the caller hands in.** The script reaches no store by name, so nothing
  in it says that the path is one.
- **A path another carrier hands out through a function the check does not list**, or one put
  together from parts no string spells. The functions it knows are the ones written in it.
- **A directory named in no such constant.** Its script is held to the table and its place is
  not.
- **A comment on the host or a section of a pull request.** Those rows are kept by hand.
- **Whether a reader the table names does read.** The row is a claim, checked when it is reviewed.
- **Which of a script's artifacts a row is about**, past its directory. A second file in a directory
  already placed passes.
