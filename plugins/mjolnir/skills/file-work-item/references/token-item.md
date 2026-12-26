# File a work item: a token item's figure, section 4

Contents: which item this is, the before reading, the criterion, and what is not written into it.

**A token item is one whose outcome is that sessions spend fewer tokens or write less**: a smaller
start, fewer requests, shorter tool results, less text between tool calls. What its condition has to
carry, and why, is
[`§ 11`](../../../config/schema/14-s11-session-context.md#a-token-item-is-held-until-its-after-figure-is-read)'s.
An item that only adds a reading or a message is not one, unless its outcome is what sessions then
spend. Nor is one filed from a review of the records, which keeps its own before figure
([`§ 61`](../../../config/schema/68-s61-the-review-of-what-mjolnir-recorded.md#whether-a-fix-worked)).

**Take the before reading now**, once for each project the item is about, over a range that ends
now and is long enough to cover ordinary work:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/session_figures.py" read --root <the project's checkout> \
  --since <a time with its zone> --until <now>
```

- **Exit 0** ⇒ the figures cover every session of the range.
- **Exit 1** ⇒ there is no figure: no session began in the range, or none that did could be read,
  and then `unread` lists each. The criterion says no before figure exists, and which of the two.
- **Exit 2** ⇒ the call was refused, and the sentence it printed says for what.
- **Exit 4** ⇒ a transcript was not read. Its count goes beside the figure, never in it.
- **Exit 5** ⇒ the reading stopped on an error it names. ⛔ That is no reading, never an absence of
  sessions: the reply says so, and the criterion says the before figure was not read.

**Then write the criterion**, one bullet of the acceptance condition: the figure by the name the
command prints it under, pooled or per session; the way it has to move, and the amount where one is
asked; the before value with its range and its session and request counts; and the least number of
sessions the after reading needs, where it is other than the number the before reading covered.

⛔ The body carries numbers alone: no text, command or path out of a transcript, and an adopting
project's figure is given without naming the project.
