# Finish: a host that runs nothing, step 7

- **On a project whose host runs nothing, `gate_green` is answered from that same facet** and not
  from an empty check list
  ([`§ 13`](../../../config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)):
  `checks: []` means every verdict is local, so step 6 has no answer to read and the green this
  check asks about is the local verdicts. Where neither facet states a verdict the check is
  unanswered.
