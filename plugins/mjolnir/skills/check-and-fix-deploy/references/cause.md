# Check and fix a deploy: why it failed, steps 2 and 3

A smoke test that failed and a target that does not come up look alike whether the deployed change
broke them or the environment did. ⛔ **Which one it is, is found out and never assumed**, since the
first is a defect and the second is none
([`§ 63`](../../../config/schema/70-s63-the-check-and-fix-of-a-deploy.md#what-is-a-defect-and-what-is-not)).

A test that came back `not run` with `broke_off` did not end as a run: it exited with an
error before it printed its count, or did not finish. With `owes_a_cause` the round does not close
without one. Without it, the command could not be started or printed `executed 0`: record its cause
where one is shown.

Read, without changing anything on the target: what the test printed, the log of the deploy, the
target's own log from its start on, and whether what the target depends on answers. Whether the
commit served before it worked under the same conditions tells the two apart most often.

| what shows it | the cause |
|---|---|
| the deployed code or its configuration fails: a crash on start, an error on a request, a page that is wrong | `deploy` |
| something outside what was deployed: a dependency, a network, a full disk, an expired certificate, a missing variable | `environment` |
| the test never reached the target: its own file is missing, or its command is wrong. Only for `broke_off` | `test` |
| none of them could be shown | `unknown` |

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_check.py" --root <skills-root> cause --run <the run> \
  --is deploy|environment|test|unknown --shown "<what shows it>"
```

- `deploy` records the defect, and the round goes on with the items. Where the target does not come
  up at all, nothing can be read on it, and the round is closed on that defect alone.
- `environment` records none, and the round is no round of defects, whatever else it reads. ⛔ The rest
  is still read where the target answers, and what fails then is named in the reply as unproven: the
  same failure can be behind it, so it is read again once the environment is repaired.
- `test` records none and the test stays not run, so the round is no clean one. The reply names what
  the project has to correct.
- `unknown` exits 3 with the question. The person's answer is handed back as a second `cause`, with
  their words as what shows it. ⛔ No answer is not one of the causes: the round does not close.

⛔ A credential never enters `--shown`, by
[`§ 14`](../../../config/schema/17-s14-what-a-role-holds-and-what-may-cross-the.md#14-what-a-role-holds-and-what-may-cross-the-boundary):
the variable is named, never its value.
