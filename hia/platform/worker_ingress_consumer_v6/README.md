# Complete private, ingress, replacement, flush, task-lock, Ack and Log composition

This qualifier constructs a distinct ordinary Worker candidate from the current
real source commit. It selects all seven complete native owners and preserves
the original Worker, retained tests, Cargo graph and lockfile as the reference.
The complete qualification must run before any Worker acceptance is claimed.

## Selection and source ownership

The explicit feature is `worker-composed-native-v6-candidate`. The sole composed
profile is `private-v6-ingress-v3-replace-v2-flush-v1-lock-v1-ack-v2-log-v2`.
The transform produces 19 source files and 16 separate package artifacts. Its
inverse recovers all seven original modified files exactly. A real candidate
commit therefore has 35 changed paths: seven modifications and 28 additions.

The seven component archives contain 40 complete objects and 95 disjoint strong
global definitions. The thin two-object Log archive supplies only its borrowed
Event/Progress adapter and serializer. Its one native dependency,
`trnm_worker_journal_append_v2`, resolves to the six-object Ack archive; it does
not supply another append image or mutable File cache. The retained old Ack
archive has a separate namespace and is checked in an additional partial link.

The generated Ack Rust module retains the frozen Ack-v2 boundary byte for byte,
then adds the Log child module. Ack, Event and Progress safe calls all acquire
the same exported `trnm_worker_journal_append_rust_gate_v2`. The original Ack
source and the original Log Rust oracle are not edited. The candidate's flush
consumer changes only the two reviewed Ack/Log module paths.

## Failure ownership and unchanged behavior

Log takes timestamps directly from the original Event or Progress record and
does not read the clock. Its complete native append transfers the same-read
diagnostic owner on UTF-8 or history-JSON failure. The sealed Rust loan permits
the existing concrete Rust error to be reconstructed from the actual rejected
bytes even after the input path is unlinked or replaced. No path reread, retry,
synthetic JSON witness or synthetic UTF-8 witness is used for that conversion.

The native diagnostic owner is adopted before result decoding. Its context is
checked against the native status and append words. Loans cannot outlive the
unique owner, and explicit successful release invalidates future loans. An OS
release refusal remains a failure; this does not claim equivalence for all
allocation, panic, poisoning, unwind or cleanup outcomes.

## Required actual qualification

The reference must execute all 390 original Worker unit tests and both original
five-test integration suites. The candidate must execute all 435 Worker unit
tests and the same two integration suites. All original test names remain
present. The seven existing Log consumer tests already belong to the 390-test
baseline; they are not counted as new tests. Four additional Log tests cover
same-read Event JSON errors, same-read Progress UTF-8 errors, mixed live failure
owners and concurrent Ack/Event/Progress writes through the shared gate.

Both actual checkouts must pass formatting and strict Clippy under the pinned
Rust toolchain. The package binds every reference input, every transformed
source, all native members, artifacts and the retained Cargo lock. The final
Worker ELF is inspected by every owner against the same unchanged bytes,
including the direct Log-to-Ack reference and the single strong Rust gate.
All source and registry intervals must remain unchanged throughout execution.

The seven-owner cold package construction has a separate bounded 900-second
build deadline. The earlier 300-second construction timeout is retained as a
failed observation. Worker execution deadlines and production service budgets
are independent and retain their original acceptance conditions.

```sh
python3 -B -m unittest -v hia.tests.test_worker_ingress_consumer_v6
python3 -B -m hia.platform.worker_ingress_consumer_v6.qualify \
  --output /tmp/trnm-seven-owner-qualification \
  --target-dir /tmp/trnm-seven-owner-target
```

The output directories must be new and outside the source checkout. Native
construction, transport and source controls do not establish Worker runtime
acceptance. A previous source pair's runtime is never attributed to a new pair.
This composition does not retire the Rust Worker package, establish whole-chain
HIA completeness, satisfy production service budgets, or activate production.
