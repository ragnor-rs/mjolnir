## Preconditions a command does not check itself

Eight classes. The key already exists for one tier —
[`schema § 16`](../../plugins/mjolnir/config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)
declares `requires:` and states its form once — and
[`schema § 17`](../../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)
reads the same field for a local verdict, where a precondition is one a consumer evaluates. So what
each class **is** decides whether that description holds:

| what the command needs and does not check | example | can a consumer evaluate it |
|---|---|---|
| a container daemon | suites that stand their own store up — [the split the sibling document states](../configuration-surface/16-a-tier-that-executed-nothing-and-the-build.md#a-tier-that-executed-nothing-and-the-build-that-said-so) | yes; a comment in a host workflow states it to nobody who runs the command |
| a **running container**, not merely a daemon | lint targets and a local runner that exec into the app container | yes |
| a tool on PATH for an unrelated module | an aggregate test task that needs npm present even for a change that touches only the JVM side | yes |
| a generated source tree | a message catalogue compiled in the step before the type check | yes |
| an environment file | an image build step that copies the example into place first | yes |
| an environment variable read at collection | a gate on some suites, or a suite's own refusal to run anywhere but one target | yes |
| a credential | a user-account session, a model credential, a password for a staging site | only as presence, never as validity |
| a browser on the machine | an acceptance run that is deliberately not a container target | yes |

**A missing precondition is a third value.** A runner records a check whose tool is absent as a skip
with a status of its own — *a check could not be run, which is not a pass* — and a gate one of whose
assertions was skipped, because the tree it reads is not in the checkout, does not call the run a
clean pass. That is
[`schema § 11 → A report names what it could not establish`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish),
and it is the behaviour
[`schema § 17`](../../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)
asks of an unmet `requires:`.

**No precondition here is a version.** Every one of the eight classes is a
presence, a state or a credential. Where a version *is* a precondition nothing checks — an image
that fails to pin one tool against another's major version — it is a defect rather than a fact a
role reads: it is read by an image build, never by a role.
