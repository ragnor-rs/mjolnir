# Day report: a chat stream, step 2

## 2. Sanity-check the total

- **A mixed chat is never counted unread.** A chat carrying both project talk and personal or
  family conversation inflates the total two ways: a run of small talk becomes a block of its own,
  and a single personal message on the edge of a real block stretches that block's clock. The
  script flags the second — `⚠ head/tail set by a message alone` — and a 0m block is always the
  first. **Read the printed messages before letting the block stand.** If it is personal,
  re-measure without it: drop the block, or move the edge to the nearest session or commit event
  and subtract the difference by hand.
  - An overlap excuses the minutes the other stream covers, and no more. Chatter starting within
    the idle cutoff of the last commit or prompt merges into that block silently and *extends*
    it. Compare each block's edges against the session, commit and host timestamps printed below
    it.
  - `--skip-chat` is day-wide. It only shortens what the chat alone was holding, so it never
    deletes work that was really happening — but it cannot drop an evening's chatter while
    keeping an earlier standalone project exchange. When a day holds both, decide which way is
    wrong by less and name the choice in the reply.
  - **Do not drop a mixed chat by default.** It genuinely carries the project, sometimes carrying
    the only trace of a decision that appears nowhere else in the evidence.
- **Watch the archive horizon** the script prints. The archive is the one `evidence.chat.path`
  addresses, and if it ends before the day does, its later messages are missing and the total is
  low — say so rather than silently under-reporting. The horizon is the newest message actually
  stored, not the file's mtime, which can lag its own contents by hours.
- **A new chat needs adding** to `evidence.chat.patterns`, or its messages go uncounted. Add exact
  names, not prefixes — a bare surname pattern pulls in every personal chat that shares it.
- **Driving the product by hand is work**, not usage. A smoke run through a dev or staging bot is
  a gate being executed, and git never sees it. A run through the *production* one is being a
  user — configure that chat into `evidence.chat.exclude`.
