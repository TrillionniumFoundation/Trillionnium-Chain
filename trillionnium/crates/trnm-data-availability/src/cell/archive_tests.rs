use std::io::{Seek, SeekFrom, Write};

use super::*;
use crate::cell::{
    fetch_tensor_model_to_file, CellCacheConfigV4, CellClosureFileV1, CellContextV1,
    CellFileRoleV1, CellLoaderContextV1, CellPeerLimitsV1, CellReleaseClosureV1,
    CellReleaseFetchLimitsV1, CellReleaseLimitsV1, CellTensorContractV1, CellTensorDTypeV1,
    CellTensorFileV1, CellTensorSpecV1,
};

fn deadline() -> Instant {
    Instant::now() + Duration::from_secs(20)
}

fn config(capacity: u64) -> CellReleaseRetentionConfigV2 {
    CellReleaseRetentionConfigV2 {
        retention: CellRetentionConfigV1 {
            store_id: [21; 32],
            capacity_bytes: capacity,
            maximum_obligations: 32,
        },
        maximum_releases: 16,
    }
}

fn cache(directory: &Path, name: &str) -> CellStoreV1 {
    CellStoreV1::open(
        &directory.join(name),
        CellCacheConfigV4 {
            max_database_bytes: 4 * 1024 * 1024,
            max_logical_bytes: 2 * 1024 * 1024,
            max_chunk_rows: 256,
            max_manifest_rows: 64,
        },
    )
    .unwrap()
}

fn fixture(directory: &Path) -> (CellStoreV1, CellReleaseRetentionContractV2) {
    let cache = cache(directory, "cache.sqlite");
    let context = CellContextV1 {
        family: "release-retention-test-v1".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime: [5; 32],
    };
    let mut files = Vec::new();
    let mut objects = Vec::new();
    for (index, (name, role)) in [
        ("base.bin", CellFileRoleV1::Base),
        ("router.bin", CellFileRoleV1::Router),
        ("tokenizer.json", CellFileRoleV1::Tokenizer),
    ]
    .into_iter()
    .enumerate()
    {
        let bytes = vec![index as u8 + 17; 200 + index * 17];
        let path = directory.join(name);
        fs::write(&path, &bytes).unwrap();
        let manifest = cache.pack_file(&path, context.clone(), 16_384).unwrap();
        files.push(CellClosureFileV1 {
            path: name.into(),
            role,
            manifest: manifest.id(),
            payload_sha256: manifest.payload_sha256(),
            payload_bytes: manifest.size(),
            dependencies: if index == 1 { vec![0, 2] } else { vec![] },
        });
        objects.push(CellRetentionContractV1 {
            operation: [index as u8 + 51; 32],
            funding_operation: [index as u8 + 61; 32],
            manifest,
            retain_from_height: 0,
            retain_until_height: 30,
            maximum_repair_bytes: 8192,
            successor: None,
        });
    }
    objects.sort_by_key(|object| object.manifest.id());
    let closure = CellReleaseClosureV1::new(context, 1, [11; 32], vec![1], files).unwrap();
    let root = CellModelReleaseRootV1::new(closure, vec![]).unwrap();
    let duty = CellReleaseRetentionContractV2 {
        operation: [31; 32],
        funding_operation: [41; 32],
        responsible_owner: [71; 32],
        failure_domain: [81; 32],
        replica_index: 0,
        required_replicas: 3,
        retain_from_height: 1,
        retain_until_height: 10,
        repair_deadline_height: 9,
        root,
        tensor_model: None,
        objects,
    };
    (cache, duty)
}

fn next_duty(first: &CellReleaseRetentionContractV2) -> CellReleaseRetentionContractV2 {
    let closure = first.root.closure();
    let next = CellReleaseClosureV1::new(
        closure.release().context().clone(),
        2,
        closure.loader_profile(),
        closure.roots().to_vec(),
        closure.files().to_vec(),
    )
    .unwrap();
    CellReleaseRetentionContractV2 {
        operation: [32; 32],
        funding_operation: [42; 32],
        retain_until_height: 20,
        repair_deadline_height: 19,
        root: CellModelReleaseRootV1::new(next, vec![first.root.id()]).unwrap(),
        ..first.clone()
    }
}

fn tensor_plan(root: &CellModelReleaseRootV1, name: &str) -> CellTensorModelManifestV1 {
    CellTensorModelManifestV1::new(
        root.clone(),
        CellTensorContractV1::new(
            root.id(),
            vec![CellTensorFileV1 {
                file_index: 0,
                tensors: vec![CellTensorSpecV1 {
                    name: name.into(),
                    dtype: CellTensorDTypeV1::F32,
                    shape: vec![1],
                }],
            }],
        )
        .unwrap(),
    )
    .unwrap()
}

fn tensor_fixture(
    directory: &Path,
    header_dtype: &str,
) -> (CellStoreV1, CellReleaseRetentionContractV2) {
    let (source, mut duty) = fixture(directory);
    let header = format!(
        "{{\"weight\":{{\"dtype\":\"{header_dtype}\",\"shape\":[8192],\"data_offsets\":[0,32768]}}}}"
    );
    let mut payload = (header.len() as u64).to_le_bytes().to_vec();
    payload.extend(header.as_bytes());
    payload.extend((0..8192_u32).flat_map(|value| (value as f32).to_le_bytes()));
    let base_path = directory.join("base.bin");
    fs::write(&base_path, &payload).unwrap();
    let closure = duty.root.closure();
    let context = closure.release().context().clone();
    let manifest = source
        .pack_file(&base_path, context.clone(), 16_384)
        .unwrap();
    let mut files = closure.files().to_vec();
    let original_base = files[0].manifest;
    files[0].manifest = manifest.id();
    files[0].payload_sha256 = manifest.payload_sha256();
    files[0].payload_bytes = manifest.size();
    for object in &mut duty.objects {
        if object.manifest.id() == original_base {
            object.manifest = manifest.clone();
            object.maximum_repair_bytes = manifest.size();
        }
    }
    duty.objects.sort_by_key(|object| object.manifest.id());
    duty.root = CellModelReleaseRootV1::new(
        CellReleaseClosureV1::new(
            context,
            1,
            closure.loader_profile(),
            closure.roots().to_vec(),
            files,
        )
        .unwrap(),
        vec![],
    )
    .unwrap();
    let plan = CellTensorModelManifestV1::new(
        duty.root.clone(),
        CellTensorContractV1::new(
            duty.root.id(),
            vec![CellTensorFileV1 {
                file_index: 0,
                tensors: vec![CellTensorSpecV1 {
                    name: "weight".into(),
                    dtype: CellTensorDTypeV1::F32,
                    shape: vec![8192],
                }],
            }],
        )
        .unwrap(),
    )
    .unwrap();
    (source, duty.with_tensor_model(plan).unwrap())
}

fn revalidate_recovered_tensor_plan(
    target: &CellStoreV1,
    recovered: &CellTensorModelManifestV1,
    original_pin: CellDigestV1,
    expected: &CellLoaderContextV1,
    output: &Path,
) -> CellResultV1<crate::cell::CellTensorModelFetchReportV1> {
    fetch_tensor_model_to_file(
        target,
        recovered,
        (original_pin, expected),
        &[],
        CellReleaseFetchLimitsV1 {
            peer: CellPeerLimitsV1 {
                request_timeout: Duration::from_millis(100),
                overall_timeout: Duration::from_secs(10),
                max_cell_bytes: 65_536,
                parallelism: 1,
                max_connections: 1,
                max_response_bytes: 0,
            },
            release: CellReleaseLimitsV1 {
                max_payload_bytes: 65_536,
                max_chunks: 16,
                deadline: deadline(),
            },
        },
        output,
    )
}

fn tensor_loader(root: &CellModelReleaseRootV1) -> CellLoaderContextV1 {
    let closure = root.closure();
    CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: 1,
        loader_profile: closure.loader_profile(),
        required_roles: vec![
            CellFileRoleV1::Base,
            CellFileRoleV1::Router,
            CellFileRoleV1::Tokenizer,
        ],
        max_payload_bytes: 65_536,
        max_chunks: 16,
    }
}

fn damage_first_object(directory: &Path) {
    let mut file = fs::OpenOptions::new()
        .write(true)
        .open(directory.join("objects/payload.arena"))
        .unwrap();
    file.seek(SeekFrom::Start(0)).unwrap();
    file.write_all(&[0xff]).unwrap();
    file.sync_all().unwrap();
}

