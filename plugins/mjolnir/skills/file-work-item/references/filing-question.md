# File: the port asks the person first, section 5

The create exited 5 and filed nothing: the message passed as `--asked` is the person's, and it does
not plainly ask for a filing
([`§ Nothing is deferred`](../../../config/schema/03-the-loop.md#what-holds-found-work-to-its-item)
states the rule). The answer is theirs to give and the port's to read, so this role neither rewords
the question nor decides it.

⛔ Where the port's `why` says that another message asks for a filing, and that message asks for this
work, run the create again with that message's words and put no question.

1. Check that the question lists every title of the request. Where one is missing, run the create
   again with `--also-title` for it: the question is put once, for all of them.
2. Put the printed `question` through the harness's question tool **exactly as printed, alone in its
   call**. The question hook refuses it changed in any part, and the port does not read an answer to
   a changed one.
3. Run the duplicate search again where time passed over the answer, then **every create of the
   request**, its title unchanged and with the same words. What the port answers is what the answer
   meant:

| The command | What it means | What this role does |
|---|---|---|
| goes on to the tracker | they picked the option that files, or typed that it is to be filed | reports each item with `asked` and `asked_answer` |
| is refused, exit 2 | they said no or dismissed it, or the harness's record does not show that a person answered | files nothing and says so. ⛔ A no is final for that work: never the same work under another title |
| exits 5 again | they wrote words of their own that neither file nor refuse, or nobody answered | acts on their words first, passes them as `--asked` for the titles they ask for, and puts the question again only where they still want the rest |

**Words in the answer that ask for one more thing are a request for it**: they go as `--asked` on
its create.

⛔ **One yes is the titles listed, on one tracker, until the person calls the filing off.** A title
corrected after the yes, an item added to the request and the same item on another tracker are each
a question of their own, so whatever could change a title, a split or a duplicate, is settled
first.

**Where the harness offers no question tool**, nothing is filed. The reply names each item that was
not filed, and says that a request typed as a prompt, `file it`, files it.
