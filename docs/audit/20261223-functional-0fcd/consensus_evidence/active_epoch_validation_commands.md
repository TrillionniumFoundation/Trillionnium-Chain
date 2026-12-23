# Active State epoch candidate: exact validation commands

Run from the dedicated repository checkout root, preserving the same Rust profile, target directory, feature selection and build environment as the corrected baseline. The corrected test-only baseline has now been recorded by the root agent, and the production patch is applied in the cloud candidate checkout. Remote application and candidate execution remain owned by the root agent.

## Preflight

```bash
bash scripts/project-preflight.sh
```

## Four new regression cases

```bash
cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib native_active_read_epoch_ -- --nocapture
```

Expected case count: 4. Each test covers both Legacy and AuthenticatedV1. The first three check the strengthened data-epoch refusal contract; the fourth preserves normal reads and typed cancellation/CPU refusals. Do not count the eight backend executions as eight independent test methods.

## Four existing library tests

Each selector is a unique test-method name in the pinned source. Expected case count: 1 per command.

```bash
cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib consumed_active_reader_refuses_a_last_callback_write -- --nocapture
```

Preserves the existing `NATIVE_POST_WRITE_CHANGED` local-integrity error after a consumed readback.

```bash
cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib original_cancellation_before_and_after_a_match_is_preserved -- --nocapture
```

Preserves original cancellation before and after readback hits.

```bash
cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib four_original_roles_are_bounded_and_a_fifth_root_never_becomes_a_receipt -- --nocapture
```

Checks the normal active reader with an existing `PostWriteReadback` scope and bounded authorized roles.

```bash
cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib persisted_state_bytes_and_root_are_local_but_progress_errors_keep_their_identity -- --nocapture
```

Preserves local-persistence versus caller-progress error classification.

## Two existing integration tests

Expected case count: 1 per command. These are in `tests/native_node.rs` and must not be passed with `--lib`.

```bash
cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test native_node test_active_state_cancellation_does_not_publish_a_commitment_or_change_generation -- --exact --nocapture
```

```bash
cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test native_node test_active_state_rechecks_generation_before_publishing_a_derived_snapshot -- --exact --nocapture
```

These protect cancellation without derived-cache publication and the existing generation-change refusal. If run together, the alternate selector `--test native_node test_active_state_ -- --nocapture` should execute exactly these two cases.

## Scope

These 10 unique test methods are targeted storage/readback regressions, not a full native gate, performance measurement, independent network acceptance, or cryptographic qualification. Preserve source hashes, command arguments, exit status and raw stdout/stderr for every actual execution. A build-only failure or a zero-test match is not a passing test result.