#[test]
fn lost_release_ack_reconciles_all_targets_without_any_source_or_cache() {
    let directory = tempfile::tempdir().unwrap();
    let (source, duty) = fixture(directory.path());
    let path = directory.path().join("archive");
    let cfg = config(12_288);
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    store.reserve_release(duty.clone(), deadline()).unwrap();
    // Actual members finish, but the process never seals the release ACK.
    for object in &duty.objects {
        store
            .retention
            .acknowledge(object.operation, &source, deadline())
            .unwrap();
    }
    assert_eq!(
        required_row(&store.catalog, &cfg, duty.operation)
            .unwrap()
            .status,
        0
    );
    let before = fs::read(path.join("objects/payload.arena")).unwrap();
    drop(store);
    drop(source);
    fs::remove_file(directory.path().join("cache.sqlite")).unwrap();
    for name in ["base.bin", "router.bin", "tokenizer.json"] {
        fs::remove_file(directory.path().join(name)).unwrap();
    }
    let mut store = CellReleaseRetentionStoreV2::open(&path, cfg).unwrap();
    assert_eq!(store.contract(duty.operation, deadline()).unwrap(), duty);
    let readback = store
        .reconcile_release(duty.operation, deadline(), &mut || Ok(()))
        .unwrap();
    assert!(readback.acknowledged);
    assert!(readback
        .objects
        .iter()
        .all(|object| object.repair_bytes_committed == 0));
    assert_eq!(
        fs::read(path.join("objects/payload.arena")).unwrap(),
        before
    );
}

#[test]
fn complete_closure_is_physically_retained_and_rehydrates_original_cache_after_reopen() {
    let directory = tempfile::tempdir().unwrap();
    let (source, duty) = fixture(directory.path());
    let path = directory.path().join("archive");
    let cfg = config(12_288);
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    let pending = store.reserve_release(duty.clone(), deadline()).unwrap();
    assert!(!pending.acknowledged);
    assert_eq!(pending.objects.len(), 3);
    let acknowledged = store
        .acknowledge_release(duty.operation, &source, deadline())
        .unwrap();
    assert!(acknowledged.acknowledged);
    assert!(acknowledged
        .objects
        .iter()
        .all(|object| object.acknowledged));
    assert_eq!(acknowledged.release_root, duty.root.id());
    drop(store);
    drop(source);
    fs::remove_file(directory.path().join("cache.sqlite")).unwrap();
    for name in ["base.bin", "router.bin", "tokenizer.json"] {
        fs::remove_file(directory.path().join(name)).unwrap();
    }
    let target = cache(directory.path(), "target.sqlite");
    let mut store = CellReleaseRetentionStoreV2::open(&path, cfg).unwrap();
    let actual = store
        .populate_cache(duty.operation, &target, deadline())
        .unwrap();
    assert_eq!(actual, acknowledged);
    for object in &duty.objects {
        target
            .verify_complete_until(&object.manifest, deadline())
            .unwrap();
    }
}

#[test]
fn shared_objects_survive_one_history_retirement_and_expiry_requires_explicit_root_retirement() {
    let directory = tempfile::tempdir().unwrap();
    let (source, first) = fixture(directory.path());
    let second = next_duty(&first);
    let path = directory.path().join("archive");
    let cfg = config(12_288);
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    store.reserve_release(first.clone(), deadline()).unwrap();
    let original = store
        .acknowledge_release(first.operation, &source, deadline())
        .unwrap();
    store.reserve_release(second.clone(), deadline()).unwrap();
    let shared = store
        .acknowledge_release(second.operation, &source, deadline())
        .unwrap();
    assert_eq!(
        original.objects, shared.objects,
        "shared manifest duties must not allocate or copy twice"
    );
    assert!(store
        .retire_release(first.operation, 9, deadline())
        .is_err());
    store
        .retire_release(first.operation, 10, deadline())
        .unwrap();
    for object in &first.objects {
        assert!(matches!(
            store.retire_object(object.operation, 1000, None, deadline()),
            Err(CellErrorV1::Invalid(
                "archive object reachable from live duty"
            ))
        ));
    }
    drop(store);
    let mut store = CellReleaseRetentionStoreV2::open(&path, cfg).unwrap();
    // Expiry and reopen do not automatically erase the second root.
    assert!(store
        .retire_object(first.objects[0].operation, 1000, None, deadline())
        .is_err());
    store.verify_release(second.operation, deadline()).unwrap();
    store
        .retire_release(second.operation, 20, deadline())
        .unwrap();
    assert!(store
        .retire_object(first.objects[0].operation, 29, None, deadline())
        .is_err());
    for object in &first.objects {
        assert!(
            store
                .retire_object(object.operation, 30, None, deadline())
                .unwrap()
                .retired
        );
    }
    assert!(
        store.reserve_release(first, deadline()).is_err(),
        "retired history cannot be resurrected"
    );
}

#[test]
fn collected_content_can_be_retained_under_new_funded_operations_without_rewinding_history() {
    let directory = tempfile::tempdir().unwrap();
    let (source, first) = fixture(directory.path());
    let path = directory.path().join("archive");
    let cfg = config(12_288);
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    store.reserve_release(first.clone(), deadline()).unwrap();
    store
        .acknowledge_release(first.operation, &source, deadline())
        .unwrap();
    store
        .retire_release(first.operation, 30, deadline())
        .unwrap();
    for object in &first.objects {
        store
            .retire_object(object.operation, 30, None, deadline())
            .unwrap();
    }
    let mut next = next_duty(&first);
    next.retain_from_height = 31;
    next.retain_until_height = 40;
    next.repair_deadline_height = 39;
    for object in &mut next.objects {
        object.operation[0] += 100;
        object.funding_operation[0] += 100;
        object.retain_from_height = 31;
        object.retain_until_height = 40;
    }
    store.reserve_release(next.clone(), deadline()).unwrap();
    store
        .acknowledge_release(next.operation, &source, deadline())
        .unwrap();
    assert_eq!(
        required_row(&store.catalog, &cfg, first.operation)
            .unwrap()
            .status,
        2
    );
    drop(store);
    let mut store = CellReleaseRetentionStoreV2::open(&path, cfg).unwrap();
    store.verify_release(next.operation, deadline()).unwrap();
    assert!(store.reserve_release(first, deadline()).is_err());
}

#[test]
fn partial_physical_reservation_keeps_complete_pending_root_across_restart() {
    let directory = tempfile::tempdir().unwrap();
    let (source, duty) = fixture(directory.path());
    let path = directory.path().join("archive");
    let cfg = config(12_288);
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    // A legal existing first member plus real physical-writer contention.
    // The public release call must persist its complete intent, then fail its
    // bounded physical reservation instead of manufacturing an ACK or retry.
    store
        .retention
        .reserve_until(duty.objects[0].clone(), deadline())
        .unwrap();
    let foreign = Connection::open(path.join("objects/retention.sqlite")).unwrap();
    foreign.execute_batch("BEGIN IMMEDIATE").unwrap();
    let started = Instant::now();
    let result = store.reserve_release(duty.clone(), started + Duration::from_millis(100));
    let elapsed = started.elapsed();
    foreign.execute_batch("ROLLBACK").unwrap();
    drop(foreign);
    let error = result.unwrap_err();
    assert!(
        matches!(
            &error,
            CellErrorV1::Sql(error)
                if matches!(
                    error.sqlite_error_code(),
                    Some(rusqlite::ErrorCode::DatabaseBusy | rusqlite::ErrorCode::DatabaseLocked)
                )
        ),
        "{error:?}"
    );
    assert!(
        elapsed < Duration::from_millis(600),
        "{elapsed:?}: {error:?}"
    );
    let row = required_row(&store.catalog, &cfg, duty.operation).unwrap();
    assert_eq!(row.status, 0);
    assert_eq!(row.contract.objects.len(), 3);
    let first = physical_rows(&path);
    assert_eq!(first.len(), 1);
    drop(store);
    let mut store = CellReleaseRetentionStoreV2::open(&path, cfg).unwrap();
    assert!(matches!(
        store.retire_release(duty.operation, 1000, deadline()),
        Err(CellErrorV1::Invalid("archive pending duty"))
    ));
    for object in &duty.objects {
        assert!(matches!(
            store.retire_object(object.operation, 1000, None, deadline()),
            Err(CellErrorV1::Invalid(
                "archive object reachable from live duty"
            ))
        ));
    }
    assert_eq!(store.contract(duty.operation, deadline()).unwrap(), duty);
    let resumed = store.reserve_release(duty.clone(), deadline()).unwrap();
    assert!(!resumed.acknowledged);
    assert_eq!(resumed.objects.len(), 3);
    let rows = physical_rows(&path);
    assert_eq!(rows.len(), 3);
    assert!(rows.contains(&first[0]));
    assert!(
        store
            .acknowledge_release(duty.operation, &source, deadline())
            .unwrap()
            .acknowledged
    );
    store
        .retire_release(duty.operation, 10, deadline())
        .unwrap();
    for object in &duty.objects {
        assert!(
            store
                .retire_object(object.operation, 30, None, deadline())
                .unwrap()
                .retired
        );
    }
}

