# Linux AArch64 callable TaskExecutionLock foundation

This publication contains twelve qualified TaskExecutionLock source files and their complete original execution evidence. It builds on the actual published JournalLock commit [8dbb3b9e97e640a3820d890f10f320bbedd1c07c](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/8dbb3b9e97e640a3820d890f10f320bbedd1c07c), which retains the final File foundation publication and its source projections.

## Qualified behavior

The ordinary shared ELF exports `trnm_worker_task_lock_acquire_v1`, `trnm_worker_task_lock_release_v1`, and `trnm_worker_task_lock_snapshot_v1`. Acquisition uses the genuine HIA task-path program and the qualified JournalLock/File implementation. The owner has no dynamic runtime imports or needed libraries, retains one shared File statx cache, requires RELRO, and rejects writable executable LOAD segments.

| Original execution | Complete observed coverage |
| --- | --- |
| Direct HIA emission | Two original programs and actual AArch64 objects |
| Actual HIA constructor | Nine calls, including capacity and invalid-input refusal cases |
| Constructor implementation | All 45,540 text bytes and 301 CALL26 bindings |
| Native platform implementation | All 616 text bytes and five intersection branches |
| Genuine HIA task-path implementation | All 31,668 text bytes and 36 CALL26 bindings |
| Original task-path inputs | All 9,086 ordered path/task pairs in 71 complete shards |
| Path refusal inputs | All seven original refusals and unchanged caller allocations/redzones |
| Filesystem semantics | All 38 original cases, 76 original Rust/native observer processes |
| Original C and C++ consumers | C11 and C++17, each at O0 and O2; eight processes with 32 repeated owners per process |
| Fork lifetime | Two actual observer processes, each checking the child retaining a shared description during parent Drop |
| ELF corruption controls | Fourteen actual altered ELF files rejected; baseline unchanged |
| Original report corruption controls | All seven original mutations rejected |

The owner ELF is 60,528 bytes, SHA256 `5d42842b0402acc4c93bf2496c887b4661470f1faa2444baa96f7e5d44ab5924`. The unchanged original Rust oracle is 6,128,272 bytes, SHA256 `8d54814b88950bc5985a6d204cbf36d75a119391c694e3719644d1b89748a556`. Its nine retained declarations include the original Drop implementation. Original locked Cargo inputs, actual linked rlibs, five original Rust standard-library source files, complete C consumer bodies and compiler bytes are preserved. The Rust standard library was not recompiled.

Successful ownership cases check contention, explicit unlock while duplicate descriptors remain live, reacquisition, stable inode identity and actual descriptor closure. Failure cases preserve the original error ordering and unchanged output state. Path records retain full 64-bit task values and raw byte paths, including invalid UTF-8 and NUL inputs. Native JSON records are preserved as original bytes; they are not reconstructed through JavaScript number serialization.

## Source identity and publication delta

The frozen qualification root has 10,801 source files based on the complete original `57c29b66ab14d73fd86d348751b66be158fc6e8b` tree plus the qualified File, JournalLock and Task overlays. Its exact source map is retained in [qualified-source-map.json](qualified-source-map.json).

All twelve Task product files under `hia/platform/worker_task_lock_aarch64_v1/` remain byte-for-byte and mode-for-mode identical to that frozen qualification. No Task EOF or logic projection was applied.

The actual publication parent already contains the File and JournalLock ownership rows and the separately proved one-LF removals from their Python verification files. Both inherited changes retain exact byte inverses and identical Python ASTs including all source locations. [inherited-foundation-source-projection.json](inherited-foundation-source-projection.json) binds the frozen and published forms.

The only existing product paths changed here are:

- `config/hia-migration-additions-v2.json`: one appended Task foundation ownership row in the existing structure, with all earlier rows and fields preserved.
- `config/pon/pq-cross-branch-corpus-v1.json`: the existing current-source registration for that metadata file is mechanically rebound to its actual new Git blob. All other 3,818 entries and every historical field remain unchanged.

Both edits have full original-before/current-after byte inverses. The original development plan remains unchanged. [publication-source-map.json](publication-source-map.json) includes all 13,844 physical files before the new Task evidence, including the 3,043 inherited File/Journal evidence files; [publication-core-source-map.json](publication-core-source-map.json) records the 10,801 current core identities.

## Complete evidence and reconstruction

[report.json](report.json) records qualification scope and the actual durable job identities. [complete-task-semantics-original.json](complete-task-semantics-original.json) and [callable-owner-qualification-original.json](callable-owner-qualification-original.json) retain the exact native reports.

[artifact-manifest.json](artifact-manifest.json) indexes complete source controllers, launch requests, natural terminal states, original stdout/stderr, binaries, 71 path shards, original test bodies, ELF negatives, runtime inputs and historical failures. Deduplication compares complete bytes. Objects use identity or gzip encoding and lossless chunks of at most 8 MiB; every new Git file remains at most 16 MiB. No omitted artifact is replaced by a digest-only success claim.

Run the independent reconstruction verifier from this directory:

```sh
python3 -B reconstruct_originals.py
```

It verifies the exact encoded chunks, reconstructs every original object, verifies complete original lengths and SHA256 identities, and checks every original manifest entry. Its command help describes optional extraction. [reconstruction-verification.json](reconstruction-verification.json) retains the actual full verification result.

Docker/Linux and Mac filesystem views remain explicit. The actual AArch64 GCC input was read from the same immutable qualified image; the g++ input comes from the original read-only official-package mount, not the Mac system compiler. Native read-only library modes and host modes are recorded separately. The original two-name Cargo hardlink is checked without modifying it.

The Mac publication readback retains two failed checks: importing a Linux build module required a missing host readelf, and host errno values differed from Linux. The final readback preserves exact original pure-function bodies and source locations, and reads the complete original case/path inputs from the same immutable Linux AArch64 image. No global source-reader hooks or original validators were modified, and no native product or qualification was rerun for publication.

All fourteen original authoring and qualification runtime groups are retained with their real natural terminal states. The original source-reader failure, writable-executable link failure and negative-fixture address failure remain failures. The later complete successful native run is a distinct recorded execution.

## Scope and remaining gates

This is a callable TaskExecutionLock foundation qualified on a 4,096-byte kernel-page target. The emitted platform ISA literals are not counted as rewritten business HIA; task-path decisions come from the genuine HIA program.

It does not qualify whole Worker, whole Node or whole-chain integration, ordinary service protocol, a self-hosted AArch64 compiler, allocator panic/unwind equivalence, a 64 KiB kernel-page target, production/mainnet activation, or completion of the full HIA rewrite. The original migration checker retains nine open global gates, 26 accounted legacy packages and zero retired packages.

Publication uses the original development/staged checks, migration checker, whitespace gate, hooks, complete parent and staged Git trees, exact committed-link verifier, ProfHepta account check, ordinary non-force push and Git/GitHub readback. Main and canonical references are not publication targets. GitHub-hosted CI success is not claimed.
