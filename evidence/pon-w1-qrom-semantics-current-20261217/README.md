# W1 current source observation — 2026-12-17

[report.json](report.json) is the actual output of the unchanged
`scripts/w1_qrom_semantics_audit.py` reader against the selected source inputs
at `04d074b70d66b9aa1d350e584f8443c2a1480e97`. It is 76,729 bytes with SHA-256
`c545981749188901d0c6d2972e16d2252654b2d6d38158c7daafb044bece2b14`.
[source-review.json](source-review.json) records the exact input deltas,
generator identity, execution receipt, selected package identities and limits.

The failed current jobs in GitHub runs
[50036260342](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50036260342)
and [50036259930](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50036259930)
correctly refused stale source pins. The per-file read limits still equal the
reviewed byte lengths, and the 2 MiB reader cap remains unchanged. The Rust
implementation and dependency lockfiles themselves are unchanged by this repair.

## Exact correspondence and retained history

Relative to the [November 14 observation](../pon-w1-qrom-semantics-current-20261114/report.json),
only `/provenance/lock_checks/2/sha256` changes: the `w1_zkvm/Cargo.lock`
identity moves from `ed6ea70f20cbe45bf0bdef7f841adbdaa7c3b2a9838ffdfed64fa88f129b707a`
to `a28ee6d2cc13b66e381a9dab32e056e5650ccd93b05fcff1d1fbb56473ac0853`.
The [November 7 report](../pon-w1-qrom-semantics-20261107/report.json),
[November 9 report](../pon-w1-qrom-semantics-current-20261109/report.json) and
November 14 report retain their exact bytes. The current correspondence reader
continues to reject changes outside the two explicitly reviewed lock-provenance
fields relative to November 7. Its original historical job and rejection controls
remain in place.

## Dependency review boundary

The host lock delta from its exact `5c04c60e` input includes third-party changes:

| Package | Earlier host lock | Current host lock |
| --- | --- | --- |
| curve25519-dalek | 4.1.3 | 5.1.0 |
| ed25519 | 2.2.3 | 3.0.0 |
| ed25519-dalek | 2.2.0 | 3.0.0 |
| fiat-crypto | 0.2.9 | 0.3.0 |
| block-buffer | 0.12.1 absent | 0.12.1 added alongside 0.10.4 |
| sha2 | 0.11.1 absent | 0.11.1 added alongside 0.10.9 |

The required dependency edges also change. This observation does not prove
equivalence or security of these third-party implementations. The six RISC Zero
package version/source/checksum identities selected by the semantics reader are
unchanged; their existing SHA2 references still resolve to 0.10.9.
`whole_cargo_graph_verified` remains `false`.

The separate workspace delta uses its actual earlier `1309b9fd` pins. It adds
the local `trnm-generation-prepare-boundary` member and its settlement dependency;
registry package identities and checksums are unchanged in that workspace delta.
The current implementation map still covers the same 148 selected inputs,
seven crate roots and eight literal includes. It does not acquire whole-repository
or external implementation coverage.

## Qualification

The original fixed-artifact reconstruction observations are retained. This is
not a new guest build, native receipt verification, dependency equivalence
theorem, QROM proof or quantum work bound. The affected RISC Zero profile remains
withdrawn for current use. All prior production, consensus and post-quantum
qualification restrictions and unknown security bounds remain unchanged.
