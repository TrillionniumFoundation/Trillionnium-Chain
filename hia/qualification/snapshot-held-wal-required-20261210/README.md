# Mandatory held-WAL Snapshot qualification

The canonical Snapshot qualifier now executes the existing actual held-WAL
qualification after fresh original-Rust/provider/native construction and the
complete public-custody corpus. Both controls must pass before the finite
SCOPED_CONTROLS_PASS result is available. Every other strict obligation remains
explicitly unqualified.

## Final execution on the integrated source

The exact execution step from the new required Snapshot CI group ran all six
selected tests without failures, errors or skips in 106.508858499 seconds
including the local producer preflight. The base commit is
cf35341120a150553eb33107bee5aa6028a4eb7e. All 4455 global inputs and all four
changed owner files were identical before and after. The sole-plan entry and
its single required PQ plan pin were fixed before execution; that full source
map is still exact at sealing.

The actual public-custody corpus retains 12 controls, 132 native public calls
and 21 calls to the freshly built original implementation. The WAL control
then uses the same production shared library and the exact same
snapshot-driver-public.o, coordinator-named.o and rows-named.o objects.
A real original writer commits after this reader has pinned metadata and
reached its real pause. The held reader returns all six predecessor rows and
a new reader returns all five successor rows. The 15 native calls and five
original calls, pause/write/release/resume order, source fence, zero stderr,
zero exit code, absence of a remaining process group and no timeout were
checked. The actual WAL result is HELD_WAL_PASS.

The normal qualifier took 34.950770094 seconds inside the complete six-test
command. See [the complete control receipt](actual-controls.json).
The actual shared component report records six native builds (two direct,
four selfhost), eight returned shared-runner calls and all five original
Rust oracle executable fences. Production build-provenance and raw-log
validation passed; [the build receipt](actual-build-validation.json) keeps
these distinct from full hosted-lineage qualification.

## Actual failure propagation

The new negative test actually builds the original reference, production
provider and native owner and executes the full public corpus. It then
explicitly denies the held-WAL qualifier entry. That test's expected outcome
is overall FAIL with public-custody PASS and held-WAL FAIL, retaining the real
prior public observations. No WAL worker runs in that denial case and no
mocked value is accepted as a successful WAL result. Its raw exception and
25.130237089-second execution are retained.

Final source-fence errors also downgrade already passing controls and force
the top-level result to fail. The held-WAL receipt explicitly requires no
failure and no timed-out process. All negative output now resides under the
configured Snapshot artifact root, so the mandatory always-retain step covers
both the successful and rejected runs. The unchanged 20 minute workflow
limit and complete 37-group collection remain mandatory.

## Earlier observations and provenance

The [initial six-test summary](initial-execution-summary.json) records the
actual 110.010450061-second run on the earlier 68584154 base. Its exact earlier
qualifier and test bytes remain in the raw archive. The final candidate adds
explicit receipt consistency predicates and nests the negative artifact under
the retained root. Earlier evidence is not relabeled as execution of those
later bytes; the final six-test command above validates them on cf353411.

[The independent read-only review](independent-review.json) found no admission
hole in source-fence failure handling, held-WAL failure propagation or the
scope flags. Its suggested receipt consistency predicates are now present
and covered by the actual final execution. The original exploratory held-WAL
probe is retained as a probe using the preceding production objects; it is
not described as the fresh final build.

The [raw evidence archive](raw-evidence.tar.xz) contains the initial and final complete executions,
original compile streams, native and original Snapshot artifacts, provider
source snapshots, actual successful/denied traces, source versions and producer
commands. Cargo/Python intermediates are excluded explicitly; the final
command reuses the immutable shared policy preparation previously retained
by the parent Snapshot shard evidence and records its executable identities.
Each logical member is checked against its independent original byte count
and SHA-256. Every distinct stored payload is decoded once; every internal
hardlink is checked against an earlier verified payload and its own expected
original-file identity. The complete xz integrity check also passes. The first
random-access packaging reader was stopped after compression because repeatedly
seeking through xz was inefficient; its cancellation and the unchanged-archive
forward-only readback are retained separately. No qualification was cancelled.

## Remaining strict work

Exactly public-custody and held-wal-interleave are PASS in the positive run.
Strict Snapshot qualification remains FAIL for these six controls:

- native-arena-relocation
- native-allocation-failure
- late-sqlite-failure
- guarded-carrier-lifetimes
- negative-source-integrity
- existing-stream-full-gate

The existing complete stream gate is not replaced or borrowed. Full physical
Snapshot, persistent Node integration, activation and Rust retirement remain
false. Hosted all-37-group execution remains NOT_EXECUTED for this increment.
The original Rust tree and Cargo.lock are unchanged, all 26 original packages
remain, none is retired, inventory stays 537 kernels / 170 foundations / 946
HIA files, and all nine whole-project gates remain OPEN.
