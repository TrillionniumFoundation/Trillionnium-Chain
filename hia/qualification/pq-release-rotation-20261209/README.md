# Complete native root rotation and pinned recovery

The [native owner](../../platform/pq_release_rotation/README.md) implements the
complete original public `rotate_root` and `recover_pinned` paths on Linux
x86-64. It extends the separately qualified initial-root and release-transition
owners. Both offline signer sets are preflighted before native PQ verification;
expired old roots retain the original rotation behavior, retired key IDs cannot
return, and a successful rotation invalidates current authorization at the
original point. Recovery first authenticates the independent initial-root pin,
then replays the borrowed journal and checks the independently supplied final
checkpoint. The authority owns retired IDs and an accepted-event counter; it
does **not** own an 8,192-entry journal array.

## Fresh final qualification

The final 300-input source snapshot passed all four methods in **399.653
seconds** on ROG; its outer wrapper took 399.837760 seconds. The original
1,200-second bound was unchanged. The exact native image is 1,104,552 bytes,
SHA-256 `4d2deeda04d7c3e552911cbd368d78fb4bac406750016b9794ad652a5e749549`,
with 109 combined exports, including 15 new functions. Four native construction
layers, nine units, 31 compiler invocations and 38 stages are bound by the reader.
The image explicitly depends on the system loader and libc allocation/copy/free.

The complete original/native comparison has **8,266 observations**: 56 accepted
root rotations, 8,145 accepted releases, 54 refusals, nine current checks and
13 recovery attempts, of which four succeed. Real signed operations naturally
reach all 4,096 retired key IDs and an 8,192-event recovery journal. The fixture
uses 8,278 actual signatures and 4,201 actual keys; private state is not injected
to stand in for capacity execution.

All 67 original public release tests and the new original observer execute.
A separate fresh original crypto prerequisite passes 343 tests, two doctests,
formatting and strict Clippy in 78.051317 seconds. The native fixture takes
195.001776 seconds and the independent native replay takes 107.330077 seconds;
the original public/observer work takes 125.704522 seconds. These stages overlap
and must not be added to derive the wrapper's wall time.

Twelve ordinary native groups include 48 complete-state atomic refusals and
32 concurrent independent authorities. Ten emitter controls, 41 source or
comparison controls and all 36 retained-proof mutants pass. A separate reviewer
replays the current-source reader and every one of those 36 mutants in
55.970377 seconds, with the baseline unchanged. These are actual mutant
executions, not only a source inspection of the rejection code.

## Evidence and provenance

[The publication review](publication-review.json) independently binds all
35 compact review files, both outer raw streams and all 300 current source
identities. [The review manifest](review-manifest.json) identifies the selected
bytes. [The complete qualification report](qualification/report.json),
[comparison](qualification/comparison.json), [source map](qualification/source-before.json),
[outer wrapper](pq-rotation-full-v1.wrapper.json) and
[independent replay](independent/report.json) are retained here.

The compact transport was 84,356 bytes, SHA-256
`332f88b394759a9a4ea8b7bd950f5bc4e3820c1fc5593cb0df926280a3041f03`.
The qualification report is 622,385 bytes, SHA-256
`0a757d62fe0a5dd75692d26cc06403f2bea2ac378b6dfecb537d155811a21b10`.
The full positive proof retains 2,705 payload files totalling 1,631,408,423 bytes,
excluding that report, under ROG
`/home/qian-qi/trnm-hia-continuation-386149/pq-rotation-full-v1`.
This compact selection is not a self-contained copy of every executable,
signature and negative-control payload in the full proof.

The formal durable job is `1a25e95f890-10ced-15f3`; the independent replay is
`1a25ea2af28-10ced-16fd`. Both have authoritative terminal exit code zero.
The earlier 298-input snapshot belongs to the orchestration review. The final
300-input qualification includes both repaired shared qualification helpers;
the earlier snapshot is not relabelled with the new source identities.

## Remaining scope

All four methods enter the new mandatory rotation group in the
[36-group CI partition](../pq-rotation-ci-partition-20261209/README.md).
The [shared-harness repair](../pq-harness-repair-20261209/README.md) is separately
qualified against the three earlier owners. Neither set of local results proves
hosted execution of the complete workflow.

Accepted-bundle callback composition, durable authority storage, allocation
failure and unwind parity, constant-time qualification, cross-target behavior,
Node integration, activation and original-package retirement remain open.
All nine whole-project gates remain open and all 26 original packages remain
retained. No whole-chain HIA completion is claimed.
