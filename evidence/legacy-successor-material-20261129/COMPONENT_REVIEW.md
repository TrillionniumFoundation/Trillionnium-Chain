# Legacy successor arithmetic material: candidate and component evidence

## Result and scope

The candidate extends an existing bounded arithmetic cache to standard Legacy admission. The exact native Node fixture now observes `CheckedApply` with zero changed keys for both admitted children after complete child readback. The final candidate passed 27 distinct local Node cases: two additions and 25 unchanged regression cases. The two additions also passed separately before the grouped regressions.

This is evidence of less repeated commitment arithmetic in the exercised admission path. It is not an ARM64 service latency measurement, proof of the four-second confirmation target, qualification of the complete NativeIoOwner boundary, or evidence about model learning. The original ARM64 confirmation failure remains open. All attempted builds, failed assertions, fixture revisions, and the original cold-recovery control are retained.

## Source identity and change

- Repository: `TrillionniumFoundation/Trillionnium-Chain`.
- Parent: `9c1d9e310caf7ce859b374965f4debcd83d78938`.
- Parent tree: `ae7a7d3148f32920c6b9e470925b0c0b364b4863`.
- Scope: two tracked files, 139 insertions and four deletions. Production change: nine insertions and four deletions. Two tests add 130 lines. No dependency, profile, toolchain pin, schema, namespace, policy, resource limit, or workflow change.

| File | Original Git blob | Final Git blob | Final SHA256 |
| --- | --- | --- | --- |
| `trillionnium/crates/trnm-pon-node/src/store.rs` | `7942a89b4395834183741df95a43872fa4db002c` | `895a4a41f365496b2b9ff19f78702894208407fc` | `0ea5d0a0029c1c687f2a5c40f1f6cdb4cfd8d66c8d68cbc917eaf7beed8ab4c2` |
| `trillionnium/crates/trnm-pon-node/src/store/historical_commitment_tests.rs` | `a4a7f64b1d6dcb64ab14d7165121e9514a2d8ad4` | `3fb919ec4e391220a44138c013b56923f0158f4e` | `ba4638ccf0bdc70c56ff516212520d4db46f69801916a98fd1dcbf8797968197` |

`candidate-final.patch` SHA256 is `13a6377f69210fedc0f207182b456ff4a10cc2e33fcba58e348f6fb31ea85749`. The final source files are 394,856 and 43,854 bytes respectively. The production source has remained byte-identical since the first after run. The candidate does not include the separate #1036 performance experiment.

### Why the original path repeats work

`persist_admission_execution` already receives the successor `CheckedCommitment` computed by M06. It first checks the header State and receipts roots. On the original source it retains this immutable successor material only for `AuthenticatedV1`. Standard Legacy readback can reuse a parent State replay prefix, but that prefix contains no successor commitment. Its complete child readback can therefore update changed keys again or build the commitment tree again.

The candidate also calls the existing `HistoricalCommitments::retain` when `legacy_persisted_root_arithmetic()` returns `Some`. That existing guard selects ordinary Legacy and excludes PQ and Growth. The separate `authenticated_arithmetic.offer_root_material` call remains strictly within the original `AuthenticatedV1` branch.

The cache supplies optional arithmetic, not a State, SQL row, permission, admission result, or accepted root. `state_at_with_replay_prefix` still obtains current database State and a fresh stored root. `checked_snapshot_with_optional_arithmetic` compares every actual canonically encoded key/value before reusing unchanged tree material, keeps original wire and resource checks, and falls back to the existing preparation path on mismatch. Its unchanged-root operation checks the previous root and key count. This does not remove the cost of reading, encoding, or comparing actual State.

The existing cache limits remain eight entries, 2 MiB payload, and 16 MiB retained software charge. These accounting limits are not an RSS bound. Retaining a successor may change which optional entry is evicted. The component observations do not establish whole-workload net latency or memory benefit.

## Mechanistic before/after observation

These are the original `derived_commitment_status().last` diagnostics captured immediately after real `Node::admit`, before another State read can replace them. The admission's final active-State fence is a separate read; the captured observation is the just-written child readback. These are native signed-chain fixtures using repository APIs, not a substitute implementation.

| Child | Actual keys / payload bytes | Original production with fixture v1 | Candidate production with fixture v1 and v2 |
| --- | --- | --- | --- |
| First | 8 / 753 | `CheckedApply`, changed keys 4, workspace charge 72,154 | `CheckedApply`, changed keys 0, workspace charge 71,130 |
| Second | 9 / 928 | `RebuiltTree`, changed keys 0, workspace charge 77,282 | `CheckedApply`, changed keys 0, workspace charge 77,282 |

`changed_keys = 0` alone does not show reuse: the original second child rebuilt the tree. The method and changed-key count must be read together. Workspace charge is existing deterministic accounting, not a measured process-memory saving. No service speedup is inferred from build times or these tiny fixture runtimes.

