#!/usr/bin/env python3
"""Run every installed implementation's own suite, whatever is installed.

The port's contract has a suite of its own and the gate runs it; what it holds is
the **contract** -- the operation list, the absent case, the writer refusal. An
implementation's own decisions are not reachable from there: a cursor followed to
the end, an id resolved by name, a guard that refuses before it writes. Those live
in the implementation and are held by a suite beside them.

⛔ **This runner names no tracker.** A port's own package is the one place in the
toolkit the thing behind it may be named, and a gate entry per implementation
would spell one in the configuration and again in a workflow file. So the gate
runs *this*, which asks the surface which ports there are, asks each port what is
installed, and runs whatever suite each module exposes -- a new implementation,
and a new port, are covered the moment they land, with nothing to remember.

⚠️ **What a check holds is every kind whose spelling is a *slug*, and the kinds it
cannot hold are stated rather than left to be discovered.** The contract's own
sweep reddens on any `tracker.kind` the surface states, in either spelling, and
on any kind of any other port compounded out of two words -- a name being the one
spelling nobody writes in prose. ⛔ **A single-word kind of another port is held
by nothing**: `file` appears in `__file__`, in *a file name*, in half the prose
here, so what keeps that one store's vocabulary out of the shared procedure is
this sentence and the review that reads it. ⚠️ **Which is narrower than the limit
this paragraph used to state** -- it read as the whole destination port being
unsweepable, which stopped being true the first time that port stated a kind with
a hyphen in it.

⚠️ **An implementation with no suite is reported, not failed**, which is a
decision about what this runner is for rather than about any one implementation:
whether a module has a suite beside it is that module's item's to answer, and a
runner that reddened would be refusing somebody's decision. ⚠️ The run says which
implementations are in that state, so whether the branch below is reachable is
read off a run rather than claimed here. What *is* a
failure is finding no implementation at all: that is a runner holding nothing
while reporting green, which is the one shape every check here is written against.

⛔ **There is no `--self-test`, deliberately.** The sibling scripts carry one
because their job is something else and the suite is a mode; this script's job
*is* running suites. ⚠️ **And what holds this runner is the refusals in `main`
below** rather than the line it prints, which is a report and asserts nothing.

Usage:
    adapter_suites.py             run every installed implementation's suite
"""

from __future__ import annotations

import os
import sys
from typing import Protocol, runtime_checkable

_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import port  # noqa: E402
from config import ConfigError  # noqa: E402


@runtime_checkable
class _Suite(Protocol):
    """What a module's `self_test` is called as: no argument, an exit status back."""

    def __call__(self) -> int: ...


def installed_suites() -> dict[tuple[str, str], object]:
    """`(port name, kind) -> the suite that module exposes, or None`.

    Read from the modules discovery imported rather than from a list: the port
    already knows what is installed, and a second list here is the shape § 3
    forbids -- one allowed to disagree with what is actually built.

    ⛔ Keyed by the port as well as the kind. Two ports may state the same kind
    word -- nothing on the surface stops them -- and a dictionary keyed on the
    kind alone would run one of their suites and silently drop the other, while
    the count read one.
    """
    suites: dict[tuple[str, str], object] = {}
    for name, spec in sorted(port.surface_ports().items()):
        port.load_adapters(spec)
        for module_name, module in list(sys.modules.items()):
            if not module_name.startswith(f"{spec.package}."):
                continue
            # ⛔ The package's own rule, read here rather than restated: a module
            # whose name opens with `_` is not an implementation, which is why
            # discovery skips it. ⚠️ Without this a suite living in a module of
            # its own counts as a second implementation of its own kind -- it
            # imports the names it exercises, `KIND` among them -- and its suite
            # would be run twice while the count read one too many.
            if module_name.rpartition(".")[2].startswith("_"):
                continue
            kind: object = getattr(module, "KIND", None)
            if kind:
                self_test: object = getattr(module, "self_test", None)
                suites[(name, str(kind))] = self_test
    return suites


def main(argv: list[str]) -> int:
    if argv:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    try:
        suites = installed_suites()
    except ConfigError as error:
        # ⛔ A verdict rather than a traceback: a module that is present and
        # broken is this toolkit's own mistake, and the gate running this has to
        # report it as a red line.
        print(f"  FAIL  an implementation could not be installed: {error}")
        print("\n1 implementation did not load.")
        return 1

    if not suites:
        print("  FAIL  no implementation of any port is installed, so this run holds nothing")
        print("\n1 assertion did not hold.")
        return 1

    # ⛔ Every port is represented, asserted rather than assumed. A port whose
    # package holds nothing leaves this runner covering the other one and
    # reporting green -- which is a whole port's implementations held by nothing
    # while the count below looks healthy.
    failed: list[str] = []
    without: list[str] = []
    missing: list[str] = []
    for name in sorted(port.surface_ports()):
        if not any(at == name for at, _kind in suites):
            missing.append(name)

    for at, kind in sorted(suites):
        suite = suites[(at, kind)]
        if suite is None:
            without.append(f"{at} / {kind}")
            continue
        label = f"{at} / {kind}"
        print(f"\n--- the `{label}` implementation " + "-" * max(0, 40 - len(label)))
        if not isinstance(suite, _Suite):
            raise TypeError(f"'{type(suite).__name__}' object is not callable")
        if suite() != 0:
            failed.append(label)

    print()
    print(f"{len(suites)} implementation(s) installed, {len(suites) - len(without)} with a suite.")
    for label in without:
        print(
            f"  no suite: `{label}` -- reported rather than failed, which is a "
            "decision somebody made and not an absence this runner can judge."
        )
    for name in missing:
        print(f"  FAIL  no implementation is installed for the `{name}` port")
    if failed or missing:
        shortfall = failed + [f"nothing installed for {name}" for name in missing]
        print(f"\n{len(shortfall)} implementation(s) did not hold: {', '.join(shortfall)}.")
        return 1
    print(f"executed {len(suites) - len(without)}")
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
