## What no source answers for a model writer

**The design benefit is unmeasured.** No located study isolates test-first ordering as the
independent variable and measures a design outcome — interface shape, coupling, modularity,
revision churn on the interface — for a model writer. Work that moves design metrics manipulates
design artifacts instead: contracts, architecture documents, explicit plans. So the causal chain
the rule would be adopted for is untested at both links for this writer.

**The ordering has not been tested on work like this repository's.** Every
[model-writer measurement](04-what-the-model-writer-evidence-says.md#what-the-model-writer-evidence-says)
is on function-level benchmark tasks, or on repository-scale issue resolution in general-purpose
code. None is on procedure, schema or checker work, where a decision is a parse, an ordering or a
refusal, and where the production artifact is frequently prose that a checker reads.

**Nobody has measured the ordering against a reviewing leg.** The studies compare orderings under
automated scoring, or an oracle supplied against an oracle self-authored. The condition this
toolkit's route would actually create — a model writing the test first, then the same model
reviewing the diff that contains it — appears in no measurement located here.