#[test]
fn impossible_new_release_capacity_refuses_before_catalog_or_physical_reservation() {
    for cause in ["alignment", "record-count"] {
        let directory = tempfile::tempdir().unwrap();
        let (_, duty) = fixture(directory.path());
        let path = directory.path().join("archive");
        // Preserve the original 8192-byte counterexample: three short members
        // need 3 * 4096 physical bytes even though their raw total fits.
        let mut cfg = config(if cause == "alignment" { 8192 } else { 12_288 });
        if cause == "record-count" {
            cfg.retention.maximum_obligations = 2;
        }
        duty.validate(&cfg).unwrap(); // Existing wire/history validity is unchanged.
        let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
        let error = store.reserve_release(duty.clone(), deadline()).unwrap_err();
        let expected = if cause == "alignment" {
            "retention reservation set capacity"
        } else {
            "archive physical record capacity"
        };
        assert!(matches!(error, CellErrorV1::Invalid(message) if message == expected));
        assert!(read_row(&store.catalog, &cfg, duty.operation)
            .unwrap()
            .is_none());
        assert!(physical_rows(&path).is_empty());
        drop(store);
        let store = CellReleaseRetentionStoreV2::open(&path, cfg).unwrap();
        assert!(store.contract(duty.operation, deadline()).is_err());
        assert!(physical_rows(&path).is_empty());
    }
}

#[test]
fn old_impossible_pending_intent_remains_readable_and_protected_without_migration() {
    let directory = tempfile::tempdir().unwrap();
    let (_, duty) = fixture(directory.path());
    let path = directory.path().join("archive");
    let cfg = config(8192);
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    // Exact prior-version durable state: complete intent plus two allocated
    // members, before the third reservation failed. Admission must not turn
    // existing wire/history into an unknown namespace or discard its roots.
    write_catalog_until(&mut store.catalog, deadline(), |tx| {
        write_row(
            tx,
            &DutyRow {
                contract: duty.clone(),
                status: 0,
            },
            true,
        )
    })
    .unwrap();
    for object in &duty.objects[..2] {
        store
            .retention
            .reserve_until(object.clone(), deadline())
            .unwrap();
    }
    let before = physical_rows(&path);
    drop(store);
    let mut store = CellReleaseRetentionStoreV2::open(&path, cfg.clone()).unwrap();
    assert_eq!(store.contract(duty.operation, deadline()).unwrap(), duty);
    assert!(matches!(
        store.reserve_release(duty.clone(), deadline()),
        Err(CellErrorV1::Invalid("retention capacity exhausted"))
    ));
    assert_eq!(physical_rows(&path), before);
    assert_eq!(
        required_row(&store.catalog, &cfg, duty.operation)
            .unwrap()
            .status,
        0
    );
    assert!(matches!(
        store.retire_release(duty.operation, 1000, deadline()),
        Err(CellErrorV1::Invalid("archive pending duty"))
    ));
    for object in &duty.objects {
        assert!(matches!(
            store.retire_object(object.operation, 1000, None, deadline()),
            Err(CellErrorV1::Invalid(
                "archive object reachable from live duty"
            ))
        ));
    }
}

#[test]
fn terminal_physical_history_cannot_create_an_unfulfillable_new_root() {
    for cause in ["retired-operation", "funding-alias", "history-capacity"] {
        let directory = tempfile::tempdir().unwrap();
        let (source, first) = fixture(directory.path());
        let path = directory.path().join("archive");
        let mut cfg = config(12_288);
        if cause == "history-capacity" {
            cfg.retention.maximum_obligations = 5;
        }
        let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
        store.reserve_release(first.clone(), deadline()).unwrap();
        store
            .acknowledge_release(first.operation, &source, deadline())
            .unwrap();
        store
            .retire_release(first.operation, 30, deadline())
            .unwrap();
        for object in &first.objects {
            store
                .retire_object(object.operation, 30, None, deadline())
                .unwrap();
        }
        let before = physical_rows(&path);
        let mut next = next_duty(&first);
        if cause != "retired-operation" {
            next.retain_from_height = 31;
            next.retain_until_height = 40;
            next.repair_deadline_height = 39;
            for object in &mut next.objects {
                object.operation[0] += 100;
                if cause == "history-capacity" {
                    object.funding_operation[0] += 100;
                }
                object.retain_from_height = 31;
                object.retain_until_height = 40;
            }
        }
        next.validate(&cfg).unwrap();
        let expected = match cause {
            "retired-operation" => "retention retired reservation",
            "funding-alias" => "archive object funding alias",
            "history-capacity" => "archive physical record capacity",
            _ => unreachable!(),
        };
        assert!(matches!(
            store.reserve_release(next.clone(), deadline()),
            Err(CellErrorV1::Invalid(message)) if message == expected
        ));
        assert!(read_row(&store.catalog, &cfg, next.operation)
            .unwrap()
            .is_none());
        assert_eq!(physical_rows(&path), before);
        assert_eq!(store.contract(first.operation, deadline()).unwrap(), first);
        drop(store);
        let store = CellReleaseRetentionStoreV2::open(&path, cfg.clone()).unwrap();
        assert!(read_row(&store.catalog, &cfg, next.operation)
            .unwrap()
            .is_none());
        assert_eq!(physical_rows(&path), before);
    }
}

#[test]
fn unmaterialized_pending_members_keep_their_funding_and_future_history_capacity() {
    for cause in ["funding-alias", "history-capacity"] {
        let directory = tempfile::tempdir().unwrap();
        let (_, first) = fixture(directory.path());
        let path = directory.path().join("archive");
        let mut cfg = config(12_288);
        if cause == "history-capacity" {
            cfg.retention.maximum_obligations = 5;
        }
        let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
        write_catalog_until(&mut store.catalog, deadline(), |tx| {
            write_row(
                tx,
                &DutyRow {
                    contract: first.clone(),
                    status: 0,
                },
                true,
            )
        })
        .unwrap();
        assert!(physical_rows(&path).is_empty());
        let mut next = next_duty(&first);
        // Distinct manifests avoid the independent active-content alias gate;
        // these objects compete only for immutable physical row/funding terms.
        let context = next.root.closure().release().context().clone();
        let mut files = next.root.closure().files().to_vec();
        for (index, object) in next.objects.iter_mut().enumerate() {
            let original = object.manifest.id();
            let bytes = vec![100 + index as u8; object.manifest.size() as usize];
            object.manifest = CellManifestV1::new(
                context.clone(),
                bytes.len() as u64,
                Sha256::digest(&bytes).into(),
                16_384,
                vec![crate::cell::CellChunkV1 {
                    size: bytes.len() as u32,
                    sha256: Sha256::digest(&bytes).into(),
                }],
            )
            .unwrap();
            let file = files
                .iter_mut()
                .find(|file| file.manifest == original)
                .unwrap();
            file.manifest = object.manifest.id();
            file.payload_sha256 = object.manifest.payload_sha256();
            object.operation[0] += 100;
            if cause == "history-capacity" {
                object.funding_operation[0] += 100;
            }
        }
        next.objects.sort_by_key(|object| object.manifest.id());
        next.root = CellModelReleaseRootV1::new(
            CellReleaseClosureV1::new(context, 2, [11; 32], vec![1], files).unwrap(),
            vec![first.root.id()],
        )
        .unwrap();
        next.validate(&cfg).unwrap();
        let expected = if cause == "funding-alias" {
            "archive object funding alias"
        } else {
            "archive physical record capacity"
        };
        assert!(matches!(
            store.reserve_release(next.clone(), deadline()),
            Err(CellErrorV1::Invalid(message)) if message == expected
        ));
        assert!(read_row(&store.catalog, &cfg, next.operation)
            .unwrap()
            .is_none());
        assert!(physical_rows(&path).is_empty());
        assert_eq!(store.contract(first.operation, deadline()).unwrap(), first);
        // The previously promised root still completes under its exact identity.
        store.reserve_release(first.clone(), deadline()).unwrap();
        assert_eq!(physical_rows(&path).len(), 3);
    }
}

