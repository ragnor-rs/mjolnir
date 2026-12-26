## The spend half, and the key that is not sugar

A command can cost money when it runs, in more than one way: a test tier that spends a finite
budget, which is the tier
[`build-surface.md`](../build-surface/05-the-tiers-what-each-needs-and-which-are.md#the-tiers-what-each-needs-and-which-are-asked-for) records; an
end-to-end suite that draws on a paid quota the product itself needs, so an unsupervised run does
not merely cost money, it slows the product down for as long as it runs; or a harness that calls a
paid provider live on purpose, whose cost scales with a run count.

Such a command often has no name of its own a guard could recognise. It can be an ordinary
invocation of the runner that also runs the cheap suites, with the same command prefix and an
adjacent script name. So the decision rests on the arguments, and `args_match` is not sugar on a
command name:
[`schema § 19`](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without)
declares it beside `command` for that reason, and a facet with `command` alone would describe only
the simplest case.

| the part | does a role or a guard read it to decide what to do next | where it lands |
|---|---|---|
| which commands spend | yes | `deny`, a key. Two projects' paid commands have nothing in common but being commands |
| what separates a paid invocation from a free one by the same binary | yes: it is the whole decision where one runner serves both | `args_match`, a key |
| what the call costs | yes: a refusal names it | `reason`, a key. **The figure itself never leaves the project** |
| whether a go covers one call or more | yes | `approval`, a key with two values: the legitimate use can be frequent, or a metered release |
| how much of a budget is left | no: there is no figure the procedure can read | nowhere, by the threshold argument [below](18-the-window-is-a-resource-the-loop-spends.md#the-threshold-the-window-is-read-against) |
| where the command is in a call | no: it is the same parse everywhere | procedure, and the one of these that was paid for |
| which wrappers stand between a call and its command | no | procedure |
| what an unanswered ask becomes | no | the harness's, which is why the facet states no timeout |

**Why the approval is a key and the positional rule is not.** The two look alike — both are *how
strictly this is held* — and only one of them varies: where the legitimate use is the same command
differently scoped and run often, an approval re-asked per session would be an approval nobody would
keep; where the spend is a release to a metered environment, an answer given inside a session is a
go for an act that reaches a live system. The parse varies in no project at all, which is why
[`schema § 19 → The command position`](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#the-command-position-and-why-the-whole-call-is-not-one)
states it as procedure — and a guard that greps the raw command refuses a text edit whose prose
contains a script path.
