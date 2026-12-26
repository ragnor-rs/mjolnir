## The scripts import one another in one direction

`tools/check_imports.py --self-test` runs in the `Imports` workflow, with no credential. A self-test
is independent of a change to a script it does not import, and `tools/affected_tests.py` leaves it
out on that ground. In an import loop each file imports every other, itself or through a third, so
no self-test among them can be left out.

The check reads the imports of every script under `plugins/` and `tools/` with the reading
`tools/affected_tests.py` selects by: at the top of a file, inside a function, under
`TYPE_CHECKING`, in the `__main__` block, and a name written out in a call to `import_module`. It
holds:

- **no import loop** but among the files the check lists. A file that joins a loop reddens it with
  the lines that close the loop, and so does a listed file that has left;
- **no script importing a test file** but the ones the check lists. A test file is known by its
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
holds the planted configurations several self-tests start from, and no case.

Each rule has a planted violation, beside a green plant for a tree that imports in one direction and
one for each list admitting what it names. The tree is held after the plants answer.

### What this check deliberately does not hold

- **A new import between two files already listed as looping.** The loop it closes was there
  already.
- **A script loaded from a path**, a hook's command or a run of `python3` among them. It is another
  process and no import.
- **What a computed import reaches.** `port.py` loads each adapter by its file's name, and that edge
  is in no reading here.
- **Whether a self-test is independent in what it runs.** Two that write one directory, or that need
  an order, import nothing of each other.