#[test]
fn lost_initial_copy_keeps_cost_and_requires_distinct_repair_before_release_ack() {
    let directory = tempfile::tempdir().unwrap();
    let (source, duty) = fixture(directory.path());
    let empty = cache(directory.path(), "empty.sqlite");
    let path = directory.path().join("archive");
    let cfg = config(12_288);
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    store.reserve_release(duty.clone(), deadline()).unwrap();
    assert!(store
        .acknowledge_release(duty.operation, &empty, deadline())
        .is_err());
    assert!(store
        .acknowledge_release(duty.operation, &source, deadline())
        .is_err());
    drop(store);
    let mut store = CellReleaseRetentionStoreV2::open(&path, cfg).unwrap();
    assert!(store.verify_release(duty.operation, deadline()).is_err());
    let object = &duty.objects[0];
    let repaired = store
        .repair_member(
            duty.operation,
            object.operation,
            [101; 32],
            5,
            &source,
            deadline(),
            &mut || Ok(()),
        )
        .unwrap();
    assert_eq!(
        repaired.initial_copy_bytes_committed,
        object.manifest.size()
    );
    assert_eq!(repaired.repair_bytes_committed, object.manifest.size());
    let ack = store
        .acknowledge_release(duty.operation, &source, deadline())
        .unwrap();
    assert!(ack.acknowledged);
    assert_eq!(
        store
            .repair_member(
                duty.operation,
                object.operation,
                [101; 32],
                5,
                &source,
                deadline(),
                &mut || Ok(())
            )
            .unwrap(),
        repaired
    );
}

#[test]
fn lost_repair_ack_blocks_root_and_physical_gc_until_target_only_reconciliation() {
    let directory = tempfile::tempdir().unwrap();
    let (source, duty) = fixture(directory.path());
    let path = directory.path().join("archive");
    let cfg = config(12_288);
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    store.reserve_release(duty.clone(), deadline()).unwrap();
    store
        .acknowledge_release(duty.operation, &source, deadline())
        .unwrap();
    damage_first_object(&path);
    let object = &duty.objects[0];
    let repair = [101; 32];
    let completed = store
        .repair_member(
            duty.operation,
            object.operation,
            repair,
            5,
            &source,
            deadline(),
            &mut || Ok(()),
        )
        .unwrap();
    // Deterministic crash boundary: payload is fsynced; the exact original
    // repair still has its durable full charge but no completion ACK.
    let mut checksum = Sha256::new();
    checksum.update(b"trnm.cell-retention-repair.v1\0");
    checksum.update(repair);
    checksum.update(object.operation);
    checksum.update(object.manifest.size().to_be_bytes());
    checksum.update([0]);
    Connection::open(path.join("objects/retention.sqlite"))
        .unwrap()
        .execute(
            "UPDATE repairs SET complete=0,checksum=?1 WHERE operation=?2",
            params![checksum.finalize().to_vec(), repair.as_slice()],
        )
        .unwrap();
    let before = fs::read(path.join("objects/payload.arena")).unwrap();
    drop(store);
    drop(source);
    fs::remove_file(directory.path().join("cache.sqlite")).unwrap();
    let mut store = CellReleaseRetentionStoreV2::open(&path, cfg.clone()).unwrap();
    // Availability is real, but the unknown effect must still protect both
    // release reachability and the underlying physical slot.
    store.verify_release(duty.operation, deadline()).unwrap();
    assert!(matches!(
        store.retire_release(duty.operation, 30, deadline()),
        Err(CellErrorV1::Invalid("retention unsettled repair"))
    ));
    assert_eq!(
        required_row(&store.catalog, &cfg, duty.operation)
            .unwrap()
            .status,
        1
    );
    assert!(matches!(
        store
            .retention
            .retire(object.operation, 30, None, deadline()),
        Err(CellErrorV1::Invalid("retention unsettled repair"))
    ));
    assert!(store
        .retire_object(object.operation, 30, None, deadline())
        .is_err());
    let reconciled = store
        .reconcile_repair_member(
            duty.operation,
            object.operation,
            repair,
            deadline(),
            &mut || Ok(()),
        )
        .unwrap();
    assert_eq!(reconciled, completed);
    assert_eq!(
        fs::read(path.join("objects/payload.arena")).unwrap(),
        before
    );
    store
        .retire_release(duty.operation, 30, deadline())
        .unwrap();
    for object in &duty.objects {
        assert!(
            store
                .retire_object(object.operation, 30, None, deadline())
                .unwrap()
                .retired
        );
    }
}

#[test]
fn corruption_invalidates_fresh_readback_and_missed_repair_deadline_never_reclaims_duty() {
    let directory = tempfile::tempdir().unwrap();
    let (source, duty) = fixture(directory.path());
    let path = directory.path().join("archive");
    let mut store = CellReleaseRetentionStoreV2::create(&path, config(12_288)).unwrap();
    store.reserve_release(duty.clone(), deadline()).unwrap();
    store
        .acknowledge_release(duty.operation, &source, deadline())
        .unwrap();
    damage_first_object(&path);
    assert!(store.verify_release(duty.operation, deadline()).is_err());
    assert!(matches!(
        store.repair_member(
            duty.operation,
            duty.objects[0].operation,
            [101; 32],
            10,
            &source,
            deadline(),
            &mut || Ok(())
        ),
        Err(CellErrorV1::Invalid("archive repair height deadline"))
    ));
    assert!(store
        .retire_release(duty.operation, 30, deadline())
        .is_err());
    assert!(store
        .retire_object(duty.objects[0].operation, 30, None, deadline())
        .is_err());
}

#[test]
fn contract_identity_freezes_owner_domain_replica_funding_repair_and_root() {
    let directory = tempfile::tempdir().unwrap();
    let (_, duty) = fixture(directory.path());
    let cfg = config(12_288);
    let original = duty.commitment(&cfg).unwrap();
    let mut changed = Vec::new();
    let mut v = duty.clone();
    v.responsible_owner[0] ^= 1;
    changed.push(v);
    let mut v = duty.clone();
    v.failure_domain[0] ^= 1;
    changed.push(v);
    let mut v = duty.clone();
    v.replica_index = 1;
    changed.push(v);
    let mut v = duty.clone();
    v.required_replicas = 4;
    changed.push(v);
    let mut v = duty.clone();
    v.funding_operation[0] ^= 1;
    changed.push(v);
    let mut v = duty.clone();
    v.repair_deadline_height -= 1;
    changed.push(v);
    let mut v = duty.clone();
    v.root = next_duty(&duty).root;
    changed.push(v);
    let mut store =
        CellReleaseRetentionStoreV2::create(&directory.path().join("archive"), cfg.clone())
            .unwrap();
    store.reserve_release(duty, deadline()).unwrap();
    for value in changed {
        assert_ne!(value.commitment(&cfg).unwrap(), original);
        assert!(matches!(
            store.reserve_release(value, deadline()),
            Err(CellErrorV1::Invalid("archive operation contract changed"))
        ));
    }
}

#[test]
fn missing_dependency_wrong_terms_or_shared_operation_alias_refuse_before_new_root_intent() {
    let directory = tempfile::tempdir().unwrap();
    let (_, first) = fixture(directory.path());
    let cfg = config(16_384);
    let mut store =
        CellReleaseRetentionStoreV2::create(&directory.path().join("archive"), cfg.clone())
            .unwrap();
    store.reserve_release(first.clone(), deadline()).unwrap();
    let next = next_duty(&first);
    let mut missing = next.clone();
    missing.objects.pop();
    let mut short = next.clone();
    short.objects[0].retain_until_height = 19;
    let mut alias = next.clone();
    alias.objects[0].operation = [100; 32];
    let mut changed = next.clone();
    changed.objects[0].maximum_repair_bytes += 1;
    for duty in [missing, short, alias, changed] {
        assert!(store.reserve_release(duty, deadline()).is_err());
        assert!(read_row(&store.catalog, &cfg, next.operation)
            .unwrap()
            .is_none());
    }
}

#[test]
fn forged_status_cannot_make_reachable_objects_collectible() {
    let directory = tempfile::tempdir().unwrap();
    let (source, duty) = fixture(directory.path());
    let path = directory.path().join("archive");
    let cfg = config(12_288);
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    store.reserve_release(duty.clone(), deadline()).unwrap();
    store
        .acknowledge_release(duty.operation, &source, deadline())
        .unwrap();
    store
        .catalog
        .execute(
            "UPDATE release_duties SET status=2 WHERE operation=?1",
            [duty.operation.as_slice()],
        )
        .unwrap();
    assert!(store
        .retire_object(duty.objects[0].operation, 1000, None, deadline())
        .is_err());
    drop(store);
    assert!(CellReleaseRetentionStoreV2::open(&path, cfg).is_err());
}

