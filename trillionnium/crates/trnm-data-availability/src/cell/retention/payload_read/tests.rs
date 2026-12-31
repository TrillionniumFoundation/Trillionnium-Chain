use std::time::Duration;

use super::*;
use crate::cell::{CellCacheConfigV4, CellContextV1};

mod observation;

fn deadline() -> Instant {
    Instant::now() + Duration::from_secs(10)
}

fn fixture(
    directory: &Path,
) -> (
    CellRetentionStoreV1,
    CellStoreV1,
    CellRetentionContractV1,
    Vec<u8>,
) {
    let bytes = (0..50_017)
        .map(|n| ((n * 19 + 23) % 251) as u8)
        .collect::<Vec<_>>();
    let input = directory.join("input.bin");
    fs::write(&input, &bytes).unwrap();
    let cache = CellStoreV1::open(
        &directory.join("cache.sqlite"),
        CellCacheConfigV4 {
            max_database_bytes: 16 * 1024 * 1024,
            max_logical_bytes: 4 * 1024 * 1024,
            max_chunk_rows: 64,
            max_manifest_rows: 16,
        },
    )
    .unwrap();
    let manifest = cache
        .pack_file(
            &input,
            CellContextV1 {
                family: "retained-read-native-v1".into(),
                base: [1; 32],
                parent: [2; 32],
                tokenizer: [3; 32],
                layout: [4; 32],
                runtime: [5; 32],
            },
            16_384,
        )
        .unwrap();
    let contract = CellRetentionContractV1 {
        operation: [9; 32],
        funding_operation: [10; 32],
        manifest,
        retain_from_height: 0,
        retain_until_height: 10,
        maximum_repair_bytes: bytes.len() as u64,
        successor: None,
    };
    let mut arena = CellRetentionStoreV1::create(
        &directory.join("retained"),
        CellRetentionConfigV1 {
            store_id: [11; 32],
            capacity_bytes: 65_536,
            maximum_obligations: 16,
        },
    )
    .unwrap();
    arena.reserve_until(contract.clone(), deadline()).unwrap();
    (arena, cache, contract, bytes)
}

#[test]
fn bounded_arena_read_returns_exact_multichunk_bytes_without_cache_or_debit_changes() {
    let dir = tempfile::tempdir().unwrap();
    let (mut arena, cache, contract, bytes) = fixture(dir.path());
    let initial = arena
        .acknowledge(contract.operation, &cache, deadline())
        .unwrap();
    drop(cache);
    fs::remove_file(dir.path().join("cache.sqlite")).unwrap();
    let actual = arena
        .read_payload_controlled(
            contract.operation,
            bytes.len() as u64,
            deadline(),
            &mut || Ok(()),
        )
        .unwrap();
    assert_eq!(actual, bytes);
    assert_eq!(
        arena.verify(contract.operation, deadline()).unwrap(),
        initial
    );
}

#[test]
fn bounded_arena_chunk_read_returns_each_exact_original_range_without_full_payload_allocation() {
    let dir = tempfile::tempdir().unwrap();
    let (mut arena, cache, contract, bytes) = fixture(dir.path());
    let initial = arena
        .acknowledge(contract.operation, &cache, deadline())
        .unwrap();
    drop(cache);
    fs::remove_file(dir.path().join("cache.sqlite")).unwrap();
    for (index, expected) in bytes.chunks(16_384).enumerate() {
        let actual = arena
            .read_chunk_controlled(
                contract.operation,
                contract.manifest.id(),
                index as u32,
                deadline(),
                &mut || Ok(()),
            )
            .unwrap();
        assert_eq!(actual, expected);
        assert!(actual.len() <= 16_384);
    }
    assert_eq!(
        arena.verify(contract.operation, deadline()).unwrap(),
        initial
    );
}

#[test]
fn bounded_arena_chunk_read_requires_ack_original_manifest_range_and_deadline() {
    let dir = tempfile::tempdir().unwrap();
    let (mut arena, cache, contract, _) = fixture(dir.path());
    assert!(arena
        .read_chunk_controlled(
            contract.operation,
            contract.manifest.id(),
            0,
            deadline(),
            &mut || Ok(())
        )
        .is_err());
    let initial = arena
        .acknowledge(contract.operation, &cache, deadline())
        .unwrap();
    assert!(arena
        .read_chunk_controlled(contract.operation, [99; 32], 0, deadline(), &mut || Ok(()))
        .is_err());
    assert!(arena
        .read_chunk_controlled(
            contract.operation,
            contract.manifest.id(),
            4,
            deadline(),
            &mut || Ok(())
        )
        .is_err());
    assert!(arena
        .read_chunk_controlled(
            contract.operation,
            contract.manifest.id(),
            0,
            Instant::now() - Duration::from_secs(1),
            &mut || Ok(())
        )
        .is_err());
    assert!(matches!(
        arena.read_chunk_controlled(
            contract.operation,
            contract.manifest.id(),
            0,
            deadline(),
            &mut || Err(CellErrorV1::Invalid("chunk owner cancelled"))
        ),
        Err(CellErrorV1::Invalid("chunk owner cancelled"))
    ));
    assert_eq!(
        arena.verify(contract.operation, deadline()).unwrap(),
        initial
    );
    arena
        .retire(contract.operation, 10, None, deadline())
        .unwrap();
    assert!(arena
        .read_chunk_controlled(
            contract.operation,
            contract.manifest.id(),
            0,
            deadline(),
            &mut || Ok(())
        )
        .is_err());
}

