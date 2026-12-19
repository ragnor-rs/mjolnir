# Load: what a file that is gone can be replayed from, step 6

A working file a pass referred to may simply not be there —
[`§ 24 → What a load may not assume survived`](../../../config/schema/27-s24-session-restore--the-readings-a-pass-is.md#what-a-load-may-not-assume-survived)
is the list of what a gap takes — and whether it is recoverable is answered, not guessed:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/load.py" replay --missing <path> --transcript <transcript>
```

- **Replayable** ⇒ the calls it names, in order, reproduce the file byte for byte. Reported and not
  performed: replaying it is a write, so it is the next role's act or a person's answer.
- **Not replayable** ⇒ say which reason it is, as the command states it, and name the other place
  the harness keeps a copy. Never *the file is lost* where a store nobody looked in may hold it.
- **Neither** ⇒ the command answers `null` for the two cases that are not a verdict about the file:
  a transcript that is not there, and a path that does not resolve because the checkout moved.
  Reported as unanswered, never as a file that cannot be replayed.
- Say whether the replay survives a compaction, which the answer carries per call: *out of the
  window* and *lost* are different answers, and this pass's record gives the one the transcript
  supports.
