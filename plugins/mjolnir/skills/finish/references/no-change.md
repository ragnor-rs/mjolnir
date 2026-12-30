# Finish: an item answered with no change

Read when the branch carries no change against its base: the item was answered by a reading, a
confirmed no-fix or an investigation, so no change exists to open, review or merge. Steps 3 to 9 do
not run. This route records the answer, has it read, moves the item, and then runs step 10.
[§ 4 → An item answered with no change](../../../config/schema/07-s4-work-item-facets.md#an-item-answered-with-no-change)
states the ask this route makes, and an item whose branch carries a change never takes it.

## 1. The branch carries no change

```bash
git -C <work-root> diff --quiet <base>...HEAD
```

`<base>` is the branch the claim was cut from, as the claim reported it, and the tree is clean:
`git -C <work-root> status --porcelain` prints nothing. Exit 0 with a clean tree is the route.
Exit 1, or anything uncommitted, means the branch has a change, which steps 3 to 10 finish as they
finish any change. ⛔ Any other exit is a diff that could not be read, and an unread diff is not
an empty one: the pass stops and says so.

## 2. The answer, recorded on the item

The answer goes on the item, where its readers find it. It is one comment, written through the
port, that takes each bullet of the item's acceptance condition in turn and gives the reading that
answers it: what was run or read, where, and what came back.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --invoke comment --argument <item> --argument "<the answer>"
```

The answer passes the outward check first, as every text this procedure writes outside itself
does:
`boundary.py write --file <the answer> --surface "a comment on the item" --target-root <skills-root>
--source-root <the session's opening directory>`. Where `comment` falls
back to the description, the answer goes there and the reply says so.

The comment's own address is read back, since `comment` answers with the item's:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --invoke read_comments --argument <item>
```

The address is the newest comment's whose body is the answer. Where `read_comments` is unavailable
or does not find it, the reply names the item's address and says the comment's went unread.

## 3. A reader that did not write it

The session's own reading licenses nothing beyond opening a change
([§ The loop](../../../config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)), and there is
no change here. So the answer is read by one of these two before the item moves:

| reader | how it is asked | what passes |
|---|---|---|
| a critic in its `qa` use ([§ 45](../../../config/schema/48-s45-the-critic-and-the-reader-that-judges.md#the-four-uses)) | `mjolnir:critic`, dispatched in the background with the arguments `levels.py dispatch --agent critic` prints and handed the item's condition and the answer recorded in step 2, in the form `critic.py form` prints | the findings saved outside the tree, their probes listed with `critic.py probes --file <its findings>` and read through the ingestion step, run with `critic.py reproduce --file <its findings> --root <work-root>`, and then `critic.py tally` with the same arguments exits 0 |
| the person | the harness's question tool, quoting the condition and the comment's address | the person's answer that the condition is met |

The critic is the reader wherever the harness can dispatch one. The person reads it where no critic
could be dispatched, and the reply says what kept the critic away. ⛔ A finding that counts is a
stop: the item goes back to the implementing role with the finding, and nothing moves. ⛔ A tally
taken before `reproduce` ran counts nothing, so it is never read as a pass.

## 4. The move, and the close

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --invoke set_state --argument <item> \
  --advance-to terminal --empty-change
```

The port holds the ask to the writer of the `terminal` status's `empty` class. Where that move goes
through, the port also closes the item through `close_item`, and the answer's closed field says
whether it did. It is null where the tracker keeps no closed state apart from its status, the move
being the close there. A refusal is reported as it came back, with the writer it names. Where the
configuration names no writer for an empty change, the refusal names the status, and the project
states who moves such an item (§ 4 → An item answered with no change). ⛔ It is never retried with
`--path`, and never with paths from another change.

## 5. Then step 10

Step 10 releases the tree, the local branch and the published ref, as it does after a landing. A
release of unlanded work asks for a step back only over an item still in `in_flight`, so the item
step 4 moved to `terminal` stays there, and the `status:` line says no step back was asked.

## What the reply carries

- the item by identifier and title, and the address of the comment that holds the answer;
- which reader read it and what came back: the critic's tally, or the person's answer;
- the move's answer as it came back, with the writer it names and whether it closed the item;
- step 10's release lines, as they came back.
