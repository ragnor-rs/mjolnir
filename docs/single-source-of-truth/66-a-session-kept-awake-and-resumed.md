## A session kept awake, and resumed after a lost connection

`plugins/mjolnir/scripts/_keep_running_suite.py --self-test` runs in the `Keep running` workflow,
with no credential and no network, over `awake.py`, `resume.py` and the state both keep in
`_session_work.py`. The rule is
[schema § 11](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-session-at-work-is-kept-awake-and-resumed-after-a-lost-connection).
It plants the tool that holds the computer awake, the battery, the clock, the API and the Claude
Code that `resume.py probe` starts.

What it holds:

- **The hold follows the claim**: it starts with one, and ends once the item landed, the claim was
  released or handed over, the session ended or Claude Code was killed. Two sessions hold two.
- **It is dropped** below the stated charge and while the person is waited for, and kept while a
  command or an agent runs in the background and where something could not be read.
- **Only a lost connection is waited for**, by the sentences described in
  [`docs/configuration-surface.md`](../configuration-surface/18-the-window-is-a-resource-the-loop-spends.md#a-computer-that-sleeps-and-a-connection-that-drops-each-end-a-turn).
  A typed message, a claim no longer held and an ended Claude Code each end the wait.
- **The attempts stop at the stated number, with the reason shown**, and start again after a turn
  that succeeds or a typed message.
- **The message that wakes the session approves nothing**: a question it interrupted is put again,
  and an approval is refused until the person answers that question or types a message.
- **The hook file registers both halves**, with a wait longer than its pauses and no record on every
  command. A running helper follows a changed charge. With both settings absent nothing is held,
  recorded or waited for.

### What this check deliberately does not hold

- **That the harness wakes a session after a failed turn.** The harness's documentation does not say
  so, and `resume.py probe` answers it for the installed version.
- **That the system stays awake.** The suite sees the tool started and stopped, not a computer that
  did not sleep. That the Linux half works on a Linux desktop is not established.
- **A sentence the harness words anew.** A lost connection it does not know is not waited for, and
  the session waits for a typed message, as with both settings absent.
- **A permission prompt.** Nothing tells the helper that one was answered, so it keeps the computer
  awake.