#[test]
fn unknown_schema_or_missing_catalog_never_opens_as_empty_archive() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("archive");
    let cfg = config(12_288);
    let store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    store
        .catalog
        .execute_batch(
            "CREATE TRIGGER sqliteX_hidden_gc AFTER UPDATE ON release_duties BEGIN SELECT 1; END;",
        )
        .unwrap();
    drop(store);
    assert!(CellReleaseRetentionStoreV2::open(&path, cfg.clone()).is_err());
    fs::remove_file(path.join("archive.sqlite")).unwrap();
    assert!(CellReleaseRetentionStoreV2::open(&path, cfg).is_err());
    assert!(!path.join("archive.sqlite").exists());
}

#[test]
fn retired_root_history_still_consumes_capacity_and_cannot_rebind_object_identity() {
    let directory = tempfile::tempdir().unwrap();
    let (source, first) = fixture(directory.path());
    let mut cfg = config(12_288);
    cfg.maximum_releases = 1;
    let mut store =
        CellReleaseRetentionStoreV2::create(&directory.path().join("archive"), cfg).unwrap();
    store.reserve_release(first.clone(), deadline()).unwrap();
    store
        .acknowledge_release(first.operation, &source, deadline())
        .unwrap();
    store
        .retire_release(first.operation, 10, deadline())
        .unwrap();
    assert!(matches!(
        store.reserve_release(next_duty(&first), deadline()),
        Err(CellErrorV1::Invalid("archive root capacity"))
    ));
    assert!(store
        .retire_object([255; 32], 1000, None, deadline())
        .is_err());
}

#[test]
fn codec_rejects_truncation_trailing_data_oversize_and_invalid_replica_before_side_effects() {
    let directory = tempfile::tempdir().unwrap();
    let (_, duty) = fixture(directory.path());
    let cfg = config(12_288);
    let wire = duty.encode();
    assert_eq!(
        CellReleaseRetentionContractV2::decode(&wire, &cfg).unwrap(),
        duty
    );
    for length in [0, 3, 4, 132, wire.len() - 1] {
        assert!(CellReleaseRetentionContractV2::decode(&wire[..length], &cfg).is_err());
    }
    let mut extra = wire;
    extra.push(0);
    assert!(CellReleaseRetentionContractV2::decode(&extra, &cfg).is_err());
    assert!(CellReleaseRetentionContractV2::decode(
        &vec![0; MAX_CELL_ARCHIVE_CONTRACT_BYTES_V2 + 1],
        &cfg
    )
    .is_err());
    let mut invalid = duty;
    invalid.replica_index = invalid.required_replicas;
    assert!(invalid.validate(&cfg).is_err());
}

#[test]
fn absolute_deadline_and_original_physical_exclusive_owner_are_preserved() {
    let directory = tempfile::tempdir().unwrap();
    let (_, duty) = fixture(directory.path());
    let path = directory.path().join("archive");
    let cfg = config(12_288);
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    assert!(CellReleaseRetentionStoreV2::open(&path, cfg.clone()).is_err());
    let elapsed = Instant::now() - Duration::from_secs(1);
    assert!(store.reserve_release(duty.clone(), elapsed).is_err());
    assert!(read_row(&store.catalog, &cfg, duty.operation)
        .unwrap()
        .is_none());
    store.reserve_release(duty.clone(), deadline()).unwrap();
    assert!(store.retire_release(duty.operation, 1000, elapsed).is_err());
    assert_eq!(
        required_row(&store.catalog, &cfg, duty.operation)
            .unwrap()
            .status,
        0
    );
}

#[test]
fn tca2_refuses_archived_tca1_wire_and_database_without_migration() {
    let directory = tempfile::tempdir().unwrap();
    let (_, duty) = fixture(directory.path());
    let cfg = config(12_288);
    let mut old_wire = duty.encode();
    old_wire[..4].copy_from_slice(b"TCA1");
    assert!(matches!(
        CellReleaseRetentionContractV2::decode(&old_wire, &cfg),
        Err(CellErrorV1::Invalid("archive contract version"))
    ));
    let path = directory.path().join("archive");
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    store.reserve_release(duty.clone(), deadline()).unwrap();
    store
        .catalog
        .pragma_update(None, "application_id", 0x5443_4131_i64)
        .unwrap();
    store
        .catalog
        .pragma_update(None, "user_version", 1)
        .unwrap();
    drop(store);
    assert!(matches!(
        CellReleaseRetentionStoreV2::open(&path, cfg),
        Err(CellErrorV1::Invalid("archive namespace"))
    ));
    let catalog = Connection::open(path.join("archive.sqlite")).unwrap();
    assert_eq!(
        catalog
            .pragma_query_value(None, "application_id", |row| row.get::<_, i64>(0))
            .unwrap(),
        0x5443_4131
    );
    assert_eq!(
        catalog
            .query_row("SELECT count(*) FROM release_duties", [], |row| row
                .get::<_, u64>(0))
            .unwrap(),
        1
    );
}

fn physical_rows(path: &Path) -> Vec<(Vec<u8>, u8, u64, u64)> {
    let connection = Connection::open(path.join("objects/retention.sqlite")).unwrap();
    let mut statement = connection
        .prepare("SELECT operation,status,initial_bytes,repair_bytes FROM obligations ORDER BY operation")
        .unwrap();
    statement
        .query_map([], |row| {
            Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?))
        })
        .unwrap()
        .collect::<Result<_, _>>()
        .unwrap()
}

#[test]
fn all_catalog_writer_waits_keep_the_original_deadline_and_preserve_roots() {
    // Actual contention at each persistent catalog mutation and physical GC.
    for phase in 0..4 {
        let directory = tempfile::tempdir().unwrap();
        let (source, duty) = fixture(directory.path());
        let path = directory.path().join("archive");
        let cfg = config(12_288);
        let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
        if phase > 0 {
            store.reserve_release(duty.clone(), deadline()).unwrap();
            for object in &duty.objects {
                store
                    .retention
                    .acknowledge(object.operation, &source, deadline())
                    .unwrap();
            }
        }
        if phase > 1 {
            store
                .acknowledge_release(duty.operation, &source, deadline())
                .unwrap();
        }
        if phase == 3 {
            store
                .retire_release(duty.operation, 30, deadline())
                .unwrap();
        }
        let before_root = read_row(&store.catalog, &cfg, duty.operation)
            .unwrap()
            .map(|row| (row.contract, row.status));
        let before_physical = physical_rows(&path);
        let before_bytes = fs::read(path.join("objects/payload.arena")).unwrap();
        let original_busy: u64 = store
            .catalog
            .pragma_query_value(None, "busy_timeout", |row| row.get(0))
            .unwrap();
        let mut writer = Connection::open(path.join("archive.sqlite")).unwrap();
        let held = writer
            .transaction_with_behavior(rusqlite::TransactionBehavior::Immediate)
            .unwrap();
        let operation = duty.operation;
        let (store, result, finished_while_locked) = std::thread::scope(|scope| {
            let (done, complete) = std::sync::mpsc::channel();
            let worker = scope.spawn(move || {
                let start = Instant::now();
                let end = start + Duration::from_millis(100);
                let result = match phase {
                    0 => store.reserve_release(duty, end).map(|_| ()),
                    1 => store.acknowledge_release(operation, &source, end).map(|_| ()),
                    2 => store.retire_release(operation, 30, end),
                    3 => store.retire_object(duty.objects[0].operation, 30, None, end).map(|_| ()),
                    _ => unreachable!(),
                };
                eprintln!("TCA2_WRITER_DEADLINE phase={phase} original_budget_ms=100 elapsed_ns={} result={result:?}", start.elapsed().as_nanos());
                let _ = done.send(());
                (store, result)
            });
            let finished = complete.recv_timeout(Duration::from_millis(600)).is_ok();
            held.rollback().unwrap();
            let (store, result) = worker.join().unwrap();
            (store, result, finished)
        });
        assert!(
            finished_while_locked && result.is_err(),
            "phase {phase} reset its deadline: finished={finished_while_locked} result={result:?}"
        );
        assert_eq!(
            read_row(&store.catalog, &cfg, operation)
                .unwrap()
                .map(|row| (row.contract, row.status)),
            before_root
        );
        assert_eq!(physical_rows(&path), before_physical);
        assert_eq!(
            fs::read(path.join("objects/payload.arena")).unwrap(),
            before_bytes
        );
        assert_eq!(
            store
                .catalog
                .pragma_query_value(None, "busy_timeout", |row| row.get::<_, u64>(0))
                .unwrap(),
            original_busy
        );
        drop(store);
        let reopened = CellReleaseRetentionStoreV2::open(&path, cfg).unwrap();
        drop(reopened);
    }
}

