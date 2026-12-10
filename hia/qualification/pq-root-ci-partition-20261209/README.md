# Mandatory PQ and RootV3 component partition

The former ML-DSA component group contains 78 real test methods, including whole
TUF, release and RootV3 fixtures. This change separates those complete modules
into four mandatory jobs while preserving the original 20-minute limit of each
job. It does not relax a test, fixture, original prerequisite or timeout.

| Mandatory group | Assigned actual methods |
| --- | ---: |
| `ml-dsa` | 39 |
| `pq-tuf` | 19 |
| `pq-release` | 8 |
| `root-v3` | 12 |
| Exact disjoint union | 78 |

The other 31 groups retain their assignments. The source selects partition plan
`split-pq-root-margin-v1`, partition schema v23 and readback schema v24. The final
reader requires all 35 same-run, same-attempt, same-head and same-tree artifacts
and all corresponding successful job results. A missing receiver, duplicated
method, changed source, omitted sidecar or re-sealed forged observation refuses.
Historical source plans retain their own original partition rules.

The complete original/native private ML-DSA gate body is unchanged. Both new
TUF and release jobs execute the complete original crypto prerequisite before
their own component methods. RootV3 retains its original fixture compilation
and pinned provider. Every new job retains success and failure observations,
the compiler receipt, original-policy build evidence and the full relevant
owner evidence under its ordinary always-run artifact steps.

Two shared shell helpers contain the exact prior inline original-policy bodies:
the 4,121-byte core helper used by the original oracle, crypto-types and ML-DSA
jobs, and the 3,045-byte state helper used by the original state-root and research
jobs. These are not replaced by the broader, behaviorally different component
helper. All qualification source snapshots bind both new helper files. The
resulting workflow is 483,254 bytes, below the unchanged 490,000-byte boundary.

## Validation and retained evidence

The complete control run passed **96 tests in 171.976 seconds**, including exact
78-method coverage, mandatory 35-artifact readback, actual omission/forgery
mutants, helper byte equivalence, compiler and piped-Cargo failure propagation,
original prerequisite wiring, source immutability and the unchanged historical
1,700-blob archive guard. All eight modified source files remained byte-identical
throughout that run. A separate read-only review found no concrete prerequisite,
roster or readback regression.

[pq-root-partition-controls.tar.gz](pq-root-partition-controls.tar.gz) is 171,631
bytes, SHA-256
`350da568fb66fe44fa1962c5c707f98ae2f54ebcaf3533d1dea44353a82929c1`.
It preserves 21 manifest-bound files, including the complete frozen source,
first failed control run, successful second run, actual historical-object
presence evidence and the original inline helper bytes. The first run retained
two obsolete 32-group assertions and a missing historical Git object; the
assertions were updated, the real objects were reverified, and the unchanged
guard passed in the full second run. No synthetic object or skipped guard was
used. Packaging diagnostics are retained separately from test results.

[review.json](review.json) records the exact method union and source hashes.
[controls.json](controls.json) records the actual command, elapsed time and raw
log identities. [publication-review.json](publication-review.json) independently
verifies every manifest member, all eight publishable source files, the original
private gate body and all five original helper call sites.

This is structural and control qualification. It does not claim that the newly
split whole jobs have completed within their deadlines or passed hosted CI.
Their actual end-to-end capacity measurements remain required. The nine project
gates remain open; this change does not retire any original package or qualify
the full HIA chain.
