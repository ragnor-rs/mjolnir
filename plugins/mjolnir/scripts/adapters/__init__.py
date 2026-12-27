"""The installed implementations of the tracker port, one module per `tracker.kind`.

A module here states a `KIND` and an `ADAPTER` and **is** an install; the rule
and its reasoning are
[`schema.md § 3`](../../config/schema/06-s3-tracker-port.md#3-tracker-port), which this package
points at rather than restating. ⚠️ **Which port a module answers for is which
directory it sits in** — § 26 makes the directory one of the three facts a port's
own marker carries, so a module here answers for § 3's port and a module in the
sibling package answers for § 26's.

What is true of this directory and stated nowhere else:

  * ⛔ **A tracker's name belongs here and nowhere else in the toolkit.** The
    contract holds itself to naming none, in either spelling, and its self-test
    fails on a branch that does. This package is the exemption that makes the
    rule keepable.
  * **A module here imports the contract, and never the library that loads it.**
    `_port_contract.py` states what an implementation is built from, and
    `_ports.py` imports this package at the first capability query, so the import
    runs one way.
"""
