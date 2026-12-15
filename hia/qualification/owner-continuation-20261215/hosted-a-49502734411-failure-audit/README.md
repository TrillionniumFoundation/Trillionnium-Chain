# Hosted A original-gate failures: exact read-only audit

The push-triggered GitHub run [49502734411](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/49502734411), attempt 1, failed on producer `19e2d770576b0cd4fe9d9060b4a6493c88f92667` (tree `440f9dbfd7adb6d48543ff84595f88cc25841f86`, parent `d7624f818394c5d365f5d610dbd125396aa3cf7d`). This package preserves that FAIL. It does not replace any earlier independent CI or local observation.

## Exact stopping points

- **complete-worker-v9**, job `152397055603`: the unchanged original qualifier stopped in `frozen_private_source_admission`, before issuing any suite command. The raw exception is `ValueError: private submission v6 source identity differs: hia/components.json`, from `scripts/refresh_distributed_source_inventory.py:425` via the existing v3 source-admission contract. The original qualifier has `commands=[]`, `full_worker_accepted=false` and no accepted native package.
- **complete-release-unsigned-v1**, job `152397055946`: only `separate-source-domains` completed. The unchanged generator check stopped at `generate_release_unsigned_full_v1.py:23` with `ValueError: Frozen component graph differs`. Its recorded command exited 1 after 0.167816492 seconds, with `timed_out=false`. No complete original crate reference build or native/Rust differential ran.

Both require the complete frozen component manifest with SHA256 `ddac130097d10d3cde9a4e4ceb3b78d0d15a787595834978003aad3a5157d8cd` (1,016,868 bytes). A actually contains SHA256 `a55cb804210dcfbf75120497cdc57960148f6e7223ffdabdfadfd95eb5c040c9` (1,024,662 bytes). The Worker raw producer snapshot records exactly the latter bytes and Git blob `6e2c6646ed7ea4d9b960c352c44f54a5b83a1bfe`. The original pinned Worker manifest, original unsigned generator, and two genuine Git blobs were read without importing or running their code. The exact include-key comparison is in `audit-summary.json` and the raw archive. This audit does not weaken the full-manifest guard or regenerate historical pins.

## What the retained observations establish

Both input-preparation steps reported PASS with 162 locked archives. Worker producer-before and producer-after files are byte-identical, but the original report still correctly leaves `all_actual_source_domains_unchanged=false`, because admission and the complete qualification did not finish. The unsigned final input check passed and its before/after input receipts match, but `source_dependency_interval_verified=false` remains unchanged.

For unsigned, the actual source-domain command reported the candidate and historical `017149cc83a910426d39eda5f1e63e515c7e8e2f` Rust trees both as `590c080d68b458b7cfc574ed368bb7bfc271a63c`; their `config/pon` trees differ and were not relabelled. These are source identities, not a completed comparison result.

## Evidence custody

The two GitHub artifact ZIPs were downloaded through the read-only connector and checked against their exact GitHub API digests and sizes. Each nested tar.gz was streamed and independently checked against the SHA256 printed by the original job. Archive members were inventoried; only selected JSON, command output, tracebacks and source-identity material were extracted. No archive program was executed.

`complete-selected-receipts.zip` contains the original raw job logs, original gate/command receipts and failures, original early before/after source and input snapshots, GitHub run/commit/artifact metadata, archive inventories, exact component manifest blobs, source snippets, and a per-file SHA256 map. The full downloaded ZIPs remain in the private audit directory recorded by `audit-summary.json`; they are not duplicated in this small review package.

No workflow was triggered or rerun, no source/test/guard/budget was changed, and no full-gate PASS is claimed. These failures occur before the affected suites; they do not constitute execution evidence for the newer SQLite or PQ owner modules. Earlier independently source-bound observations keep their original scope and identity.