#[test]
fn bounded_arena_chunk_read_checks_requested_actual_bytes_without_using_valid_cache() {
    let dir = tempfile::tempdir().unwrap();
    let (mut arena, cache, contract, bytes) = fixture(dir.path());
    arena
        .acknowledge(contract.operation, &cache, deadline())
        .unwrap();
    arena.arena.seek(SeekFrom::Start(32_768)).unwrap();
    arena.arena.write_all(&[0xff]).unwrap();
    arena.arena.sync_all().unwrap();
    cache.verify_complete(&contract.manifest).unwrap();
    assert_eq!(
        arena
            .read_chunk_controlled(
                contract.operation,
                contract.manifest.id(),
                0,
                deadline(),
                &mut || Ok(())
            )
            .unwrap(),
        &bytes[..16_384]
    );
    assert!(arena
        .read_chunk_controlled(
            contract.operation,
            contract.manifest.id(),
            2,
            deadline(),
            &mut || Ok(())
        )
        .is_err());
    let row = arena.required_row(contract.operation).unwrap();
    assert_eq!(row.initial_bytes, bytes.len() as u64);
    assert_eq!(row.repair_bytes, 0);
}

fn chunk_read_checkpoint_count(
    arena: &mut CellRetentionStoreV1,
    contract: &CellRetentionContractV1,
) -> usize {
    let mut calls = 0;
    arena
        .read_chunk_controlled(
            contract.operation,
            contract.manifest.id(),
            0,
            deadline(),
            &mut || {
                calls += 1;
                Ok(())
            },
        )
        .unwrap();
    assert!(calls > 0);
    calls
}

#[test]
fn bounded_arena_chunk_read_refuses_final_callback_metadata_changes() {
    for mutation in ["checksum", "retirement", "schema"] {
        let dir = tempfile::tempdir().unwrap();
        let (mut arena, cache, contract, _) = fixture(dir.path());
        arena
            .acknowledge(contract.operation, &cache, deadline())
            .unwrap();
        let total = chunk_read_checkpoint_count(&mut arena, &contract);
        let mut retired = arena.required_row(contract.operation).unwrap();
        retired.status = 2;
        let database = dir.path().join("retained/retention.sqlite");
        let mut calls = 0;
        let result = arena.read_chunk_controlled(
            contract.operation,
            contract.manifest.id(),
            0,
            deadline(),
            &mut || {
                calls += 1;
                if calls == total {
                    let connection = Connection::open(&database).unwrap();
                    match mutation {
                        "checksum" => {
                            connection
                                .execute(
                                    "UPDATE obligations SET checksum=zeroblob(32) WHERE operation=?1",
                                    [contract.operation.as_slice()],
                                )
                                .unwrap();
                        }
                        "retirement" => {
                            connection
                                .execute(
                                    "UPDATE obligations SET status=2,checksum=?2 WHERE operation=?1",
                                    params![contract.operation.as_slice(), row_checksum(&retired)],
                                )
                                .unwrap();
                        }
                        "schema" => {
                            connection.execute("CREATE TABLE extra(value INTEGER)", []).unwrap();
                        }
                        _ => unreachable!(),
                    }
                }
                Ok(())
            },
        );
        assert_eq!(calls, total);
        let expected = match mutation {
            "checksum" => "retention row integrity",
            "retirement" => "retention unavailable",
            "schema" => "retention schema",
            _ => unreachable!(),
        };
        assert!(
            matches!(result, Err(CellErrorV1::Invalid(reason)) if reason == expected),
            "final {mutation} must refuse already-read chunk bytes"
        );
    }
}

