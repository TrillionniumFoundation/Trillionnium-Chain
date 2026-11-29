# Current-input budget counterfactuals: review before native execution

These are **new counterfactual subjects**, based on current commit
`7b84a9b008bd8f2237b8b1edb086b88cbb14e050`, tree
`4a3c18d7e5950a0b56bf9b2233436b45e22f42ae`. They do not execute or repair the
historical V2 subjects. Their deliberately defective production paths must never
be merged into a deployable branch. The historical commit/tree pins, source,
validator branches and failed CI observations remain unchanged.

## Why the old current-source comparison cannot run

All three old subjects differ from the current driver in root Cargo.toml,
Cargo.lock and trnm-pon-node/Cargo.toml. The Rust 1.95.0 pin matches. Three of the
four shared native test files match byte for byte. History's test file does not:
the current test requires actual native commit before qualified continuation,
uses an actual two-packet successor page, and retains its original five-second
deadline. Its first refill assertion is at line 259, not historical line 221.

`../SHARED_INPUTS_MATRIX.json` contains all 16 compared pairs and the 24 verified
Git blobs. `../history-test-old-to-current.diff` preserves the complete test
change. The current CI refusal occurred before any native control process was
started. It remains a failed comparison, not an observed expected native failure.

## Production fault mapping

### Budget subject

`budget-production.patch` changes only mining.rs and ingress/history_import.rs.

1. **Uncontrolled registered preparation.** Historical commit
   `89fb2269b0dd306fbd32c36f464842c3d7daee2b`, mining.rs blob
   `d30c3c36f02c1505e52abf398a321b896a265acf`, removes the pre-material and
   pre-parent checkpoints and calls `state_at(parent)` instead of
   `state_at_with_progress(parent, &mut progress)`. The current counterfactual
   restores those same statements at the corresponding current entry point.
   Native execution still receives its original control later in that entry.
   No invalid material, fabricated callback result or test mutation is added.

2. **Shared ownership mistaken for a held writer.** The same historical commit's
   history_import.rs blob `28139604842169e64ed69ffe1ffbefca592c64c8` binds
   `owns_node_mutex = matches!(owner, Owner::Shared(_))` before `metered_observed`.
   Its single checkpoint is then used during Work verification, held admission
   and detached execution, although `admit_shared_checked` actually releases its
   Node writer for detached execution. The current counterfactual restores this
   actual routing through the same owner variant and same CPU checkpoint. It
   retains the current API's held/detached execution fields and both existing
   M06 observation closures, but both invoke that original checkpoint.

   Current native completion qualification is retained: the admission dispatch
   still passes `completion_cpu: Some(&progress)`, exclusive admission still calls
   `admit_work_checked_with_completion`, and the original CPU ledger, worker
   accounting, packet identity, commit, original request deadline, and markers
   are untouched. The current post-commit continuation also receives that same
   caller checkpoint, instead of the current unlocked writer preparation path.
   This last call is an explicit current-API adaptation of the original ownership
   error; it is **not a byte-for-byte execution of historical V2 production**.
   No `held` flag is injected, no completion is assigned, and no fake failure is
   returned. The actual CPU sampler must produce the refusal after real debt.

   The old and current eligibility semantics differ. Consequently a new V3
   History validator must bind the current two-packet/native-commit observation;
   the historical one-packet/M06 refusal validator must remain unchanged.

### Pool subject

`pool-production.patch` changes only mining.rs. It restores the actual four
uncontrolled public calls present in historical subject
`84e68b4f7a9b2f48f9c47ed05c9a44229d186e30`, mining.rs blob
`0ce3ba1ed3732632b6d25487a7aff5865d571c50`:

- `pool_mining_batch` for batch selection;
- `prepare_from_matrices` for legacy preparation;
- `prepare_registered_material` for registered preparation;
- `pool_validate_batch` for post-search revalidation.

Those real public wrappers retain their current implementation and current
cryptographic/dependency graph; they supply the existing no-op control exactly
as their public API specifies. The counterfactual removes only the now-unused
RunBudget plumbing and cancellation arms introduced to carry that run fence.
The outer stop/deadline checks, all observation hooks, error paths, durable
completion and current read-validation optimization remain otherwise intact.
The introduction of the corrected calls is recorded directly in
`../85a905-commit.json`; the predecessor observation-only hooks are preserved in
`../db930-commit.json`.

### Pool scan subject

