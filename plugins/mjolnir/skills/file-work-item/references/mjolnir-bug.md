# File a work item: a bug of Mjolnir's, asked for from another project

Contents: the draft, the duplicate search, the question, what each answer does, and a lead's id on
the invocation. The rule is
[`§ 14`](../../../config/schema/17-s14-what-a-role-holds-and-what-may-cross-the.md#no-figure-and-no-description-of-another-project-leaves-its-machine)'s.

## In a session opened on another project

⛔ **Nothing is sent until the person has read the whole text and said yes to it.** The first
question put to them says so.

1. **Write the issue about Mjolnir alone**: a title on one line, and a body with a heading each for
   the cause, the steps to reproduce and the acceptance check. The steps use invented values. ⛔ No
   name, path, key, figure or quoted output of this project, and no statement that a project met
   the fault. A part the person's words do not support is asked for, never invented.

2. **Keep it.** `--text` is a passage of theirs exactly as typed, in the chat or as their own answer
   in the question tool. `--name` is the shipped script, where they named one. `--root` names a
   checkout of Mjolnir's repository, where the plugin was not loaded from one:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/leads.py" draft --text '<their words>' \
     --title '<the title>' --file <the body> [--name <script>] [--root <Mjolnir's checkout>]
   ```

   - **Exit 0 with a `question`** ⇒ step 3.
   - **Exit 0 with none** ⇒ no checkout of Mjolnir's is known: step 5.
   - **Exit 1 with `why`** ⇒ the text is kept and holds something that may not leave. Write it
     again in general terms and run the command again. Where that cannot be done, step 5.
   - **Exit 1 whose `why` says that no wording changes it** ⇒ a project this session worked in could
     not be read for its names. Do not write the text again: step 5.
   - **Exit 4 with `unread`** ⇒ the private place on this machine could not be read or written. The
     reply says at once that the issue is not filed, that the text may not be kept, and the printed
     cause, and carries the title and the text whole. Once the person has cleared the cause, run the
     command again.
   - **A refusal with no `why`** ⇒ nothing was kept. It says which part is missing, or that the
     words were not typed by the person: `leads.py note --text '<their words>'` keeps words alone.

   A changed text is kept in the place of the earlier one, by the same command.

3. **Search Mjolnir's tracker for a duplicate**, by section 2 of the role's file, with words of the
   kept text alone and `port.py --skills-root <Mjolnir's checkout>`. One that is the same fault ⇒
   nothing is filed, and the reply names it. ⛔ Nothing is written on it from here. Then read what
   the create needs before the question is put: the milestone by that checkout's configuration, and
   section 4b over the body. ⛔ No label and no type: the person said yes to a title and a text, and
   the port refuses the create with either. A session on Mjolnir's repository sets them.

4. **Put the question.** Where `before` was printed, write it out whole in a message first. Then put
   `question` exactly as printed, alone in its call. On `File it`, and before the person types
   again, create that title and that body, unchanged:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --skills-root <Mjolnir's checkout> \
     --invoke create_item --argument '<the title>' --argument '<the body>' \
     [--grouping-value "<the milestone>"] [--covers <the reading>]
   ```

   ⛔ One changed character is another text: step 2 again, and a new question. A yes never overrides
   the check, which is run once more at the create. The create is the one thing this session writes
   there: a comment, an edit and a relation are refused, and the reply names a relation it owes.
   ⛔ A create that failed is not run again. It may have reached GitHub, so look for the title on the
   tracker first. Where it is not there, step 2 again. Where it is, the reply names the issue.

5. **Every other end is said at once**, in the reply of the same turn: that the issue is **not
   filed**, why, in the printed `why` or the answer given, that the text is kept privately on this
   machine for six months, and the printed `command` with where to type it. ⛔ Never that it will be
   filed later.

## With a lead's id, in a session opened on Mjolnir's repository

Run step 7 of [the start role's review](../../start/references/review-due.md) for that lead alone: the
draft read, the fault reproduced here, the question, and this role's create with the agreed text
unchanged. In a session opened anywhere else the id files nothing: the reply says to type the
command in a session opened on Mjolnir's repository.