#[test]
fn physical_reservation_contention_keeps_a_complete_pending_root_without_late_slots() {
    let directory = tempfile::tempdir().unwrap();
    let (source, duty) = fixture(directory.path());
    let path = directory.path().join("archive");
    let cfg = config(12_288);
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    let mut writer = Connection::open(path.join("objects/retention.sqlite")).unwrap();
    let held = writer
        .transaction_with_behavior(rusqlite::TransactionBehavior::Immediate)
        .unwrap();
    let requested = duty.clone();
    let (store, result, finished_while_locked) = std::thread::scope(|scope| {
        let (done, complete) = std::sync::mpsc::channel();
        let worker = scope.spawn(move || {
            let start = Instant::now();
            let result = store.reserve_release(requested, start + Duration::from_millis(100));
            eprintln!("TCA2_PHYSICAL_RESERVATION_DEADLINE original_budget_ms=100 elapsed_ns={} result={result:?}", start.elapsed().as_nanos());
            let _ = done.send(());
            (store, result)
        });
        let finished = complete.recv_timeout(Duration::from_millis(600)).is_ok();
        held.rollback().unwrap();
        let (store, result) = worker.join().unwrap();
        (store, result, finished)
    });
    assert!(finished_while_locked && result.is_err());
    let pending = required_row(&store.catalog, &cfg, duty.operation).unwrap();
    assert_eq!(pending.contract, duty);
    assert_eq!(pending.status, 0);
    assert!(physical_rows(&path).is_empty());
    drop(store);
    let mut store = CellReleaseRetentionStoreV2::open(&path, cfg).unwrap();
    store.reserve_release(duty.clone(), deadline()).unwrap();
    assert!(
        store
            .acknowledge_release(duty.operation, &source, deadline())
            .unwrap()
            .acknowledged
    );
}

#[test]
fn two_versions_share_base_and_tokenizer_while_only_the_retired_router_is_collectible() {
    let directory = tempfile::tempdir().unwrap();
    let (source, first) = fixture(directory.path());
    let closure = first.root.closure();
    let old_router = closure.files()[1].manifest;
    let input = directory.path().join("router-v2.bin");
    fs::write(&input, vec![0x5a; 233]).unwrap();
    let manifest = source
        .pack_file(&input, closure.release().context().clone(), 16_384)
        .unwrap();
    let mut files = closure.files().to_vec();
    files[1].manifest = manifest.id();
    files[1].payload_sha256 = manifest.payload_sha256();
    files[1].payload_bytes = manifest.size();
    let mut second = next_duty(&first);
    second.root = CellModelReleaseRootV1::new(
        CellReleaseClosureV1::new(
            closure.release().context().clone(),
            2,
            closure.loader_profile(),
            vec![1],
            files,
        )
        .unwrap(),
        vec![first.root.id()],
    )
    .unwrap();
    second
        .objects
        .retain(|object| object.manifest.id() != old_router);
    second.objects.push(CellRetentionContractV1 {
        operation: [55; 32],
        funding_operation: [65; 32],
        manifest,
        retain_from_height: 0,
        retain_until_height: 30,
        maximum_repair_bytes: 8192,
        successor: None,
    });
    second.objects.sort_by_key(|object| object.manifest.id());
    let path = directory.path().join("archive");
    let cfg = config(16_384);
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    store.reserve_release(first.clone(), deadline()).unwrap();
    store
        .acknowledge_release(first.operation, &source, deadline())
        .unwrap();
    store.reserve_release(second.clone(), deadline()).unwrap();
    store
        .acknowledge_release(second.operation, &source, deadline())
        .unwrap();
    assert_eq!(
        physical_rows(&path).len(),
        4,
        "shared base and tokenizer copied twice"
    );
    store
        .retire_release(first.operation, 10, deadline())
        .unwrap();
    for object in &first.objects {
        let result = store.retire_object(object.operation, 30, None, deadline());
        if object.manifest.id() == old_router {
            assert!(result.unwrap().retired);
        } else {
            assert!(matches!(
                result,
                Err(CellErrorV1::Invalid(
                    "archive object reachable from live duty"
                ))
            ));
        }
    }
    drop(store);
    drop(source);
    fs::remove_file(directory.path().join("cache.sqlite")).unwrap();
    let target = cache(directory.path(), "restored.sqlite");
    let mut store = CellReleaseRetentionStoreV2::open(&path, cfg).unwrap();
    store
        .populate_cache(second.operation, &target, deadline())
        .unwrap();
    for object in &second.objects {
        target.verify_complete(&object.manifest).unwrap();
    }
}

#[test]
fn tensor_plan_is_bound_to_exact_root_wire_commitment_and_persisted_identity() {
    let directory = tempfile::tempdir().unwrap();
    let (_, opaque) = fixture(directory.path());
    let cfg = config(12_288);
    assert!(opaque.tensor_model().is_none());
    assert_eq!(
        CellReleaseRetentionContractV2::decode(&opaque.encode(), &cfg).unwrap(),
        opaque
    );
    let plan = tensor_plan(&opaque.root, "weight");
    let duty = opaque.clone().with_tensor_model(plan.clone()).unwrap();
    assert_eq!(duty.tensor_model(), Some(&plan));
    assert_eq!(
        CellReleaseRetentionContractV2::decode(&duty.encode(), &cfg).unwrap(),
        duty
    );
    assert_ne!(
        duty.commitment(&cfg).unwrap(),
        opaque.commitment(&cfg).unwrap()
    );

    let other_root = next_duty(&opaque).root;
    let wrong_plan = tensor_plan(&other_root, "weight");
    assert!(matches!(
        opaque.clone().with_tensor_model(wrong_plan.clone()),
        Err(CellErrorV1::Invalid("archive tensor model root"))
    ));
    // Public terms may be assembled directly, so reserve, commitment and decode
    // must independently reject a self-consistent TMA1 for a different TMR1.
    let mut wrong = opaque.clone();
    wrong.tensor_model = Some(wrong_plan);
    assert!(wrong.validate(&cfg).is_err());
    assert!(wrong.commitment(&cfg).is_err());
    assert!(matches!(
        CellReleaseRetentionContractV2::decode(&wrong.encode(), &cfg),
        Err(CellErrorV1::Invalid("archive tensor model root"))
    ));
    let mut changed = duty.clone();
    changed.tensor_model = Some(tensor_plan(&duty.root, "other_weight"));
    assert_ne!(
        changed.commitment(&cfg).unwrap(),
        duty.commitment(&cfg).unwrap()
    );
    let path = directory.path().join("archive");
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    assert!(store.reserve_release(wrong, deadline()).is_err());
    assert!(read_row(&store.catalog, &cfg, duty.operation)
        .unwrap()
        .is_none());
    store.reserve_release(duty.clone(), deadline()).unwrap();
    for replacement in [opaque, changed.clone()] {
        assert!(matches!(
            store.reserve_release(replacement, deadline()),
            Err(CellErrorV1::Invalid("archive operation contract changed"))
        ));
        assert_eq!(store.contract(duty.operation, deadline()).unwrap(), duty);
    }

    let wire = duty.encode();
    let tag_offset = 4 + 4 * 32 + 2 * 2 + 3 * 8 + 4 + duty.root.encode().len();
    assert_eq!(wire[tag_offset], 1);
    let mut unknown_tag = wire.clone();
    unknown_tag[tag_offset] = 2;
    assert!(matches!(
        CellReleaseRetentionContractV2::decode(&unknown_tag, &cfg),
        Err(CellErrorV1::Invalid("archive tensor model encoding"))
    ));
    for end in [
        tag_offset,
        tag_offset + 1,
        tag_offset + 4,
        tag_offset + 5 + plan.encode().len() - 1,
    ] {
        assert!(CellReleaseRetentionContractV2::decode(&wire[..end], &cfg).is_err());
    }
    // A valid alternate plan cannot reuse the prior row checksum after restart.
    store
        .catalog
        .execute(
            "UPDATE release_duties SET wire=?1 WHERE operation=?2",
            params![changed.encode(), duty.operation.as_slice()],
        )
        .unwrap();
    drop(store);
    assert!(matches!(
        CellReleaseRetentionStoreV2::open(&path, cfg),
        Err(CellErrorV1::Invalid("archive row integrity"))
    ));
}