## Complete attempt history

All wall times below include the stated driver/build work and are reported to preserve actual cost. They are not a paired benchmark. The environment was a shared container without machine exclusivity or OS-cache controls.

| Attempt | Source and fixture | Actual result | Driver wall seconds |
| --- | --- | --- | ---: |
| Initial before | Original production; initial unformatted test addition | Cargo exit 101. Rustc received SIGKILL while compiling the Node test library. No tests executed. | 387.213 |
| Real before | Original production; formatted fixture v1 `7cc2da51bff4ae8260a7507f1dc89d18fbb80aca` | Compilation completed. Two tests executed: zero passed, two failed. Native tests took 0.13 s. | 769.175 |
| First after | Candidate production `895a4a4`; exactly the same fixture v1 | Compilation completed. Arithmetic test passed. Cancellation test reached its final cold-reopen assertion and failed there. One passed, one failed; native tests 0.15 s. | 477.912 |
| Original cold-recovery control | Unchanged existing test, directly executed from the SHA-verified original-production test binary | One passed, zero failed, zero ignored; native test 51.58 s. This is a supplementary original-case control. | 51.590 |
| Final after | Same candidate production; fixture v2 `3fb919e` | Compilation completed. Two tests executed and passed, zero ignored; native tests 0.17 s. | 434.122 |

The first real before and first after have identical fixture-v1 bytes. In the before run, the positive case fails its changed-key expectation; the cancellation case passes the original cancellation/no-publication/absence checks but fails the new expectation that optional successor material remains. That latter failure is absence of the new reuse behavior, not an old publication vulnerability.

### Fixture-v1 oracle error and bounded correction

The first after run passed cancellation, unchanged active State, unchanged block count, `UnknownParent` for the rolled-back child, retained optional material, the complete nonempty W1 callback-vector equality on retry, and actual successor State equality. It then incorrectly expected a cold-opened owner to retain the old genesis active tip after the retry had completely admitted the better chain.

Original `Node::open` calls `recover` in ordinary owner mode. Original `recovery_target` selects the best stored block and recovery activates it. The unchanged `legacy_pair_matches_full_replays_snapshot_cadence_and_cold_publication` already asserts cold publication to generation one. That exact unchanged case was executed from the original before binary and passed.

The approved correction adds the strict unchanged-active assertion before dropping the live owner, then requires cold-open active State to equal `(ids[2], 1, producer.state_at(ids[2])?)`. Every preceding cancellation, missing-row, error, State, and complete W1-vector assertion is unchanged. The full positive test is unchanged. A byte comparison verified that only this approved tail changed between fixture v1 and v2.

There was no new byte-identical final-fixture before run. The record must not be described as an unqualified same-fixture two-red-to-two-green result. The real sequence is v1 before 0/2, v1 after 1/2, independent original cold-recovery control 1/1, then corrected-v2 after 2/2.

## Regression coverage and actual outcomes

All following runs used final production and fixture bytes, canonical absolute Rust 1.95, the original Cargo profiles and lockfile, one build job, and one test thread. No original assertions were changed.

| Original selector or group | Actual result | Behavior exercised |
| --- | --- | --- |
| `store::historical_commitment_tests::` | 12 passed / 0 failed / 0 ignored; includes the two new cases | Current-row and rollback reads, schema/authorizer changes, damaged snapshot/delta/root, original context and work-check order, cancellation/error identity, final writer damage, cache bounds and invalidation. |
| `store::legacy_admission_readback::tests::` | 7 passed / 0 failed / 0 ignored | Full history replay and snapshot cadence through height 129; current intermediate deltas; child/parent SQL-source separation; schema fallback; all commit cancellation boundaries; write/DDL/transaction ABA rejection; original cold publication. |
| `store::legacy_reorg_root_tests::` | 5 passed / 0 failed / 0 ignored | Signed history/cold publication, unchanged-row and root rechecks, rollback boundaries, Growth/Auth exclusion, PQ v2/v6 State validation. |
| `final_sqlite_writer_fence_rejects_write_and_restore_after_last_context_check` | 1 passed / 0 failed / 0 ignored | Actual final writer fence after the last context check. |
| `original_transaction_readback_rejects_trigger_corruption_and_rolls_back` | 1 passed / 0 failed / 0 ignored | Original transaction readback rejects trigger corruption and rolls back. |
| `parent_qualification_survives_cancelled_write_and_restart` | 1 passed / 0 failed / 0 ignored | Cancellation, parent qualification and restart behavior through the detached path. |

The grouped regression runs contain 27 distinct cases: two additions and 25 unchanged cases. The separate final-after run repeats the two additions and should not inflate the distinct count. The final regression process ended naturally at `2026-11-29T17:52:17.152418+00:00`. No local four-second pressure run was performed.

## Toolchain and qualification limits

