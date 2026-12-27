## The scripts import one another in one direction

`tools/check_imports.py --self-test` runs in the `Imports` workflow, with no credential. A self-test
is independent of a change to a script it reaches by no import. In an import loop each file reaches
every other, itself or through a third, so no self-test among them can be shown to be independent of
a change to another. What `tools/affected_tests.py` leaves out inside a loop is a choice, and
[its own section](26-the-checks-a-push-starts-run-on-the.md#what-these-checks-deliberately-do-not-hold)
says what that misses.

The check reads the imports of every script under `plugins/` and `tools/` with the reading
`tools/affected_tests.py` selects by: at the top of a file, inside a function, under
`TYPE_CHECKING`, in the `__main__` block, and a name written out in a call to `import_module`
or `__import__`. A script that does not parse is reported as unread. It holds:

- **no import loop** but among the files the check lists. A file that joins a loop reddens it with
  the imports that lead from it back to it, and so does a listed file that has left;
- **no script importing a test file** but the pairs the check lists. A test file is known by its
  name, `_<name>_suite.py` or `_<name>_suite_<part>.py`, and another test file may import it. An
  edit to a test then selects that test, and not those of every script that imports the script it
  tests;
- **no import by a computed name** outside the files listed, since no reading of the text follows
  one;
- **no shipped script importing one from `tools/`**, which an installed plugin does not have,
  outside the two listed. Both look for the file before they import it.

Every list is exact: an entry with nothing left to admit reddens the run. The first two hold what
is still to be taken apart, and neither is added to.

What two scripts share stands in a file below both, whose name starts with `_`, and a function that
needs something from above has it passed in by its caller. `_planted_configs.py` is such a file: it
holds the planted configurations several self-tests start from, and no case. So are
`_test_fixtures.py`, for planted repositories, `_planted_ledgers.py`, for a repository beside a
project that keeps an item's records, and `_test_transcripts.py`, for a session's records.

The self-test also loads each shipped script from a copy that holds only what the plugin ships.

Each rule has a planted violation, beside a green plant for a tree that imports in one direction and
one for each list admitting what it names. The tree is held after the plants answer.

### What this check deliberately does not hold

- **A new import between two files already listed as looping.** The loop it closes was there
  already.
- **A script loaded from a path**, a hook's command or a run of `python3` among them. It is another
  process and no import.
- **`import_module` kept under another name by an assignment.** Another name given in the import
  statement is followed.
- **What a computed import reaches.** `_ports.py` loads each adapter by its file's name and
  `adapter_suites.py` each adapter's test file, and those edges are in no reading here.
- **Whether a self-test is independent in what it runs.** Two that write one directory, or that need
  an order, import nothing of each other.
