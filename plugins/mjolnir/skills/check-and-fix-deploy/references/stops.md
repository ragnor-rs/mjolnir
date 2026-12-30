# Check and fix a deploy: where a run stops short

⛔ **A stop is said as one, and never as a run that found nothing.** A round that is `incomplete` or
`environment` is not counted, and the run stays open: a person who starts the skill again goes on
with it.

| what happened | what this role does |
|---|---|
| a round closed as `incomplete` | supplies what this session can and takes the round again from step 2. What only the person or the project can supply is named, with whose it is: a smoke test to state, a criterion nobody can answer, an item with no criteria |
| a round closed as `environment` | names what is missing, a variable by its name alone. Repairs nothing on the target by itself |
| `redeploy` exits 4 | the target takes only items in a status some are short of. Names each one with its status. ⛔ No status is written to get past it |
| the go is refused, or unanswered | the command below, its reason saying that the person refused, or did not answer. Nothing is deployed |
| *Stop here* at the limit | the command below, with their answer as its reason |
| the fix did not land | the role that stopped has said why. The run stays open: once the change lands, its commit is recorded as step 7 states |
| a count that could not be read | the start stops. ⛔ It is never read as none |

⛔ **A go is put as the deploying role puts it**, alone and with the header "Deploy: go?", by
[`§ The loop`](../../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest).
So are the carrier's own questions about the target and at the limit, in the words it prints.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_check.py" --root <skills-root> stopped --run <the run> \
  --why "<why it ends here>"
```

It exits 4, writes the end on the umbrella item, and prints what the reply carries beside step 9's
list: every defect left, and ⛔ **every fix that is merged and not on the target**, each with its
commit. One whose place could not be read is named as unknown.