#[test]
fn bounded_arena_chunk_read_refuses_final_callback_physical_capacity_change() {
    let dir = tempfile::tempdir().unwrap();
    let (mut arena, cache, contract, _) = fixture(dir.path());
    arena
        .acknowledge(contract.operation, &cache, deadline())
        .unwrap();
    let total = chunk_read_checkpoint_count(&mut arena, &contract);
    let path = dir.path().join("retained/payload.arena");
    let mut calls = 0;
    let result = arena.read_chunk_controlled(
        contract.operation,
        contract.manifest.id(),
        0,
        deadline(),
        &mut || {
            calls += 1;
            if calls == total {
                OpenOptions::new()
                    .write(true)
                    .open(&path)
                    .unwrap()
                    .set_len(0)
                    .unwrap();
            }
            Ok(())
        },
    );
    assert_eq!(calls, total);
    assert!(matches!(
        result,
        Err(CellErrorV1::Invalid("retention physical capacity"))
    ));
}

#[cfg(unix)]
#[test]
fn bounded_arena_chunk_read_refuses_final_callback_arena_replacement() {
    let dir = tempfile::tempdir().unwrap();
    let (mut arena, cache, contract, _) = fixture(dir.path());
    arena
        .acknowledge(contract.operation, &cache, deadline())
        .unwrap();
    let total = chunk_read_checkpoint_count(&mut arena, &contract);
    let path = dir.path().join("retained/payload.arena");
    let previous = dir.path().join("retained/original.arena");
    let mut calls = 0;
    let result = arena.read_chunk_controlled(
        contract.operation,
        contract.manifest.id(),
        0,
        deadline(),
        &mut || {
            calls += 1;
            if calls == total {
                fs::rename(&path, &previous).unwrap();
                let replacement = OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(&path)
                    .unwrap();
                FileExt::allocate(&replacement, 65_536).unwrap();
                replacement.set_len(65_536).unwrap();
                replacement.sync_all().unwrap();
            }
            Ok(())
        },
    );
    assert_eq!(calls, total);
    assert!(matches!(
        result,
        Err(CellErrorV1::Invalid("retention arena identity"))
    ));
}

#[test]
fn bounded_arena_chunk_read_refuses_deadline_crossed_inside_final_callback() {
    let dir = tempfile::tempdir().unwrap();
    let (mut arena, cache, contract, _) = fixture(dir.path());
    let initial = arena
        .acknowledge(contract.operation, &cache, deadline())
        .unwrap();
    let total = chunk_read_checkpoint_count(&mut arena, &contract);
    let end = Instant::now() + Duration::from_millis(250);
    let mut calls = 0;
    let result = arena.read_chunk_controlled(
        contract.operation,
        contract.manifest.id(),
        0,
        end,
        &mut || {
            calls += 1;
            if calls == total {
                std::thread::sleep(
                    end.saturating_duration_since(Instant::now()) + Duration::from_millis(1),
                );
            }
            Ok(())
        },
    );
    assert_eq!(calls, total);
    assert!(matches!(
        result,
        Err(CellErrorV1::Invalid("retention deadline"))
    ));
    assert_eq!(
        arena.verify(contract.operation, deadline()).unwrap(),
        initial
    );
}

#[test]
fn bounded_arena_read_refuses_pending_retired_and_missing_obligations() {
    let dir = tempfile::tempdir().unwrap();
    let (mut arena, cache, contract, bytes) = fixture(dir.path());
    assert!(arena
        .read_payload_controlled(
            contract.operation,
            bytes.len() as u64,
            deadline(),
            &mut || Ok(())
        )
        .is_err());
    assert!(arena
        .read_payload_controlled([99; 32], bytes.len() as u64, deadline(), &mut || Ok(()))
        .is_err());
    arena
        .acknowledge(contract.operation, &cache, deadline())
        .unwrap();
    arena
        .retire(contract.operation, 10, None, deadline())
        .unwrap();
    assert!(arena
        .read_payload_controlled(
            contract.operation,
            bytes.len() as u64,
            deadline(),
            &mut || Ok(())
        )
        .is_err());
}

#[test]
fn bounded_arena_read_enforces_allocation_and_original_deadline_without_recharging() {
    let dir = tempfile::tempdir().unwrap();
    let (mut arena, cache, contract, bytes) = fixture(dir.path());
    let initial = arena
        .acknowledge(contract.operation, &cache, deadline())
        .unwrap();
    assert!(matches!(
        arena.read_payload_controlled(
            contract.operation,
            bytes.len() as u64 - 1,
            deadline(),
            &mut || Ok(())
        ),
        Err(CellErrorV1::Invalid("retention read allocation limit"))
    ));
    let mut called = false;
    assert!(arena
        .read_payload_controlled(
            contract.operation,
            bytes.len() as u64,
            Instant::now() - Duration::from_secs(1),
            &mut || {
                called = true;
                Ok(())
            }
        )
        .is_err());
    assert!(!called);
    assert_eq!(
        arena.verify(contract.operation, deadline()).unwrap(),
        initial
    );
}

