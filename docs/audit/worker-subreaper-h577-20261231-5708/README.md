# Worker Subreaper final source-commit qualification

This is retained execution evidence for source commit 577cb34d07a5c4a74e44796ec018f27ef3d93d3d (H). Reports and raw logs keep their original execution identity. A later evidence-only commit E is a separate event; this directory does not claim the H tests ran at E.

## Observed results

| Gate | Actual result | Durable job |
| --- | --- | --- |
| Committed producer and native-output readback | 102 source inputs and 2 native outputs; actual H before and after | 1a2cc6093bc-13a23-4bbc |
| Final current-route controls | 48 passed, zero skipped, 8.409 seconds | 1a2cc9f84f0-13a23-4eea |
| Real isolated Worker consumer execution | 8 methods passed in the actual Worker subprocess | 1a2cc9f9102-13a23-4eec |

The 48 controls comprise 15 current publication/source controls, all 8 current consumer controls, 13 route/collector controls, 8 runtime-profile controls, and 4 shared guarded-suite lifecycle controls. Their exact identifiers are retained in global-controls/report.json and the unmodified unittest log. The separate Worker subprocess executes the same 8 consumer methods through the real worker_suite.run_parallel_suite entry point; it is a separate process-observation gate, not 8 additional unique methods.

The actual routed catalogue contains **4,032 discovered tests**. This is a discovery and partition denominator, not a claim that 4,032 tests executed. The complete-partition-closure.json file retains descriptor(ids, "all", plan) for each of all 21 plans. Each descriptor checks all its partitions. Repeated per-group descriptor runs are not presented as additional coverage.

Both H execution intervals bind the complete 8,385-entry qualification source map. The global gate also retains its full before/after physical size, mode and SHA-256 map. The exact producer roster remains 102 inputs plus 2 native outputs. The catalogue, complete partition closure, source maps, requests, receipts, raw stdout/stderr and runtime control observations are included without rewriting their contents.

## Actual isolated process and runtime identity

The actual Worker PID was **1395368**, its launcher parent and process-group leader **1395367**. The parent mount namespace was **4026531832** and the Worker mount namespace **4026533120**. The package was the pinned official libc6_2.43-2ubuntu2.9_amd64.deb:

- Package: 2,105,392 bytes, SHA-256 7da449937f888e93ff88cdd94a0025b6093a635fe0ff3627a16cf76c1e907754.
- Loaded libc: 2,190,608 bytes, SHA-256 74e5624e4c170ab0583b76f7dd2ccbb84a97abdfbb3aeccd8b20780d2fcbfbfa.
- Loaded loader: 254,864 bytes, SHA-256 762c680e5d2f5c391602b431e5b6c5ee79ee360bf98b86fdc72863da6e98e0dc.

The original Worker receipt validator remains in use. Its source bytes were retained unchanged by the runtime integration. The isolated launcher checks the actual child PID, parent, process group, namespace and pidfd before releasing its launch barrier. The final real Worker receipt carries the actual child PID rather than the wrapper PID. Runtime controls retain nonzero exit 23, reject eight forms of forged identity, reject changed loaded inputs, observe host libraries unchanged, and keep unrelated Worker modules on their existing direct execution path.

Two cleanup regressions were added while preserving all six original runtime controls: failure to create the second pipe must close the first real descriptor pair, and a poll/kill exit race must still perform bounded wait, close the real pidfd, and preserve the original launch exception. Prior failing controls, earlier producer attempts and cross-glibc desktop executions remain separate historical evidence; this H package does not relabel them.

## Producer evidence and older ordinary test counts

The complete native producer and ordinary Rust executions occurred at 357ab8ad36cc02eefd38143b27a4af49d367ce35. Their qualified source and product bytes were read back at H; they were not rerun or relabelled as H executions.

Ordinary default **447** is 437 unit + 5 flush_bounded_runtime + 5 private_submit_stdio. Selected native **449** is 439 unit + 5 + 5. The original raw reports preserve these executable totals, zero failed/ignored/measured/filtered results, and locked offline Clippy checks. The retained original archive is chain-subreaper-final-evidence-before-committed-5708534238ec.tar.gz, 11,530,801 bytes, SHA-256 a97d71d27f281fa6a3fee9af82bbf6ba69535915ddec8603538a7045f6b10742.

Native products read back at H:

| Product | Bytes | SHA-256 |
| --- | ---: | --- |
| worker_subreaper_selfhost.manifest | 10,718 | 3a5a03451febcd203bcaf90ae676b42f0fb051cdcbdc51b547f9627f667da939 |
| worker_subreaper_selfhost.hex | 81,921 | c9e8b6bbc78437b1fee24c8848c147c557205507897948420cd7eb6954adb47e |

The manifest serializes the retained 80 loader-source inputs. The full 102-input current producer interval and committed readback are bound separately by their complete reports. These results do not imply that all Worker lifecycle or whole-chain native migration gates are closed.

## Finite producer and global observer boundary

The finite producer binds the sources that produce or directly validate this native publication. Global routing, catalogue collection and partition observation use the full qualify.sources() interval. Recursively adding the current Node owner provider/epoch into the Worker producer would form a hash cycle because that Node epoch already binds the Worker native manifest. The explicit 102-input producer and complete 8,385-input qualification observation avoid that cycle while retaining the actual executed routing inputs.

Evidence is installed only below docs/audit/worker-subreaper-h577-20261231-5708/, outside the source map, as checked by the real H global gate. No evidence is installed under a source-discovered .hepta path or over an existing compiler-binding/qualification authority.

## Raw retention and installation

Original evidence files are unchanged. Install copies preserve exact bytes and use Git regular-file mode 100644. The manifest records each payload's original path, physical mode and digest where applicable. Original private 0600 evidence files are not chmodded or passed off as production-mode inputs.

All logs, requests, receipts, control observations, complete catalogues, partition results, source maps and reports are retained. The only omitted runtime tree entries are reproducible files and symlinks below runtime-profile/package/, created by extracting the fixed official package. Their exact paths, modes, sizes, digests or symlink targets appear in retained-runtime-dependencies.json; originals remain in place. An intentionally modified runtime-input fixture keeps its actual observed digest instead of being replaced with pristine package bytes. The original package identity is recorded independently.

The external install manifest lists every archive member, including manifest.json, with byte length, SHA-256 and intended Git mode. The ZIP digest lives outside the ZIP, avoiding self-reference. The package builder reads only the fixed central source tree and writes only its home evidence directory.

## Evidence-only commit E

The original source contract checks that the requested committed head is the actual checkout HEAD before and after readback. After committing evidence, call publish.verify_existing(Path(actual_checkout), E), not verify_existing(..., H) on an E checkout.

The observers/evidence-commit-readback-portable.py file is a prepared, unexecuted external readback observer. Its JSON standard input contains head (E), source_head (H), root (the actual E checkout), evidence_root (this installed evidence directory), output (a fresh external directory), and evidence_paths (the exact approved evidence-only paths). It checks H ancestry, the finite Git delta, complete source-map membership, producer/native/global bytes and modes, and the original committed readback at E. Its report explicitly records **zero tests executed at E**. E's hash belongs in that external readback receipt and is not inserted into files belonging to E itself.