`pool-scan-production.patch` changes only store/mempool.rs. It restores the
reconcile call sequence present in historical subject
`ae657e262278ae4a058220f66a6a0495721eb9ad`, mempool.rs blob
`f2ceac092e6c550a6812be3bdcd1eac4e5795b20`: call the existing
`pool_reconcile_parent_with_control` wrapper, then `pool_status_snapshot`.
The original parent-read control and the guarded preview/persistence control
remain. Only propagation of the run fence into retained-row/status reads is
lost, through the same existing wrapper semantics. No row count is fabricated.

## Required V3 native result predicates

All shared tests are the current frozen originals. No timeout, fixture,
assertion, panic site, cryptographic configuration or budget quantity changes.
Each named test must run exactly once with its original name and process flags.
An arbitrary nonzero exit, compiler error, setup panic, crash or timeout never
counts as an expected negative.

### History's three current controls

The following predicates are required together, independently of the panic
message. Their full numeric budget/settlement checks reuse the existing strict
CPU observation and settled-flow validators.

- Exactly one native record with schema
  `history-detached-native-completion-control-v3`, the assigned Continue/Cancel/
  Expire mode, `qualification=NativeCommitted`, and campaign=false.
- Positive measured replay count/actual CPU, and actual CPU strictly greater
  than observed projected paid credit plus the unchanged 25,000,000 ns deficit.
- Original CPU budget: burst=2,000,000,000 ns, refill=250,000,000 ns/s,
  start reserve=100,000,000 ns, worker limit=2. Original settled-flow identity,
  zero live owners/reservations, exact paid-debit/full-settled equality, and
  unchanged pre-close/post-close stored balance are all checked.
- Actual native History observation: exactly two distinct 32-byte packet IDs,
  indices 0/1, supplied_packets=2, tip=packet 1, observation authority=false,
  no measurement failures, complete unique phase names for both packets.
- First packet Work, Execution and Commit all started and completed successfully.
  First-packet and page CPU-settle phases both complete successfully.
- No original refill resource calls (`refill_resource_checks == 0`) and no first
  refill credit observation (`first_refill_credited_ns is None`).
- First-packet SubmitResult and HistoryImport both complete with the actual
  `PUBLIC_MUTATION_CPU_BUDGET` error. Every phase in the second packet remains
  unstarted; its Work/Execution/Commit cannot have occurred.
- The original epoch-close/crash fence is preserved. A negative settled balance
  requires the exact unavailable error, unchanged active-v1 epoch marker, absent
  final flow, and page/outcome unavailable error. A clean close requires the
  unchanged exact flow and no marker, with page/outcome budget refusal.
- The actual named test process exits 101 with one failed named test and exactly
  one panic at the frozen current History test's line 259 and exact current
  `complete native continuation missed its original refill control:` marker.

No observed execution has yet confirmed these new History predicates. If the
actual production path fails elsewhere, the candidate is rejected and the
unexpected failure is retained. The validator must not be relaxed afterward to
make an unrelated observation pass.

### Other original controls

The three mining-preparation negatives keep their original assertions at lines
82/124/176, including exact error identity and BeforeStateClone versus
BeforeParentBinding mismatch. Their original packet/error/cold-commit positive
must pass. The five pool negatives keep the original panic sites 283/278,
markers, actual decoded rows (at least 512, a multiple of 256, versus expected
256), or actual completed-M06 count 2 versus 0. Both pool error/durability
positives must pass. The two scan negatives retain line 181, the original
marker, and actual rows **6 versus 2**. The current fixed subject must retain
all 21 original component controls and all 10 pool integration controls.

## Verification and publication boundaries

All three patches apply cleanly to the audited current tree. Their current
source hashes and the complete observation-hook call sequences are unchanged
outside the declared deltas; see PATCH_REVIEW_CHECKS.json. MANIFEST.json pins
every original/current candidate byte and all eight distinct shared inputs.

First native execution uses isolated current-source capsules on ROG with the
actual original Rust/Cargo 1.95.0, one release build worker, incremental=0,
original --locked graph and unchanged release artifact profile. A materialized
source capsule is not the repository's complete 4 GB Git checkout. This initial
engineering observation cannot satisfy the original full tracked-worktree
identity gate. No sparse-index/identity exception is proposed.

The final CI integration needs three immutable, explicitly named counterfactual
commit/tree identities rooted at the current base and a current driver that
accepts only those exact V3 subjects. It retains the original source-before/
source-after checks, all 16 shared-input comparisons, independent driver and
subject checkouts, fresh external targets, exact compiler/artifact checks and
the original result predicates. V2 CLI modes/pins/validators remain available
with their original semantics. Current CI must still execute all three negative
lanes and the fixed lane; a source mismatch is not a passing negative and no
lane may be skipped or converted to a diagnostic success.

All model efficacy, throughput, production activation, whole-business liveness,
FinalUse and reward claims remain false for these component counterfactuals.