#[test]
fn bounded_arena_read_checks_actual_late_chunk_and_cannot_substitute_cache_bytes() {
    let dir = tempfile::tempdir().unwrap();
    let (mut arena, cache, contract, bytes) = fixture(dir.path());
    arena
        .acknowledge(contract.operation, &cache, deadline())
        .unwrap();
    arena.arena.seek(SeekFrom::Start(32_768)).unwrap();
    arena.arena.write_all(&[0xff]).unwrap();
    arena.arena.sync_all().unwrap();
    cache.verify_complete(&contract.manifest).unwrap();
    assert!(arena
        .read_payload_controlled(
            contract.operation,
            bytes.len() as u64,
            deadline(),
            &mut || Ok(())
        )
        .is_err());
    let row = arena.required_row(contract.operation).unwrap();
    assert_eq!(row.initial_bytes, bytes.len() as u64);
    assert_eq!(row.repair_bytes, 0);
}

#[test]
fn bounded_arena_read_cancellation_is_not_swallowed_as_corruption_or_repair_permission() {
    let dir = tempfile::tempdir().unwrap();
    let (mut arena, cache, contract, bytes) = fixture(dir.path());
    let initial = arena
        .acknowledge(contract.operation, &cache, deadline())
        .unwrap();
    let mut count = 0;
    let result = arena.read_payload_controlled(
        contract.operation,
        bytes.len() as u64,
        deadline(),
        &mut || {
            count += 1;
            Err(CellErrorV1::Invalid("reader owner cancellation"))
        },
    );
    assert!(matches!(
        result,
        Err(CellErrorV1::Invalid("reader owner cancellation"))
    ));
    assert_eq!(count, 1);
    assert_eq!(
        arena.verify(contract.operation, deadline()).unwrap(),
        initial
    );
}

#[cfg(unix)]
#[test]
fn bounded_arena_read_refuses_replaced_path_even_when_old_fd_has_valid_bytes() {
    let dir = tempfile::tempdir().unwrap();
    let (mut arena, cache, contract, bytes) = fixture(dir.path());
    arena
        .acknowledge(contract.operation, &cache, deadline())
        .unwrap();
    let path = dir.path().join("retained/payload.arena");
    let previous = dir.path().join("retained/original.arena");
    fs::rename(&path, &previous).unwrap();
    let replacement = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(&path)
        .unwrap();
    FileExt::allocate(&replacement, 65_536).unwrap();
    replacement.set_len(65_536).unwrap();
    replacement.sync_all().unwrap();
    assert!(matches!(
        arena.read_payload_controlled(
            contract.operation,
            bytes.len() as u64,
            deadline(),
            &mut || Ok(())
        ),
        Err(CellErrorV1::Invalid("retention arena identity"))
    ));
    assert_eq!(fs::read(&previous).unwrap()[..bytes.len()], bytes);
}

#[test]
fn inspection_reads_charged_pending_copy_without_ack_or_debit() {
    let dir = tempfile::tempdir().unwrap();
    let (mut arena, cache, contract, bytes) = fixture(dir.path());
    let mut checkpoint = || Ok(());
    let mut control = OperationControl {
        deadline: deadline(),
        checkpoint: &mut checkpoint,
        stopped: false,
    };
    // Establish the ordinary interruption boundary between a charged, durable
    // initial copy and its acknowledgement. No committed state is rewound.
    let mut row = arena.required_row(contract.operation).unwrap();
    assert_eq!(row.status, 0);
    assert_eq!(row.initial_bytes, 0);
    row.initial_bytes = contract.manifest.size();
    arena
        .write_row_controlled(&row, false, &mut control)
        .unwrap();
    arena
        .copy_payload_controlled(&row, &cache, &mut control)
        .unwrap();
    let pending = arena.readback(&row).unwrap();
    assert!(!pending.acknowledged);
    assert_eq!(pending.initial_copy_bytes_committed, bytes.len() as u64);
    assert_eq!(pending.repair_bytes_committed, 0);
    let actual = arena
        .inspect_payload_controlled(
            contract.operation,
            bytes.len() as u64,
            deadline(),
            &mut || Ok(()),
        )
        .unwrap();
    assert_eq!(actual, bytes);
    let after = arena.required_row(contract.operation).unwrap();
    assert_eq!(row_checksum(&after), row_checksum(&row));
    assert_eq!(arena.readback(&after).unwrap(), pending);
    let acknowledged = arena
        .reconcile_acknowledgement(contract.operation, deadline())
        .unwrap();
    assert!(acknowledged.acknowledged);
    assert_eq!(
        acknowledged.initial_copy_bytes_committed,
        pending.initial_copy_bytes_committed
    );
    assert_eq!(acknowledged.repair_bytes_committed, 0);
}
