# File a work item: a backlog that moved, or a window not measured, section 2e

Where `file_window.py compare` exits anything but 0:

- **It exits 1** ⇒ the backlog moved. **Every item it names as appeared is read and put through
  2c, 2d and § 3 before anything is written**; the rest of the search is not run again. Then compare
  again, against the same first reading, and write once everything that last run named has already
  been judged.
- **It exits 3** ⇒ this tracker has no search, which the `search_items` fallback already governs.
  The window is unmeasured, and the reply says that rather than that it was met.
- **It exits 2** ⇒ a reading could not be taken. **Nothing is written on it**: a search that
  failed is not a tracker without one, and the stop names what the command reported.

The comparison cannot see an item reworded in place: the readings are of which items exist. It
narrows the race without closing it — an item created between the last comparison and the create
is seen by neither.
