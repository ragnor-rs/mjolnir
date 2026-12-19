# Gate a work item: an item carrying an earlier run's mark, step 6

Where the item carries the mark from an earlier run, 6c clears it and removes that run's verdict
from the body. An item that passed must not still read as sent back.

⛔ **Except where the mark holds questions the filing role filed open.** Where
`config.py --open-questions` answers `file_marked` and the item still carries an unanswered
question where that answer's `written_on` puts them, the mark stays, nothing in 6a to 6d is
written, and the reply says the item is waiting on those answers.
[`§ 5 → An item filed with its questions open`](../../../config/schema/08-s5-readiness-gate--an-ordered-predicate.md#an-item-filed-with-its-questions-open)
states why: the filing role takes the mark off once they are answered, and nothing else does.