The private toolchain was restored from the official Rust 1.95.0 manifest dated 2026-04-16, SHA256 `821ff14e4c4a1cbe1e8915f35aff0a3fbbdf8d293ad48ab8f31e3b0440c581f9`. All five component archives were verified against that manifest. Rustc reports commit `59807616e1fa2540724bfbac14d7976d7e4a3860`, LLVM 22.1.2; the actual compiler binary SHA256 is `bff349e72704ff70bc08a234a3847338e797065bbedde5e556808bc87b7bf7c6`.

The initial failed compile emitted `UNQUALIFIED: RUSTC must be absolute`. The subsequent canonical absolute `RUSTC` satisfies that identity condition, but the original build guard still reports `UNQUALIFIED: normal Cargo loader directory set incomplete`, with the toolchain root `lib` absent from the observed loader-directory set. No guard, loader environment, or approval rule was changed to suppress this. Ordinary `Node::open`/transaction component paths actually ran; this is not qualification of the complete hosted NativeIoOwner path.

The first SIGKILL is a compilation failure, not a test failure or proven OOM. No usable cgroup counter mount was exposed. The read-only `/proc` sampler observed Cargo but did not capture Rustc, so its approximately 50 MiB sampled peak is not a compiler-memory peak. Per-attempt `RUSAGE_CHILDREN` and the sampler's limits are retained. No resource limits were changed, and no competing process was killed.

The sparse source projection used exact original blobs for all restored includes and the one required original fuzz support module. It did not replace native code with stand-ins or remove includes. Original Cargo.toml, Cargo.lock and rust-toolchain.toml hashes are recorded per run. The first format check's actual failure and its missing-source/format repairs are retained. Final original `cargo fmt --all`, `cargo fmt --all -- --check`, and `git diff --check` all returned zero.

## Original gate and publication boundary

Read and observed project rules require original preflight before edits/builds and the existing M15 boundary; actual `--dev` preflight passed before the edits and every native attempt. Final original `--dev`, `--audit`, and `git diff --check` also passed at 17:58:17 UTC; the receipt confirms the exact parent, unchanged final patch, and only the two intended tracked modifications. Exact `AGENTS.md` blob is `daadb4de994624fd8ee740547a81c07034698955`. The sole development plan was read. No remote policy was changed. The change neither introduces new authority nor changes persisted or signed domains.

The original CI workflow at this parent is `.github/workflows/trnm-required-baseline.yml`, blob `7837ff18f48b3cb9b0d38f161fc8f27a9fdbf919`. Its `pull_request` trigger has no path or branch filters; the `cross-arch-cost` matrix is not conditionally disabled. It includes `ubuntu-24.04-arm` and original Rust 1.95. The existing formal entry is:

```sh
python3 scripts/ci/run_from_zero_host.py -- \
  python3 scripts/ci/run_from_zero_native.py \
  --out "$TRNM_CI_RECEIPT_DIR/from-zero-native"
```

`FORMAL_ENTRY_READBACK.md` records the exact host/runner source pins and commands. This command belongs inside the original qualified hosted job; it was not run locally and no remote run was dispatched here. The host enforces the actual cgroup/systemd boundary, original source/binary identity, fixed CPU 25% / 100 ms, memory 2 GiB, swap zero, TasksMax 256, and the original privilege limits. The same native pressure test keeps seven packets, six-deep confirmation, 16 client worker threads, the original four-second window, checkpoints, fresh Host verification, resource/withdrawal/permission gates, and overlap definitions.

The original artifact `15314595435` from run `46270242208`, job `141369317657`, is preserved. ZIP SHA256 is `fd2782d3062accb8ec455f81e940677883df6bd0aa01c4277e5902a4819259dc`. It reports baseline confirmation 1.893650082 s and pressure zero confirmations with 3.994365247 s lower bound. Pressure submitted all seven packets but returned six history pages. Nested Host and parent CPU samples must not be summed. The original business gate failed even though all five named native processes returned zero; `all_named_tests_passed` does not mean confirmation success.

A new exact candidate must pass the original committed-source checks, full required native matrix, strict Clippy, source-integrity negatives, Markdown links, and the original confirmation gate. Those full gates have not been run locally. A future passing CI run would qualify that candidate/run; comparing it with the older ARM run would not establish paired speedup across hosts. No merge, activation, new workflow, gate relaxation, or production deployment is part of this handoff.

## Evidence layout

The adjacent per-attempt logs and receipts identify exact input hashes, command, UTC start/end, return status and log SHA256. `candidate-final.patch` and the two final source files are the reviewable candidate. Earlier patches and fixture-v1 source are retained to reconstruct the actual failed attempts. Toolchain, sparse-include restoration, final format and archive-migration receipts preserve their own provenance.

The stopped original-before and first-after test binaries were individually compressed and decompression-SHA verified before their redundant raw outputs were removed for space. They are retained separately with archive receipts, not represented as part of a small source/log evidence bundle. No active target, compiler, running process, or another agent's files was removed.