#[test]
fn tensor_plan_cold_recovery_rehydrates_exact_tma_and_revalidates_without_sources() {
    let directory = tempfile::tempdir().unwrap();
    let (source, duty) = tensor_fixture(directory.path(), "F32");
    let cfg = config(65_536);
    let path = directory.path().join("archive");
    let original_wire = duty.tensor_model().unwrap().encode();
    let original_pin = duty.tensor_model().unwrap().id();
    let expected = tensor_loader(&duty.root);
    let operation = duty.operation;
    fs::write(directory.path().join("owner.tma1"), &original_wire).unwrap();
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    store.reserve_release(duty.clone(), deadline()).unwrap();
    let acknowledged = store
        .acknowledge_release(operation, &source, deadline())
        .unwrap();
    assert!(acknowledged.acknowledged);
    drop(store);
    drop(source);
    drop(duty);
    for name in [
        "cache.sqlite",
        "base.bin",
        "router.bin",
        "tokenizer.json",
        "owner.tma1",
    ] {
        fs::remove_file(directory.path().join(name)).unwrap();
    }

    let target = cache(directory.path(), "recovered.sqlite");
    let mut store = CellReleaseRetentionStoreV2::open(&path, cfg).unwrap();
    let recovered = store.contract(operation, deadline()).unwrap();
    let plan = recovered.tensor_model().unwrap();
    assert_eq!(plan.encode(), original_wire);
    assert_eq!(plan.id(), original_pin);
    assert_eq!(plan.root(), &recovered.root);
    assert_eq!(
        store
            .populate_cache(operation, &target, deadline())
            .unwrap(),
        acknowledged
    );
    let output = directory.path().join("revalidated.tma1");
    let report =
        revalidate_recovered_tensor_plan(&target, plan, original_pin, &expected, &output).unwrap();
    assert_eq!(report.manifest_id, original_pin);
    assert_eq!(report.tensor_files, 1);
    assert_eq!(report.release.cells, 3);
    assert_eq!(report.release.downloaded_bytes, 0);
    assert_eq!(report.release.connection_attempts, 0);
    assert_eq!(report.release.received_response_bytes, 0);
    assert_eq!(fs::read(output).unwrap(), original_wire);
}

#[test]
fn physical_ack_and_recovered_tensor_plan_do_not_admit_hash_correct_invalid_dtype() {
    let directory = tempfile::tempdir().unwrap();
    let (source, duty) = tensor_fixture(directory.path(), "I32");
    let cfg = config(65_536);
    let path = directory.path().join("archive");
    let pin = duty.tensor_model().unwrap().id();
    let expected = tensor_loader(&duty.root);
    let operation = duty.operation;
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    store.reserve_release(duty.clone(), deadline()).unwrap();
    // The bytes match every content address and fulfill the physical copy duty.
    assert!(
        store
            .acknowledge_release(operation, &source, deadline())
            .unwrap()
            .acknowledged
    );
    drop(store);
    drop(source);
    drop(duty);
    for name in ["cache.sqlite", "base.bin", "router.bin", "tokenizer.json"] {
        fs::remove_file(directory.path().join(name)).unwrap();
    }
    let target = cache(directory.path(), "recovered.sqlite");
    let mut store = CellReleaseRetentionStoreV2::open(&path, cfg).unwrap();
    let recovered = store.contract(operation, deadline()).unwrap();
    store
        .populate_cache(operation, &target, deadline())
        .unwrap();
    let output = directory.path().join("forbidden.tma1");
    let result = revalidate_recovered_tensor_plan(
        &target,
        recovered.tensor_model().unwrap(),
        pin,
        &expected,
        &output,
    );
    assert!(matches!(
        result,
        Err(CellErrorV1::Invalid("tensor roster metadata"))
    ));
    assert!(!output.exists());
}

#[test]
fn batched_physical_reservations_reuse_a_prior_member_and_match_single_commits() {
    let directory = tempfile::tempdir().unwrap();
    let (source, duty) = fixture(directory.path());
    let cfg = config(12_288);
    let run = |batched: bool| {
        let path = directory
            .path()
            .join(if batched { "group" } else { "single" });
        let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
        let first = store
            .retention
            .reserve_until(duty.objects[0].clone(), deadline())
            .unwrap();
        let pending = if batched {
            store.reserve_release_batched(duty.clone(), deadline())
        } else {
            store.reserve_release(duty.clone(), deadline())
        }
        .unwrap();
        assert_eq!(pending.objects[0], first);
        assert!(!pending.acknowledged);
        assert!(pending
            .objects
            .iter()
            .all(|x| x.initial_copy_bytes_committed == 0
                && x.repair_bytes_committed == 0
                && !x.acknowledged
                && !x.retired));
        let before = physical_rows(&path);
        assert_eq!(before.len(), 3);
        drop(store);
        let mut store = CellReleaseRetentionStoreV2::open(&path, cfg.clone()).unwrap();
        assert_eq!(
            store
                .reserve_release_batched(duty.clone(), deadline())
                .unwrap(),
            pending
        );
        assert_eq!(physical_rows(&path), before);
        let ack = store
            .acknowledge_release(duty.operation, &source, deadline())
            .unwrap();
        assert!(ack.acknowledged);
        assert!(ack.objects.iter().all(|x| x.acknowledged
            && x.initial_copy_bytes_committed == x.payload_bytes
            && x.repair_bytes_committed == 0));
        let after = physical_rows(&path);
        let arena = fs::read(path.join("objects/payload.arena")).unwrap();
        drop(store);
        let mut store = CellReleaseRetentionStoreV2::open(&path, cfg.clone()).unwrap();
        assert_eq!(
            store.verify_release(duty.operation, deadline()).unwrap(),
            ack
        );
        assert_eq!(
            store
                .reserve_release_batched(duty.clone(), deadline())
                .unwrap(),
            ack
        );
        assert_eq!(physical_rows(&path), after);
        (pending, ack, before, after, arena)
    };
    assert_eq!(run(false), run(true));
}

