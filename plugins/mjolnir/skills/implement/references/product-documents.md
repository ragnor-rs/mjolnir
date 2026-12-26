# Implement: the documents that describe what the project does, step 7

The step, each answer it can give and what a missing one refuses are
[`§ 62`](../../../config/schema/69-s62-the-documents-that-describe-what-a-project-does.md#62-the-documents-that-describe-what-a-project-does-kept-true-by-the-change-that-alters-them)'s.
It runs over the finished work, committed or not, and again on a return that changed any of it.

1. Ask which documents to read:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/product_documents.py" --skills-root <skills-root> decide --root <work-root>
   ```

   - **Exit 0 with a list** ⇒ those files are the ones to read.
   - **A document under `indexes`** ⇒ it is split into parts
     ([`§ 62`](../../../config/schema/69-s62-the-documents-that-describe-what-a-project-does.md#a-document-split-into-parts)).
     Read it whole, choose from its list each part the change concerns, and read those whole. Search
     the parts for each name the change altered before leaving one out.
   - **Exit 0 with no list stated** ⇒ look for them. Start from the README files and documentation
     folders it prints, then search the project for each name the change altered: a command, a
     setting, a screen, a message.
   - **Exit 1** ⇒ a listed pattern matches no file. ⛔ Nothing is handed over: correct the pattern
     where the change moved or removed the file, and otherwise ask the person what it should be.
   - **Exit 2** ⇒ a stop naming what could not be read.
2. Read each document, and each part chosen, whole against the change's diff. Correct on this branch
   every sentence the change made wrong, and write what is missing where a reader of that document
   needs the new behaviour. A document that cannot be read is named with the reason, and the step
   goes on.
3. Write the result to a file outside the tree, in the fields `product_documents.py form` prints,
   and keep it:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/product_documents.py" --skills-root <skills-root> keep --item <the item> --file <the result> --root <work-root>
   ```

   A change that carries several items keeps the result once for each, with that item in the file
   and in `--item`. Exit 1 names what the result leaves out or states wrongly: read or correct
   what it names, then keep it again. ⛔ The answer is never changed to fit the refusal without the
   reading behind it.

⛔ In an attempt's tree the documents are read and corrected and no result is kept. The attempt
returns what it would have kept, and the result is kept once the chosen attempt is in the claim's
tree.

⛔ An edit made after the result was kept puts it out of date. This step is therefore the last one
that changes a file, and it runs again where a later one does.

⛔ Where the person says to leave a file out of the commit, that file would put the result out of
date at the pushed commit. Keep the result once the commit is made, with `--commit <the commit>`
added.

The reply names each document corrected with what was wrong in it, each new behaviour with the
document that describes it or why none needs to, each document that could not be read, or that none
is affected with the documents read. With no list it says that none is stated, where the search
looked and for what, and that it found nothing where it did.
