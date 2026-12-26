## What a pull request title opens with, derived once

`plugins/mjolnir/scripts/title_form.py --self-test` runs in the `Title form` workflow, with no
credential and no network. The rule is
[schema § 2 → What a pull request title opens with](../../plugins/mjolnir/config/schema/05-s2-code-host.md#what-a-pull-request-title-opens-with)
and the form has **two readers**: the finishing role **writes** a title and a generated host gate
**refuses** one; two statements of the form would be free to drift, and the direction nothing
reports is the gate passing what it should refuse. So the composition is performed once: the role
renders a title through this module and the install step writes the gate's expression from the same
call.

**Only the reference is configuration.** The arrangement — references in sequence with nothing
between them, then one space, then at least one further character — is procedure: a separator key
with nothing known to need it would be a facet invented. The
expression states repetition as a quantifier, which is correct only while the separator is empty,
and the suite asserts that it is.

What it holds: an expression anchored at both ends; the reference's own characters matched as
literals, in whichever dialect; the identifier matched as a run of digits and never as a wildcard;
repetition admitting two references where the project states it and refusing them where it does
not; a reference that is the identifier alone deriving a form too; a rendered title accepted by the
form it was rendered from; a render refused for no identifier, for a title that is references
alone, for an identifier that is not digits, and for two identifiers on a form admitting one; a
title no reference can match refused inside a deadline rather than hung over; and
the four exit statuses the command line answers with. The kinds this document draws are
**computed** throughout, with one **forbidding** arm — that the placeholder is read from the reader
and spelled in no literal of the module's own, asserted on the parse tree with the documentation
excluded, since an arm that writes down what it forbids finds its own prose.

**The expression is composed in a named dialect, because the two engines are not equally safe.**
`grep -E` decides the language without backtracking. This language's own engine does not, and a
reference ending in its own identifier makes the sequence ambiguous — `<number>` alone is the
shortest such form, and the suite states it as legitimate. Measured: 24 digits refused in 1.2
seconds, 28 in 19, and 40 in no time anybody waits, on
the one call a role makes to read back a title it has just written. So the gate carries the
expression and the role **walks** the sequence one reference at a time, which is linear.

An arm compares the walk to the gate over every form including the ambiguous one. `grep` on `PATH`
is this suite's one unchecked precondition, so the arm asserts that `grep` *answered* before it
compares anything; read as a skip, a missing `grep` turns the agreement green while holding nothing.
The arm against the exponential is bounded by killing the call, not by timing it: the call never
returns, so the pathological title goes through a subprocess with a deadline.

**The green side is a project that states no form**, the ordinary case: a title there opens with no
reference, so there is no rule to fail. That answer is neither verdict and the suite asserts both
halves of that — read as a pass, a title nobody checked reports green; read as a refusal, every
title such a project ever wrote is wrong. The command line carries a status of its own for it.

### What this check deliberately does not hold

- **Whether the form a project stated is the form it wanted.** This suite holds that whatever form
  is stated composes into an expression that enforces it. A project whose reference is wrong gets a
  gate that enforces the wrong thing correctly, and that is green here.
- **A tracker whose identifier varies in more than its digits.** The placeholder is a run of
  digits, and whatever else an identifier carries is constant for a project and written into the
  reference literally — which is what makes one template serve a bare number and a project-keyed
  one alike. An identifier that varies otherwise is reported rather than approximated: a form that
  nearly matches is a gate refusing titles that are correct.
- **A project needing another arrangement.** The separator and the single space are procedure, so a
  project whose titles put something between two references cannot state that, and nothing here
  reports it as a limit at install time. What it gets is a gate refusing its own titles, and the
  remedy is the facet growing a key.
- **Whether the host then runs the gate that was installed.** That is the facet against the host's
  own definitions, read by the drift gate one claim over, and only for a file already in the tree.
- **A title on a live pull request.** This suite reads planted configurations and this
  repository's own; what the host holds for a given change is read by the role that wrote it and by
  the gate, neither of which is this run.
- **Whatever is not committed**, and **issues and pull requests**.
