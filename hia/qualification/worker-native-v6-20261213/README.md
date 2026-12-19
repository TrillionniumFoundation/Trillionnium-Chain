# Complete private submission and ingress snapshot observations

This directory preserves the current cloud Worker observations and records the
scope of the earlier standalone native measurements. It does not accept the
full Worker, any Rust package retirement, or whole-chain completion.

## Actual Worker source domains

The r4 selected candidate is `73515e91f678af2e34844b356b373f1a37999f41`.
The delivered archive is 1,405,708 bytes with SHA256
`1ae3857c117013f3a3dfd2ba31494cd3060dfb497140d7d3df7d41882c589e2e`.
Its bridge binds 435 original inputs and nine complete effective candidate
paths; the command interval verifies all 444 effective inputs and artifacts.

The [unchanged result](cloud-worker-r4-result.json) is **FAIL** for full Worker
acceptance. The [complete comparison](cloud-original-candidate-comparison.json)
records 350/390 original unit tests and 358/398 selected unit tests, with the
same 40 failures. Both domains produce 4/5 bounded-flush and 5/5 private-stdio
integration results. Every one of the 400 original outcomes agrees; all eight
additional selected tests pass. Original deadlines and complete suites remain.

Strict Clippy, full workspace formatting, locked/offline Cargo graph and both
final ELF inspections passed. The image retains all 43 native globals and all
11 genuine HIA bodies, with one native context/cache, no private-owner DSO,
RX/RW separation, RELRO and eager binding. Source parity does not convert the
41 failed original unit/integration cases into a successful acceptance gate.

The [verified archive](cloud-worker-r4-observations.tar.gz) includes every file
from the original baseline, r3 failed integration and r4 observations, including
raw process streams, exact source maps, ELF inspections, and post-reset artifact
availability. Its [index](cloud-worker-r4-archive-index.json) binds every member.
No original receipt was rewritten during export. The archive does not contain
the tested binaries that were lost when the temporary filesystem reset.

## Standalone static and ingress scopes

The [earlier complete static result](static-v6-prior-source-result.json) passed
68 histories, 77 complete original-function pairs and 136 fresh processes.
Its 428 source identities are its own captured interval. A later package-only
source change and the final bridge binding do not inherit that source PASS.
The final source replay failed while retaining output on a full temporary disk.

The [first ingress Rust result](ingress-v2-first-rust-result.json) contains the
fresh native and genuine owned-Serde gate for its original captured source.
The subsequent strong Rust owner symbol rejects duplicate module and crate
owners while retaining the exact native image. Its separate Rust scope passed
10 ownership/link refusals; the unchanged combined 60-second native deadline
failed twice and remains OPEN. Separately dynamically loaded Rust owners,
complete 64 MiB diagnostics and original UTF-8 byte ownership remain separate
obligations at this checkpoint.

The [environment-loss record](environment-loss-observation.json) distinguishes
retained workspace receipts, observations reported before reset, and missing
temporary payloads. Missing raw files are not reconstructed or described as
available. Git history and the transferred code bundles survived the restart.
