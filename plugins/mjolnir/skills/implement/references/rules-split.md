# Implement: a rules file split into files read on demand, step 6

The outcome is
[`§ 38 → A rules file over its ceiling`](../../../config/schema/41-s38-the-documents-a-project-holds-to-a.md#a-rules-file-over-its-ceiling-and-the-split-that-brings-it-back)'s:
no rules file over its ceiling, and every unit of its text standing where a session is handed it or
told to read it. ⛔ **The text is moved, never rewritten, shortened or merged with another rule.**

1. **Read what depends on the file before moving anything.** `size` names each rules file and its
   characters; the list of files naming a rules file comes from `check` once a section has moved,
   so before that search the tree for the file's name. A script or a workflow that parses a section
   out of it is moved with that section, on this change.

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/rules_files.py" size --root <work-root> \
     --skills-root <skills-root>
   ```

2. **Choose whole `##` or `###` sections**, those only some sessions need, and leave what every
   session needs. A table goes with its header, and a list with the sentence that introduces it.
3. **Prefer a plain document named by a line of the rules file.** The line says *when* to read it,
   as a condition the session can see it has met: "Before editing a migration, read
   `docs/migrations.md`", never "more on migrations in `docs/migrations.md`". A `.claude/rules/`
   file with `paths` or a `CLAUDE.md` in a subdirectory is taken where the rule is about those files
   alone; the harness cuts one over `on_demand`. ⛔ An `@` import moves nothing out of the session.
4. **Repoint each relative link** in the moved text for its new directory, and each link elsewhere
   into a heading that moved. Change no other character of it.
5. **Run the check, and again after the base is merged in**, since the base may have added text to
   the file while it was split:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/rules_files.py" check --root <work-root> \
     --base <the branch the claim was cut from> --skills-root <skills-root> --uncommitted
   ```

   - **Exit 0** ⇒ nothing is missing. Read the three lists it prints: whether each naming line says
     when, each link to repoint, and each file that may parse a moved section.
   - **Exit 1** ⇒ each `held:` line is a unit missing, or standing where nothing reaches it. Move
     it back word for word, or name the file it is in.
   - **Exit 2** ⇒ unread, with what could not be read. Nothing is established.

The reply names each file the text moved to and the line that names it, with the size of each rules
file before and after.
