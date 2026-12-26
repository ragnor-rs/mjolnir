## What a session starts with, and the switch nothing takes unasked

`plugins/mjolnir/scripts/session_start.py --self-test` runs in the `Session start` workflow, with no
credential and no network. The rule is
[schema § What a session starts with](../../plugins/mjolnir/config/schema/63-what-a-project-is-asked-and-the-one-file.md#what-a-session-starts-with-shown-beside-the-configuration).
The setup and adoption suites run the same fixtures through their own reports.

What it holds, over projects, settings and transcripts it plants per run:

- **An uncalled server and plugin proposed and a called one of each not**, a call counting wherever
  it was made: in a subagent, in a workflow's agent, in a tree since removed, typed as a command, or
  by a resource read.
- **No proposal** from an unread store, a file that does not parse, a refused configuration, a
  plugin with a part no transcript attributes, or a server a configured calendar may need.
- **A planted marker in a call's arguments and result absent from the whole reading.**
- **Only the local settings file changed, and only by accepted ids**: one id not proposed writes
  nothing, every other key, entry and the file's mode is kept, and a second run leaves the same
  bytes. A tracked file and a symbolic link are refused.

**What is not held.** That the harness honours the settings, and that it still writes its
transcripts in the shape read here, are facts about a live session, measured in
[`docs/configuration-surface.md`](../configuration-surface/18-the-window-is-a-resource-the-loop-spends.md#what-a-session-starts-with-and-what-switches-it-off).
The harness may write the same file in the moment between the last comparison and the replace, and
nothing locks it.
