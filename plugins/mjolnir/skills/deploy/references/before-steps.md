# Deploy: the `before` steps step 4b collected, step 4b

- **The ask here is not step 5's go and is put before it**, by § 33's rule: a go authorizes an
  act and this answer attests work that either happened or did not, and a target stating
  `not_live: true` is asked for no go at all while its changes may still owe a `human` step.
- ⛔ **A step left unanswered stops the deploy with the step and its change named**, and the reply
  reports it as unperformed, not as a deploy that failed. Nothing is retried and nothing is
  assumed: a step this role could not get an answer about is never read as a step nobody needed.
- **A `procedure` step that failed stops the deploy too**, and for the same reason: what it was
  going to prepare is not there.
- **The reply says what a `before` step stopped, where one did** — the step, the change, and that
  nothing was invoked, which is not a deploy that failed.