#[test]
fn batched_physical_reservations_keep_eight_and_roll_back_an_incomplete_tail() {
    let directory = tempfile::tempdir().unwrap();
    let (source, first) = fixture(directory.path());
    let cfg = config(10 * 4096);
    let path = directory.path().join("archive");
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    store.reserve_release(first.clone(), deadline()).unwrap();
    store
        .acknowledge_release(first.operation, &source, deadline())
        .unwrap();
    store
        .retire_release(first.operation, 30, deadline())
        .unwrap();
    // A retired root can still have occupied physical bytes. Leave one of the
    // ten slots occupied and admit a complete new ten-object catalog intent.
    for old in &first.objects[..2] {
        store
            .retire_object(old.operation, 30, None, deadline())
            .unwrap();
    }
    let mut next = next_duty(&first);
    next.retain_from_height = 31;
    next.retain_until_height = 40;
    next.repair_deadline_height = 39;
    let context = first.root.closure().release().context().clone();
    let mut files = first.root.closure().files().to_vec();
    for i in 3_u8..10 {
        let name = format!("weights-{i}.bin");
        let input = directory.path().join(&name);
        fs::write(&input, [i; 17]).unwrap();
        let manifest = source.pack_file(&input, context.clone(), 16_384).unwrap();
        files[1].dependencies.push(u16::from(i));
        files.push(CellClosureFileV1 {
            path: name,
            role: CellFileRoleV1::Adapter,
            manifest: manifest.id(),
            payload_sha256: manifest.payload_sha256(),
            payload_bytes: manifest.size(),
            dependencies: vec![],
        });
        next.objects.push(CellRetentionContractV1 {
            manifest,
            ..first.objects[0].clone()
        });
    }
    next.root = CellModelReleaseRootV1::new(
        CellReleaseClosureV1::new(
            context,
            2,
            first.root.closure().loader_profile(),
            vec![1],
            files,
        )
        .unwrap(),
        vec![first.root.id()],
    )
    .unwrap();
    next.objects.sort_by_key(|object| object.manifest.id());
    for (i, object) in next.objects.iter_mut().enumerate() {
        object.operation = [151 + i as u8; 32];
        object.funding_operation = [171 + i as u8; 32];
        object.retain_from_height = 31;
        object.retain_until_height = 40;
    }
    next.validate(&cfg).unwrap();
    assert!(matches!(
        store.reserve_release_batched(next.clone(), deadline()),
        Err(CellErrorV1::Invalid("retention capacity exhausted"))
    ));
    let rows = physical_rows(&path);
    assert_eq!(rows.len(), first.objects.len() + 8);
    for (index, object) in next.objects.iter().enumerate() {
        assert_eq!(
            rows.contains(&(object.operation.to_vec(), 0, 0, 0)),
            index < 8
        );
    }
    drop(store);
    let mut store = CellReleaseRetentionStoreV2::open(&path, cfg.clone()).unwrap();
    assert_eq!(store.contract(next.operation, deadline()).unwrap(), next);
    assert_eq!(
        required_row(&store.catalog, &cfg, next.operation)
            .unwrap()
            .status,
        0
    );
    assert_eq!(physical_rows(&path), rows);
    assert!(matches!(
        store.retire_object(next.objects[0].operation, 50, None, deadline()),
        Err(CellErrorV1::Invalid(
            "archive object reachable from live duty"
        ))
    ));
    store
        .retire_object(first.objects[2].operation, 31, None, deadline())
        .unwrap();
    let pending = store
        .reserve_release_batched(next.clone(), deadline())
        .unwrap();
    assert_eq!(pending.objects.len(), 10);
    assert!(!pending.acknowledged);
    assert_eq!(physical_rows(&path).len(), first.objects.len() + 10);
    assert_eq!(
        store.reserve_release(next.clone(), deadline()).unwrap(),
        pending
    );
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
struct DutyLookups {
    transactional: usize,
    outside: usize,
    hits: usize,
}

thread_local! {
    static DUTY_LOOKUPS: std::cell::Cell<Option<DutyLookups>> = const { std::cell::Cell::new(None) };
}

pub(super) fn observe_duty_lookup(autocommit: bool, present: bool) {
    if let Some(mut counts) = DUTY_LOOKUPS.get() {
        counts.transactional += usize::from(!autocommit);
        counts.outside += usize::from(autocommit);
        counts.hits += usize::from(present);
        DUTY_LOOKUPS.set(Some(counts));
    }
}

#[test]
fn reservation_reuses_only_the_current_catalog_audit() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("archive");
    let (source, first) = fixture(directory.path());
    let second = next_duty(&first);
    let cfg = config(12_288);
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    // Only read_row point lookups are counted. The independent raw-wire
    // readback in write_row and physical storage accesses are separate.
    let reserve = |store: &mut CellReleaseRetentionStoreV2,
                   duty: &CellReleaseRetentionContractV2,
                   batched: bool,
                   expected: DutyLookups,
                   inserts: u64| {
        let before = store.catalog.total_changes();
        DUTY_LOOKUPS.set(Some(DutyLookups::default()));
        let result = if batched {
            store.reserve_release_batched(duty.clone(), deadline())
        } else {
            store.reserve_release(duty.clone(), deadline())
        };
        let observed = DUTY_LOOKUPS.take().unwrap();
        let readback = result.unwrap();
        assert_eq!(observed, expected);
        assert_eq!(store.catalog.total_changes() - before, inserts);
        assert_eq!(readback.operation, duty.operation);
        assert_eq!(readback.contract_commitment, duty.commitment(&cfg).unwrap());
        readback
    };

    // Both self.check calls still audit every row. After the second one
    // the operation must also get its own post-commit read.
    let initial = reserve(
        &mut store,
        &first,
        false,
        DutyLookups {
            transactional: 1,
            outside: 2,
            hits: 3,
        },
        1,
    );
    assert!(!initial.acknowledged);
    let original = physical_rows(&path);
    assert_eq!(original.len(), 3);
    drop(store);
    let mut store = CellReleaseRetentionStoreV2::open(&path, cfg.clone()).unwrap();
    let pending = reserve(
        &mut store,
        &first,
        true,
        DutyLookups {
            transactional: 2,
            outside: 3,
            hits: 5,
        },
        0,
    );
    assert_eq!(pending, initial);
    assert_eq!(physical_rows(&path), original);

    // The second operation shares the first one's objects. Keep the
    // additional per-history terms check for new reservations.
    let added = reserve(
        &mut store,
        &second,
        false,
        DutyLookups {
            transactional: 4,
            outside: 4,
            hits: 8,
        },
        1,
    );
    assert!(!added.acknowledged);
    assert_eq!(physical_rows(&path), original);
    let ack = store
        .acknowledge_release(first.operation, &source, deadline())
        .unwrap();
    assert!(ack.acknowledged);
    drop(store);
    let mut store = CellReleaseRetentionStoreV2::open(&path, cfg.clone()).unwrap();
    let before = physical_rows(&path);
    let confirmed = reserve(
        &mut store,
        &first,
        true,
        DutyLookups {
            transactional: 4,
            outside: 5,
            hits: 9,
        },
        0,
    );
    assert_eq!(confirmed, ack);
    assert_eq!(physical_rows(&path), before);
    assert_eq!(
        store.verify_release(first.operation, deadline()).unwrap(),
        ack
    );
}

thread_local! {
    // Only this test's catalog writer can consume the one-shot observation.
    static LATE_CATALOG_COMMIT: std::cell::Cell<Option<Instant>> = const { std::cell::Cell::new(None) };
}

pub(super) fn observe_catalog_commit(deadline: Instant, now: Instant) -> Instant {
    if LATE_CATALOG_COMMIT.get() == Some(deadline) {
        LATE_CATALOG_COMMIT.set(None);
        now.max(deadline + Duration::from_nanos(1))
    } else {
        now
    }
}

#[test]
#[ignore = "requires reaching the real catalog COMMIT within the original 100 ms budget"]
fn late_catalog_commit_reopens_pending_intent_without_reserving_or_charging_again() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("archive");
    let (source, duty) = fixture(directory.path());
    let cfg = config(12_288);
    // Keep the caller's immutable identity and terms independently of the files.
    let expected = duty.commitment(&cfg).unwrap();
    let first = &duty.objects[0];
    let mut store = CellReleaseRetentionStoreV2::create(&path, cfg.clone()).unwrap();
    store
        .retention
        .reserve_until(first.clone(), deadline())
        .unwrap();
    let rows = physical_rows(&path);
    assert_eq!(rows, vec![(first.operation.to_vec(), 0, 0, 0)]);
    let arena = path.join("objects/payload.arena");
    let contents = fs::read(&arena).unwrap();
    let before = store.catalog.total_changes();

    // Only the first observation after a real successful COMMIT is late.
    // All earlier checks still use the caller's original 100 ms budget.
    let end = Instant::now() + Duration::from_millis(100);
    LATE_CATALOG_COMMIT.set(Some(end));
    let stopped = store.reserve_release(duty.clone(), end);
    assert_eq!(LATE_CATALOG_COMMIT.take(), None);
    assert!(matches!(
        stopped,
        Err(CellErrorV1::Invalid("archive operation deadline"))
    ));
    assert_eq!(store.catalog.total_changes() - before, 1);
    drop(store);
    drop(source);

    // A separately admitted read uses the original terms. No reserve, ACK,
    // reconciliation or repair call is part of this new request.
    let reopened = CellReleaseRetentionStoreV2::open(&path, cfg.clone()).unwrap();
    reopened
        .catalog
        .pragma_update(None, "query_only", true)
        .unwrap();
    let observer = Connection::open_with_flags(
        path.join("objects/retention.sqlite"),
        OpenFlags::SQLITE_OPEN_READ_ONLY | OpenFlags::SQLITE_OPEN_NOFOLLOW,
    )
    .unwrap();
    let version = || {
        observer
            .pragma_query_value(None, "data_version", |r| r.get::<_, i64>(0))
            .unwrap()
    };
    let prior = version();
    let fresh = Instant::now() + Duration::from_millis(100);
    let actual = reopened.contract(duty.operation, fresh).unwrap();
    assert_eq!(reopened.contract_commitment(&actual).unwrap(), expected);
    assert_eq!(actual, duty);
    assert_eq!(actual.objects.len(), 3);
    assert_eq!(
        reopened.object_contract(first.operation, fresh).unwrap(),
        *first
    );
    // The public contract read exposes terms only. Inspect the validated row
    // separately to distinguish pending from acknowledged or retired.
    let row = required_row(&reopened.catalog, &cfg, duty.operation).unwrap();
    assert_eq!(row.contract, duty);
    assert_eq!(row.status, 0);
    assert_eq!(
        audit(&reopened.catalog, &cfg, fresh).unwrap(),
        [duty.operation]
    );
    assert_eq!(reopened.catalog.total_changes(), 0);
    assert_eq!(version(), prior);
    assert_eq!(physical_rows(&path), rows);
    let repairs: u64 = observer
        .query_row("SELECT count(*) FROM repairs", [], |r| r.get(0))
        .unwrap();
    assert_eq!(repairs, 0);
    assert_eq!(fs::read(arena).unwrap(), contents);
}
