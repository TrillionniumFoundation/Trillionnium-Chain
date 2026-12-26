# Which experiments can be replayed on V10b?

This is an offline source and fixture comparison of the pinned [main snapshot](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e)
and [PR 1118's candidate](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c).
The separate [caller snapshot](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/833581a2587cfe68cb418fd1cd5ae4d35623fc95)
supplies the local experiments. The candidate does not contain that
`tests/experiments` directory. No candidate binary was built or run
for this comparison. Use separate targets, original assertions and
new receipts for each revision.

**First replay the native M06 observation and compare both Node backends
on the same packet history.** The PoN executor and confirmation loop
are textually unchanged, but the persistent state path they use changed.
The highest-value new Cell comparison is the candidate's existing
matched-I/O example followed by complete release and typed loader checks.

## Reuse by scope

| Source or prior experiments | Reuse decision | Reason |
|---|---|---|
| [M06 paired](../m06_paired/README.md) | Prior caller can target a fresh candidate release libtest | Same ignored observation, executor and two formal recorder and analysis modules. Supply a distinct, trusted candidate binary and output directory. Check all 84 rows and repeat five times. |
| [Two Node replay](../two_node_replay/README.md) | Prior driver can be staged unchanged in a separate candidate workspace | It records local manifest and lock bytes before and after the build. The two integration targets and selected Node method headers are retained. Require unambiguous candidate artifacts and new digests. |
| [Confirmation schedule](../confirmation_native_schedule/README.md), [changing work](../confirmation_work_windows/README.md), [lookup cost](../confirmation_work_cost/README.md) | Reuse the caller logic after an independent input binding | Shared runner fixes main's Cargo.toml, Cargo.lock and Node store.rs. All three differ. Recheck the same expected per-tip observations and clean restarts. |
| [V5 replay](../model_chain_replay/README.md), [mixed load](../model_mixed_load/README.md), [receiver costs](../receiver_costs/README.md), [paired reader](../paired_reader_recovery/README.md) | Make a separate candidate build record and rerun the checks | The V5 source, fixture and vector match. The input pins and older compiled-library receipts do not establish candidate provenance. Never transplant measured times. |
| [Cell payments](../cell_service_payment/README.md) and [renewal](../cell_renewal_native/README.md) | Retain the fixtures and make a fresh candidate binding | The storage service version and funding test files match. Their shared staging helper checks the old Cargo.lock. Recheck each reservation, service receipt, beneficiary, funding and reopened balance. |
| [M09 materialization](../cell_v5_materialization/README.md), [piece scale](../cell_piece_scale/README.md), [source processes](../cell_bep52_processes/README.md) | Rebind the full source inventory | Of 1,781 pinned inputs at 984ab6ad, one is an external experiment helper. Among 1,780 project inputs, 1,372 match V10b, 128 changed and 280 are absent. This counts exact paths. |
| [Window experiment](../cell_bep52_window/README.md) and [Legacy timing instrumentation](../legacy_commit_observation/README.md) | Reconsider the instrumentation on the new implementation | Old patches targeted specific source shapes. Prefer the candidate's native window API. Its history admission counters require the applicable observation context. Ordinary direct Node calls cannot automatically report them. |

These are source-level reuse decisions. Successful compilation, identical
transitive behavior and candidate throughput require fresh evidence.
Preserve all prior input checks on the revisions they describe.

## Native paths worth timing

### 1. Admission, execution and durable readback

In [Node store.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L5097)
the block enters `execute_derived_core_with_rejection` with the
owner's worker count. The bound call at line 3568 reaches
`pon_commitment.rs` lines 1139–1149 and
[pon_executor.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs#L3164).
The original M06 implementation accepts 1, 2, 4 or 8 workers. Preparation
uses at most the smaller of workers and transaction count. Predictions
share a snapshot. Known conflicts, same-sender batches, certain range
commands and specialized state inputs limit speculation. Commit order
is canonical and stale predictions re-execute against the current
prefix. The separate `deterministic_parallel_v1` model and trusted
grouped research owner are different entry points. The M06 paired
observation holds both timed arms at four workers and varies the
prediction strategy. A worker-count scaling experiment is a separate
comparison.

For each backend, first repeat the 16-height archive with 10 filled
blocks of 256 transfers and six empty blocks. Compare tip, receipts,
state, work, CPU and reopen time per height. Inspect the new Legacy
successor-root arithmetic reuse in `persist_admission_execution`
and the new AuthenticatedV1 [publication helper](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/post_write_readback.rs#L126).
The latter requires a qualifying original owner and unchanged account
root, no account deltas, and the expected passive metadata write and
schema. Count actual qualifying writes separately. Empty transaction
lists alone do not prove the account root was unchanged. The new
`node_commit_observation_v1` example uses a retained 50,010-byte
GrowthV2 packet. Measure it separately from the dual-store history.

### 2. Confirmation and Cell acceptance

Node `confirmations_with_progress` has identical function text at
6914–7056 on main and 6950–7092 in V10b. It accepts 1–256 unique
query pairs, groups included bodies, checks the ancestry and answers
in input order. `read_active_with_readback` now also checks the
storage epoch. Test the full path and query-only phase separately.
Repeat variable-work histories across multiple 16-block retargets.
Depth six and the required work at inclusion times six remain distinct
conditions. The ten-second spacing, 256-transaction cap, 1 MiB byte
cap and factor-four retarget bound are unchanged development settings.
The Growth callback path has its own confirmation implementation.

The [native task observation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/cell_task_computation.rs#L200)
joins the Node and M12 owners with live Cell verification and rechecks
the observations. Its result explicitly leaves cost, completion,
payment, FinalUse, independent work, learning improvement and consensus
credit unset, with zero chainwork. The owner and task contexts use an
expected claim schema. Run the old `cell_native_v1` integration target
alongside `computed_task_observation_is_read_only_on_both_backends`.
A positive replay cannot count as a paid or useful training update.

### 3. Cell data movement and publication

Start with the [matched-I/O test](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/examples/parallel_throughput_observer/fresh_current_tests.rs#L52).
It compares a 64-request window with one and two parallel peers at the
same window, for two source budget settings on one synthetic 8 MiB
fixture. Keep budgeted comparisons together. Record verified payload,
message counts, wall time and total CPU. Then separate the candidate's
ready-batch, service-quantum, scheduled and Unix idle-wait variants.
The bounded [parallel transfer APIs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs#L281)
allow up to eight peers and 64 outstanding requests per window.
Maximum staged chunk payload at eight peers is 32 MiB plus separate
overheads. A verified member is still only a member. Retain complete
version, selection, authorized typed read and cold reopen checks.

[packing.py](packing.py) regroups the public scale fixture's ordered
chunk descriptors per file, up to eight per publication group. It
reconstructs the manifests and release identities for all 60 retained
observations with the original Python verifier. [packing.json](packing.json)
reports successful-path scalar and grouped helper calls, including one
manifest call per file, then maximum grouped payload bytes for that
layout. This is a finite accounting model. It reuses each file's
reference digest and has no measured candidate times.

| Dense layout, storage width | Old calls | Grouped calls | Largest grouped payload |
|---|---:|---:|---:|
| 16 KiB | 1,030 | 134 | 128 KiB |
| 64 KiB | 262 | 38 | 512 KiB |
| 512 KiB | 38 | 10 | 4 MiB |
| 1 MiB | 22 | 8 | 8 MiB |
| 4 MiB | 10 | 6 | 16 MiB + 80 B |

For file i with n_i chunks the successful helper-count comparison is
`sum(n_i + 1)` versus `sum(ceil(n_i / 8) + 1)`. Compare the explicit
16 KiB method and the general [bounded packer](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/pack_file_batch.rs#L32)
on stable inputs within the original deadline and quotas. Each group
is a separate transaction. Earlier committed groups can remain after
an error. Neither an eightfold speedup nor whole-file atomicity follows.

## What was counted

[results.json](results.json) contains exact Git identifiers and source
ranges. Path and test vectors follow the order **same, edited, added,
removed**. For the full Rust workspace, config, toolchain and six named
reference files the counts are 1,383, 128, 229 and 280. Of 56 selected
definitions, 31 retain identical text, ten change bodies only and 15
are added. Across 34 selected Rust files, 126 direct test declarations
match, one changes and 104 are added. Test counts describe source, not
execution. The scan handles the pinned files' line-oriented definitions,
excludes surrounding attributes and helpers from function comparisons
and counts only explicit test markers. It cannot substitute for Cargo
feature resolution, macro expansion, compilation or test discovery.

The lock inventory changes from 188 to 187 package records, with
17 departed and 16 new name/version pairs. The candidate adds four
test-profile optimization overrides retaining debug and overflow checks.
Node, M06 and M09 retain empty default feature lists. M09 adds opt-in
`normal-phase-observer`. Record release and test results separately.

## Recount offline

Run from the experiments checkout with Python 3.11 or newer and Git.
For the second command set `CANDIDATE_REPO` to an existing local
repository containing the pinned V10b tree and relevant blob objects.
The base repository must contain main, callers and 984ab6ad. No remote
fetch or checkout is performed.

~~~sh
python3 -B tests/experiments/v10b_replay_scope/test_scope.py
python3 -B tests/experiments/v10b_replay_scope/scope.py --candidate "$CANDIDATE_REPO"
~~~

For later native validation in an isolated V10b worktree with offline
dependencies, preserve the original limits and check nonzero test
counts for each filter.

~~~sh
bash scripts/project-preflight.sh
cd trillionnium
cargo test --offline --locked -p trnm-pon-node --test cell_native_v1
cargo test --offline --locked -p trnm-pon-node --lib computed_task_observation_is_read_only_on_both_backends
cargo test --offline --locked -p trnm-data-availability --test store_pack_batched_16k_fresh
cargo test --offline --locked -p trnm-data-availability --example parallel_throughput_observer fresh_matched_io_three_modes_keep_exact_owners_and_payload
~~~
