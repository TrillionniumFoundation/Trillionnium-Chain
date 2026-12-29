use super::*;
use crate::cell::{CellCacheConfigV4, CellCacheUsageV2};
use std::time::Duration;

type Material = (CellDigestV1, Vec<u8>, Vec<u8>);

fn deadline() -> Instant {
    Instant::now() + Duration::from_secs(10)
}

fn config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 64 * 1024 * 1024,
        max_logical_bytes: 48 * 1024 * 1024,
        max_chunk_rows: 64,
        max_manifest_rows: 64,
    }
}

fn material(byte: u8, size: usize) -> Material {
    let bytes = vec![byte; size];
    let digest = Sha256::digest(&bytes).into();
    let manifest = CellManifestV1::new(
        CellContextV1 {
            family: "manifest-chunk-batch".into(),
            base: [1; 32],
            parent: [2; 32],
            tokenizer: [3; 32],
            layout: [4; 32],
            runtime: [5; 32],
        },
        bytes.len() as u64,
        digest,
        MAX_CHUNK_BYTES,
        vec![CellChunkV1 {
            size: bytes.len() as u32,
            sha256: digest,
        }],
    )
    .unwrap();
    (manifest.id(), manifest.encode(), bytes)
}

fn references(materials: &[Material]) -> Vec<(CellDigestV1, &[u8], &[u8])> {
    materials
        .iter()
        .map(|(pinned, wire, bytes)| (*pinned, wire.as_slice(), bytes.as_slice()))
        .collect()
}

fn usage(materials: &[Material]) -> CellCacheUsageV2 {
    CellCacheUsageV2 {
        logical_bytes: materials
            .iter()
            .map(|(_, wire, bytes)| (wire.len() + bytes.len() + 64) as u64)
            .sum(),
        chunk_rows: materials.len() as u64,
        manifest_rows: materials.len() as u64,
    }
}

fn assert_present(cache: &CellStoreV1, materials: &[Material]) {
    for (pinned, wire, bytes) in materials {
        let manifest = CellManifestV1::decode(wire).unwrap();
        assert_eq!(cache.manifest(*pinned).unwrap(), Some(manifest.clone()));
        assert_eq!(
            cache.chunk(manifest.chunks()[0].sha256).unwrap(),
            Some(bytes.clone())
        );
        cache.verify_complete(&manifest).unwrap();
    }
}

fn assert_limits(path: &Path, config: CellCacheConfigV4) {
    assert!(fs::metadata(path).unwrap().len() <= config.max_database_bytes);
    for (suffix, limit) in [
        ("-wal", config.max_wal_bytes().unwrap()),
        ("-shm", config.max_shm_bytes().unwrap()),
    ] {
        let actual = fs::metadata(crate::cell::cache_wal::sidecar(path, suffix))
            .map_or(0, |metadata| metadata.len());
        assert!(actual <= limit);
    }
}

#[test]
fn single_chunk_batch_bad_last_payload_or_manifest_pin_keeps_no_prefix() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("bad-last.sqlite");
    let cache = CellStoreV1::open(&path, config()).unwrap();
    let before = cache.cache_usage().unwrap();
    let original: Vec<_> = (1..=6).map(|byte| material(byte, 1024)).collect();
    for mode in 0..4 {
        let mut changed = original.clone();
        match mode {
            0 => changed[5].2[0] ^= 1,
            1 => changed[5].0[0] ^= 1,
            2 => {
                let old = CellManifestV1::decode(&changed[5].1).unwrap();
                let malformed = CellManifestV1::new(
                    old.context().clone(),
                    old.size(),
                    [99; 32],
                    old.chunk_bytes(),
                    old.chunks().to_vec(),
                )
                .unwrap();
                changed[5].0 = malformed.id();
                changed[5].1 = malformed.encode();
            }
            _ => {
                let (_, wire, bytes) = material(6, 16_384);
                let one = CellManifestV1::decode(&wire).unwrap();
                let multiple = CellManifestV1::new(
                    one.context().clone(),
                    32_768,
                    one.payload_sha256(),
                    16_384,
                    vec![one.chunks()[0].clone(); 2],
                )
                .unwrap();
                changed[5] = (multiple.id(), multiple.encode(), bytes);
            }
        }
        assert!(cache
            .put_single_chunk_manifests_with_deadline(&references(&changed), deadline())
            .is_err());
        assert_eq!(cache.cache_usage().unwrap(), before);
        for (pinned, wire, _) in &original {
            let manifest = CellManifestV1::decode(wire).unwrap();
            assert!(cache.manifest(*pinned).unwrap().is_none());
            assert!(cache.chunk(manifest.chunks()[0].sha256).unwrap().is_none());
        }
        assert_limits(&path, config());
    }
}

#[test]
fn single_chunk_batch_each_logical_quota_rolls_back_pairs_and_original_retry_is_idempotent() {
    let materials: Vec<_> = (1..=6).map(|byte| material(byte, 1024)).collect();
    let refs = references(&materials);
    for bound in 0..3 {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("quota.sqlite");
        let mut finite = config();
        match bound {
            0 => finite.max_chunk_rows = 5,
            1 => finite.max_manifest_rows = 5,
            _ => finite.max_logical_bytes = usage(&materials).logical_bytes - 1,
        }
        let cache = CellStoreV1::open(&path, finite).unwrap();
        let before = cache.cache_usage().unwrap();
        assert!(matches!(
            cache.put_single_chunk_manifests_with_deadline(&refs, deadline()),
            Err(CellErrorV1::CacheQuotaExceeded)
        ));
        assert_eq!(cache.cache_usage().unwrap(), before);
        assert_limits(&path, finite);
        drop(cache);
        let cache = CellStoreV1::open(&path, finite).unwrap();
        assert_eq!(cache.cache_usage().unwrap(), before);
        for _ in 0..2 {
            cache
                .put_single_chunk_manifests_with_deadline(&refs[..5], deadline())
                .unwrap();
            assert_eq!(cache.cache_usage().unwrap(), usage(&materials[..5]));
        }
        assert_limits(&path, finite);
        drop(cache);
        let cache = CellStoreV1::open_read_only(&path).unwrap();
        assert_present(&cache, &materials[..5]);
        let absent = CellManifestV1::decode(&materials[5].1).unwrap();
        assert!(cache.manifest(materials[5].0).unwrap().is_none());
        assert!(cache.chunk(absent.chunks()[0].sha256).unwrap().is_none());
    }
}

#[test]
fn single_chunk_batch_real_sqlite_full_rolls_back_pairs_and_preserves_cold_prefix() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("physical-full.sqlite");
    let finite = CellCacheConfigV4 {
        max_database_bytes: 262_144,
        ..config()
    };
    let cache = CellStoreV1::open(&path, finite).unwrap();
    let baseline = [material(20, 16_384)];
    cache
        .put_single_chunk_manifests_with_deadline(&references(&baseline), deadline())
        .unwrap();
    let before = cache.cache_usage().unwrap();
    let materials: Vec<_> = (1..=6).map(|byte| material(byte, 65_536)).collect();
    let attempted = usage(&materials);
    assert!(before.logical_bytes + attempted.logical_bytes < finite.max_logical_bytes);
    assert!(before.chunk_rows + attempted.chunk_rows < finite.max_chunk_rows);
    assert!(before.manifest_rows + attempted.manifest_rows < finite.max_manifest_rows);
    assert!(
        materials
            .iter()
            .map(|(_, _, bytes)| bytes.len() as u64)
            .sum::<u64>()
            > finite.max_database_bytes
    );
    match cache.put_single_chunk_manifests_with_deadline(&references(&materials), deadline()) {
        Err(CellErrorV1::Sql(rusqlite::Error::SqliteFailure(error, message))) => {
            eprintln!("actual SQLite error: {error:?} {message:?}");
            assert_eq!(error.code, rusqlite::ErrorCode::DiskFull);
            assert_eq!(error.extended_code, 13);
        }
        other => panic!("expected native SQLITE_FULL, got {other:?}"),
    }
    assert_eq!(cache.cache_usage().unwrap(), before);
    assert_present(&cache, &baseline);
    assert_limits(&path, finite);
    drop(cache);
    for read_only in [true, false] {
        let reopened = if read_only {
            CellStoreV1::open_read_only(&path).unwrap()
        } else {
            CellStoreV1::open(&path, finite).unwrap()
        };
        assert_eq!(reopened.cache_usage().unwrap(), before);
        assert_present(&reopened, &baseline);
        for (pinned, wire, _) in &materials {
            let manifest = CellManifestV1::decode(wire).unwrap();
            assert!(reopened.manifest(*pinned).unwrap().is_none());
            assert!(reopened
                .chunk(manifest.chunks()[0].sha256)
                .unwrap()
                .is_none());
        }
        let pages: u64 = reopened
            .connection
            .pragma_query_value(None, "page_count", |row| row.get(0))
            .unwrap();
        let page_size: u64 = reopened
            .connection
            .pragma_query_value(None, "page_size", |row| row.get(0))
            .unwrap();
        assert_eq!(page_size, 4096);
        assert!(pages.checked_mul(page_size).unwrap() <= finite.max_database_bytes);
        assert_limits(&path, finite);
    }
    // A supported smaller retry keeps the same physical limit. It cannot
    // reset that limit by opening a fresh writer, or charge a duplicate twice.
    let cache = CellStoreV1::open(&path, finite).unwrap();
    let expected = [baseline[0].clone(), materials[0].clone()];
    for _ in 0..2 {
        cache
            .put_single_chunk_manifests_with_deadline(&references(&materials[..1]), deadline())
            .unwrap();
        assert_eq!(cache.cache_usage().unwrap(), usage(&expected));
    }
    assert_limits(&path, finite);
    drop(cache);
    let reopened = CellStoreV1::open_read_only(&path).unwrap();
    assert_eq!(reopened.cache_usage().unwrap(), usage(&expected));
    assert_present(&reopened, &expected);
}

#[test]
fn single_chunk_batch_held_reader_refuses_whole_batch_then_cold_retry_preserves_bytes() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("reader.sqlite");
    let cache = CellStoreV1::open(&path, config()).unwrap();
    let first = [material(20, 1024)];
    cache
        .put_single_chunk_manifests_with_deadline(&references(&first), deadline())
        .unwrap();
    let before = cache.cache_usage().unwrap();
    let reader = Connection::open_with_flags(&path, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    reader.execute_batch("BEGIN").unwrap();
    let count: u64 = reader
        .query_row("SELECT count(*) FROM cell_chunks_v1", [], |row| row.get(0))
        .unwrap();
    assert_eq!(count, 1);
    let wal = crate::cell::cache_wal::sidecar(&path, "-wal");
    let wal_before = fs::metadata(&wal).unwrap().len();
    let materials: Vec<_> = (1..=6).map(|byte| material(byte, 1024)).collect();
    let refs = references(&materials);
    for _ in 0..2 {
        assert!(matches!(
            cache.put_single_chunk_manifests_with_deadline(&refs, deadline()),
            Err(CellErrorV1::CacheWriterBusy)
        ));
        assert_eq!(cache.cache_usage().unwrap(), before);
        assert_eq!(fs::metadata(&wal).unwrap().len(), wal_before);
        assert_limits(&path, config());
    }
    reader.execute_batch("ROLLBACK").unwrap();
    drop(reader);
    for _ in 0..2 {
        cache
            .put_single_chunk_manifests_with_deadline(&refs, deadline())
            .unwrap();
    }
    let all: Vec<_> = first.into_iter().chain(materials).collect();
    assert_eq!(cache.cache_usage().unwrap(), usage(&all));
    assert_limits(&path, config());
    drop(cache);
    let cache = CellStoreV1::open_read_only(&path).unwrap();
    assert_present(&cache, &all);
}

#[test]
fn single_chunk_batch_expired_empty_and_input_bounds_do_not_write() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("bounds.sqlite");
    let cache = CellStoreV1::open(&path, config()).unwrap();
    let before = cache.cache_usage().unwrap();
    let small = [material(1, 1024)];
    let refs = references(&small);
    assert!(cache
        .put_single_chunk_manifests_with_deadline(&refs, Instant::now() - Duration::from_millis(1),)
        .is_err());
    assert!(cache
        .put_single_chunk_manifests_with_deadline(&[], deadline())
        .is_err());
    assert!(cache
        .put_single_chunk_manifests_with_deadline(&[refs[0]; 9], deadline())
        .is_err());
    // Eight maximum-size payload references fit the old payload-only ceiling,
    // but their manifest wires exceed the new combined 32 MiB input bound.
    let large = [material(2, MAX_CHUNK_BYTES as usize)];
    let large_refs = references(&large);
    assert!(cache
        .put_single_chunk_manifests_with_deadline(&[large_refs[0]; 8], deadline())
        .is_err());
    assert_eq!(cache.cache_usage().unwrap(), before);
    assert_limits(&path, config());
}

fn pack_context() -> CellContextV1 {
    CellManifestV1::decode(&material(1, 1).1)
        .unwrap()
        .context()
        .clone()
}

#[test]
fn batched_pack_matches_original_manifest_and_cold_bytes() {
    let dir = tempfile::tempdir().unwrap();
    let input = dir.path().join("input.bin");
    let original = CellStoreV1::open(&dir.path().join("original.sqlite"), config()).unwrap();
    let path = dir.path().join("group.sqlite");
    let max = MAX_CHUNK_BYTES as usize;
    for (size, width) in [
        (1, 16_384),
        (16_384, 16_384),
        (8 * 16_384, 16_384),
        (8 * 16_384 + 32, 16_384),
        (17 * 16_384 + 7, 16_384),
        (max, MAX_CHUNK_BYTES),
        (max + 1, MAX_CHUNK_BYTES),
        (max + 7, MAX_CHUNK_BYTES / 4),
    ] {
        let mut data = vec![0x53; size];
        for (i, group) in data.chunks_mut(width as usize).enumerate() {
            group[0] = (i % 5) as u8;
        }
        fs::write(&input, &data).unwrap();
        let expected = original.pack_file(&input, pack_context(), width).unwrap();
        let cache = CellStoreV1::open(&path, config()).unwrap();
        let actual = cache
            .pack_file_batched(&input, pack_context(), width)
            .unwrap();
        assert_eq!(actual.encode(), expected.encode());
        let before = cache.cache_usage().unwrap();
        assert_eq!(before, original.cache_usage().unwrap());
        assert_eq!(
            cache
                .pack_file_batched(&input, pack_context(), width)
                .unwrap(),
            actual
        );
        assert_eq!(cache.cache_usage().unwrap(), before);
        drop(cache);
        let cold = CellStoreV1::open(&path, config()).unwrap();
        assert_eq!(cold.manifest(actual.id()).unwrap(), Some(expected));
        cold.verify_complete(&actual).unwrap();
        let output = dir.path().join(format!("out-{size}-{width}.bin"));
        cold.materialize(&actual, &output).unwrap();
        assert_eq!(fs::read(&output).unwrap(), data);
        assert_limits(&path, config());
    }
}

#[test]
fn batched_pack_preserves_only_complete_groups_on_quota_refusal() {
    let dir = tempfile::tempdir().unwrap();
    let input = dir.path().join("input.bin");
    let path = dir.path().join("quota-group.sqlite");
    let mut finite = config();
    finite.max_chunk_rows = 9;
    let cache = CellStoreV1::open(&path, finite).unwrap();
    let data: Vec<u8> = (0..10)
        .flat_map(|x| std::iter::repeat_n(x, 16_384))
        .collect();
    fs::write(&input, &data).unwrap();
    assert!(matches!(
        cache.pack_file_batched(&input, pack_context(), 16_384),
        Err(CellErrorV1::CacheQuotaExceeded)
    ));
    drop(cache);
    let cold = CellStoreV1::open(&path, finite).unwrap();
    let usage = cold.cache_usage().unwrap();
    assert_eq!(usage.chunk_rows, 8);
    assert_eq!(usage.manifest_rows, 0);
    for (index, payload) in data.chunks(16_384).enumerate() {
        let row = cold.chunk(Sha256::digest(payload).into()).unwrap();
        assert_eq!(row.as_deref(), (index < 8).then_some(payload));
    }
    assert_limits(&path, finite);
}

#[test]
fn batched_pack_one_chunk_shares_the_manifest_commit() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("quota-one.sqlite");
    let mut finite = config();
    finite.max_manifest_rows = 1;
    let input = dir.path().join("one.bin");
    let cache = CellStoreV1::open(&path, finite).unwrap();
    fs::write(&input, [1_u8; 32]).unwrap();
    let first = cache
        .pack_file_batched(&input, pack_context(), 16_384)
        .unwrap();
    let before = cache.cache_usage().unwrap();
    fs::write(&input, [2_u8; 32]).unwrap();
    assert!(matches!(
        cache.pack_file_batched(&input, pack_context(), 16_384),
        Err(CellErrorV1::CacheQuotaExceeded)
    ));
    drop(cache);
    let cold = CellStoreV1::open(&path, finite).unwrap();
    assert_eq!(cold.cache_usage().unwrap(), before);
    cold.verify_complete(&first).unwrap();
    assert!(cold
        .chunk(Sha256::digest([2_u8; 32]).into())
        .unwrap()
        .is_none());
    assert_limits(&path, finite);
}

#[test]
fn batched_pack_payload_quota_rolls_back_the_new_manifest() {
    let dir = tempfile::tempdir().unwrap();
    let input = dir.path().join("one.bin");
    let path = dir.path().join("payload-quota.sqlite");
    let (pin, wire, data) = material(7, 32);
    fs::write(&input, &data).unwrap();
    let mut finite = config();
    finite.max_logical_bytes = wire.len() as u64 + 32;
    let cache = CellStoreV1::open(&path, finite).unwrap();
    let before = cache.cache_usage().unwrap();
    assert!(matches!(
        cache.pack_file_batched(&input, pack_context(), MAX_CHUNK_BYTES),
        Err(CellErrorV1::CacheQuotaExceeded)
    ));
    drop(cache);
    let cold = CellStoreV1::open(&path, finite).unwrap();
    assert_eq!(cold.cache_usage().unwrap(), before);
    assert!(cold.manifest(pin).unwrap().is_none());
    assert!(cold.chunk(Sha256::digest(&data).into()).unwrap().is_none());
    // The manifest alone fits exactly. It was the payload that exhausted quota.
    assert_eq!(cold.put_manifest(pin, &wire).unwrap().id(), pin);
    assert_eq!(
        cold.cache_usage().unwrap().logical_bytes,
        finite.max_logical_bytes
    );
    assert_limits(&path, finite);
}

#[test]
fn batched_pack_final_manifest_refusal_keeps_complete_groups_with_repeats() {
    let dir = tempfile::tempdir().unwrap();
    let input = dir.path().join("ten.bin");
    let path = dir.path().join("manifest-refusal.sqlite");
    let mut finite = config();
    finite.max_manifest_rows = 1;
    finite.max_chunk_rows = 5;
    let (pin, wire, _) = material(1, 32);
    let cache = CellStoreV1::open(&path, finite).unwrap();
    cache.put_manifest(pin, &wire).unwrap();
    // Chunk 8 repeats chunk 0 across a group boundary. The second group
    // also adds a new chunk at index 9 before publication of the manifest.
    let order = [0_u8, 1, 2, 3, 0, 1, 2, 3, 0, 4];
    let data: Vec<u8> = order
        .into_iter()
        .flat_map(|v| std::iter::repeat_n(v, 16_384))
        .collect();
    fs::write(&input, &data).unwrap();
    let reference = CellStoreV1::open(&dir.path().join("expected.sqlite"), config()).unwrap();
    let expected = reference.pack_file(&input, pack_context(), 16_384).unwrap();
    assert_eq!(expected.chunks().len(), order.len());
    assert!(matches!(
        cache.pack_file_batched(&input, pack_context(), 16_384),
        Err(CellErrorV1::CacheQuotaExceeded)
    ));
    drop(cache);
    let cold = CellStoreV1::open(&path, finite).unwrap();
    let usage = cold.cache_usage().unwrap();
    assert_eq!(usage.chunk_rows, 5);
    assert_eq!(usage.manifest_rows, 1);
    assert_eq!(
        usage.logical_bytes,
        wire.len() as u64 + 32 + 5 * (16_384 + 32)
    );
    assert!(cold.manifest(expected.id()).unwrap().is_none());
    assert_eq!(cold.manifest(pin).unwrap().unwrap().encode(), wire);
    for (chunk, payload) in expected.chunks().iter().zip(data.chunks(16_384)) {
        assert_eq!(cold.chunk(chunk.sha256).unwrap().as_deref(), Some(payload));
    }
    assert_limits(&path, finite);
}

fn repeat_limit(manifest: &CellManifestV1) -> CellReleaseLimitsV1 {
    CellReleaseLimitsV1 {
        max_payload_bytes: 2 * manifest.size(),
        max_chunks: 2 * manifest.chunks().len() as u64,
        deadline: deadline(),
    }
}

#[test]
fn verified_reuse_cold_single_tail_and_repeated_chunks_have_no_sql_changes() {
    let dir = tempfile::tempdir().unwrap();
    for (n, size) in [1, 16_384, 16_385, 9 * 16_384 + 32].into_iter().enumerate() {
        let input = dir.path().join("source.bin");
        let path = dir.path().join(format!("cell-{n}.sqlite"));
        let mut bytes = vec![0x57; size];
        bytes[size - 1] = 0x28;
        fs::write(&input, &bytes).unwrap();
        let writer = CellStoreV1::open(&path, config()).unwrap();
        let manifest = writer
            .pack_file_batched(&input, pack_context(), 16_384)
            .unwrap();
        let before = writer.cache_usage().unwrap();
        drop(writer);
        let reader = CellStoreV1::open_read_only(&path).unwrap();
        for _ in 0..2 {
            let loaded = reader
                .verify_packed_file_until(&input, manifest.id(), repeat_limit(&manifest))
                .unwrap();
            assert_eq!(loaded.encode(), manifest.encode());
            assert!(reader.connection.is_autocommit());
        }
        assert_eq!(reader.cache_usage().unwrap(), before);
        let changes: i64 = reader
            .connection
            .query_row("SELECT total_changes()", [], |row| row.get(0))
            .unwrap();
        assert_eq!(changes, 0);
        assert_limits(&path, config());
    }
}

#[test]
fn verified_reuse_charges_both_passes_and_keeps_the_original_deadline() {
    let dir = tempfile::tempdir().unwrap();
    let input = dir.path().join("input.bin");
    let path = dir.path().join("limits.sqlite");
    fs::write(&input, vec![0x36; 16_385]).unwrap();
    let writer = CellStoreV1::open(&path, config()).unwrap();
    let manifest = writer.pack_file(&input, pack_context(), 16_384).unwrap();
    let pin = manifest.id();
    let exact = repeat_limit(&manifest);
    assert!(writer.verify_packed_file_until(&input, pin, exact).is_err());
    let reader = CellStoreV1::open_read_only(&path).unwrap();
    for low in [
        CellReleaseLimitsV1 {
            max_chunks: exact.max_chunks - 1,
            ..exact
        },
        CellReleaseLimitsV1 {
            max_payload_bytes: exact.max_payload_bytes - 1,
            ..exact
        },
        CellReleaseLimitsV1 {
            deadline: Instant::now() - Duration::from_millis(1),
            ..exact
        },
    ] {
        assert!(reader.verify_packed_file_until(&input, pin, low).is_err());
        assert!(reader.connection.is_autocommit());
    }
    assert_eq!(
        reader.verify_packed_file_until(&input, pin, exact).unwrap(),
        manifest
    );
}

#[test]
fn verified_reuse_preserves_a_miss_and_observes_later_population() {
    let dir = tempfile::tempdir().unwrap();
    let input = dir.path().join("input.bin");
    let path = dir.path().join("resume.sqlite");
    let (pin, wire, payload) = material(37, 1025);
    fs::write(&input, &payload).unwrap();
    let writer = CellStoreV1::open(&path, config()).unwrap();
    let manifest = writer.put_manifest(pin, &wire).unwrap();
    let reader = CellStoreV1::open_read_only(&path).unwrap();
    let before = writer.cache_usage().unwrap();
    assert!(matches!(
        reader.verify_packed_file_until(&input, pin, repeat_limit(&manifest)),
        Err(CellErrorV1::Unavailable)
    ));
    assert!(reader.connection.is_autocommit());
    assert_eq!(writer.cache_usage().unwrap(), before);
    writer.put_chunk(&manifest.chunks()[0], &payload).unwrap();
    assert_eq!(
        reader
            .verify_packed_file_until(&input, pin, repeat_limit(&manifest))
            .unwrap(),
        manifest
    );
}

#[test]
fn verified_reuse_requires_the_supplied_input_even_for_a_complete_cache() {
    let dir = tempfile::tempdir().unwrap();
    let input = dir.path().join("input.bin");
    let path = dir.path().join("source.sqlite");
    let writer = CellStoreV1::open(&path, config()).unwrap();
    let bytes = vec![7; 16_385];
    fs::write(&input, &bytes).unwrap();
    let expected = writer
        .pack_file_batched(&input, pack_context(), 16_384)
        .unwrap();
    let reader = CellStoreV1::open_read_only(&path).unwrap();
    for replacement in [vec![7; 16_384], vec![8; 16_385]] {
        fs::write(&input, &replacement).unwrap();
        assert!(reader
            .verify_packed_file_until(&input, expected.id(), repeat_limit(&expected))
            .is_err());
        assert!(reader.connection.is_autocommit());
    }
    fs::write(&input, &bytes).unwrap();
    assert_eq!(
        reader
            .verify_packed_file_until(&input, expected.id(), repeat_limit(&expected))
            .unwrap(),
        expected
    );
}

#[test]
fn single_and_repeated_chunk_layouts_resume_and_materialize_the_same_payload() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("two-layouts.sqlite");
    let input = dir.path().join("payload");
    let mut bytes = vec![0x53; 2 * 16_384];
    bytes.extend_from_slice(&[0x41; 17]);
    let digest: CellDigestV1 = Sha256::digest(&bytes).into();
    fs::write(&input, &bytes).unwrap();
    let writer = CellStoreV1::open(&path, config()).unwrap();
    let one = writer
        .pack_file_batched(&input, pack_context(), 65_536)
        .unwrap();
    let many = writer
        .pack_file_batched(&input, pack_context(), 16_384)
        .unwrap();
    assert_eq!(one.chunks().len(), 1);
    assert_eq!(many.chunks().len(), 3);
    assert_eq!(many.chunks()[0], many.chunks()[1]);
    assert_eq!(many.chunks()[2].size, 17);
    assert_ne!(one.id(), many.id());
    assert_eq!(one.payload_sha256(), digest);
    assert_eq!(many.payload_sha256(), digest);
    let before = writer.cache_usage().unwrap();
    assert_eq!((before.manifest_rows, before.chunk_rows), (2, 3));
    let changes = writer.resume_test_changes().unwrap();
    writer
        .verify_resume_cache([&one, &many].into_iter(), deadline())
        .unwrap();
    assert_eq!(writer.resume_test_changes().unwrap(), changes);
    drop(writer);
    fs::remove_file(input).unwrap();

    let reader = CellStoreV1::open_read_only(&path).unwrap();
    let release = CellReleaseManifestV1::new(pack_context(), vec![one.id(), many.id()]).unwrap();
    let limits = CellReleaseLimitsV1 {
        max_payload_bytes: 2 * bytes.len() as u64,
        max_chunks: 4,
        deadline: deadline(),
    };
    reader.verify_release_complete(&release, limits).unwrap();
    for (name, manifest) in [("single", one), ("ordered", many)] {
        let output = dir.path().join(name);
        reader
            .materialize_until(&manifest, &output, deadline())
            .unwrap();
        assert_eq!(fs::read(output).unwrap(), bytes);
    }
    assert_eq!(reader.cache_usage().unwrap(), before);
    assert_eq!(reader.resume_test_changes().unwrap(), 0);
    assert_limits(&path, config());
}

#[test]
fn codeword_window_reopens_after_quota_refusal_and_idempotent_rewrite() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("words.sqlite");
    let materials: Vec<_> = (1..=60).map(|v| material(v, 1024)).collect();
    let cells = references(&materials);
    let mut finite = config();
    finite.max_chunk_rows = 59;
    let cache = CellStoreV1::open(&path, finite).unwrap();
    let first = &cells[..48];
    assert_eq!(first.len(), MAX_CODEWORD_CELLS);
    let size: usize = first.iter().map(|(_, h, b)| h.len() + b.len()).sum();
    assert!(cache
        .has_codeword_headroom(first.len(), size, deadline())
        .unwrap());
    cache.put_small_codewords(first, deadline()).unwrap();
    let before = usage(&materials[..48]);
    assert_eq!(cache.cache_usage().unwrap(), before);
    assert!(!cache
        .has_codeword_headroom(12, size / 4, deadline())
        .unwrap());
    // The final pair exceeds quota. A direct window commit leaves no
    // prefix of either of these two words, even after a cold reopen.
    assert!(matches!(
        cache.put_small_codewords(&cells[48..], deadline()),
        Err(CellErrorV1::CacheQuotaExceeded)
    ));
    drop(cache);
    let cache = CellStoreV1::open(&path, finite).unwrap();
    assert_eq!(cache.cache_usage().unwrap(), before);
    cache.put_small_codewords(first, deadline()).unwrap();
    assert_eq!(cache.cache_usage().unwrap(), before);
    drop(cache);
    let reader = CellStoreV1::open_read_only(&path).unwrap();
    assert_present(&reader, &materials[..48]);
    for (id, header, _) in &materials[48..] {
        let digest = CellManifestV1::decode(header).unwrap().chunks()[0].sha256;
        assert!(reader.manifest(*id).unwrap().is_none());
        assert!(reader.chunk(digest).unwrap().is_none());
    }
    assert_eq!(reader.cache_usage().unwrap(), before);
    assert_limits(&path, finite);
}

#[test]
fn codeword_window_enforces_full_groups_combined_bytes_and_original_deadline() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("exact.sqlite");
    let mut words: Vec<_> = (1..=11).map(|v| material(v, 1024)).collect();
    let head: usize = words.iter().map(|(_, h, b)| h.len() + b.len()).sum();
    let size = MAX_CODEWORD_BYTES - head - words[0].1.len();
    words.push(material(12, size + 1));
    let finite = CellCacheConfigV4 {
        max_logical_bytes: (MAX_CODEWORD_BYTES + 64 * 12) as u64,
        ..config()
    };
    let cache = CellStoreV1::open(&path, finite).unwrap();
    let before = cache.resume_test_changes().unwrap();
    let refs = references(&words);
    assert!(matches!(
        cache.put_small_codewords(&refs, deadline()),
        Err(CellErrorV1::Invalid("codeword window bytes"))
    ));
    assert!(cache.put_small_codewords(&[], deadline()).is_err());
    assert!(cache.put_small_codewords(&refs[..7], deadline()).is_err());
    assert!(cache
        .put_small_codewords(&[refs[0]; 54], deadline())
        .is_err());
    assert!(cache
        .put_small_codewords(&refs[..6], Instant::now() - Duration::from_millis(1))
        .is_err());
    assert_eq!(cache.resume_test_changes().unwrap(), before);
    words[11] = material(12, size);
    assert_eq!(usage(&words).logical_bytes, finite.max_logical_bytes);
    assert!(cache
        .has_codeword_headroom(12, MAX_CODEWORD_BYTES, deadline())
        .unwrap());
    cache
        .put_small_codewords(&references(&words), deadline())
        .unwrap();
    assert!(!cache.has_codeword_headroom(6, 1, deadline()).unwrap());
    drop(cache);
    let reader = CellStoreV1::open_read_only(&path).unwrap();
    assert_eq!(reader.cache_usage().unwrap(), usage(&words));
    assert_present(&reader, &words);
    assert_limits(&path, finite);
}

#[test]
fn cold_codewords_preserve_all_rows_at_boundary_and_reopen_after_refusal() {
    assert_eq!(MAX_COLD_CELLS, 192);
    let dir = tempfile::tempdir().unwrap();
    let inputs: Vec<_> = (1..=198).map(|v| material(v, 1024)).collect();
    let cells = references(&inputs);
    let batch = &cells[..MAX_COLD_CELLS];
    let expected = usage(&inputs[..MAX_COLD_CELLS]);
    let bytes: usize = batch.iter().map(|(_, h, b)| h.len() + b.len()).sum();
    for rows in [191, 192] {
        let file = dir.path().join(format!("window-{rows}.db"));
        let cfg = CellCacheConfigV4 {
            max_chunk_rows: rows,
            max_manifest_rows: 192,
            max_logical_bytes: expected.logical_bytes,
            ..config()
        };
        let cache = CellStoreV1::open(&file, cfg).unwrap();
        let empty = cache.cache_usage().unwrap();
        assert_eq!(
            cache
                .has_codeword_headroom(batch.len(), bytes, deadline())
                .unwrap(),
            rows == 192
        );
        assert!(cache.put_cold_codewords(&cells, deadline()).is_err());
        assert!(cache.put_cold_codewords(&batch[..191], deadline()).is_err());
        assert!(cache.put_cold_codewords(batch, Instant::now()).is_err());
        assert_eq!(cache.cache_usage().unwrap(), empty);
        if rows == 192 {
            cache.put_cold_codewords(batch, deadline()).unwrap();
            cache.put_cold_codewords(batch, deadline()).unwrap();
        } else {
            assert!(matches!(
                cache.put_cold_codewords(batch, deadline()),
                Err(CellErrorV1::CacheQuotaExceeded)
            ));
        }
        drop(cache);
        let reader = CellStoreV1::open_read_only(&file).unwrap();
        if rows == 192 {
            assert_eq!(reader.cache_usage().unwrap(), expected);
            assert_present(&reader, &inputs[..192]);
        } else {
            assert_eq!(reader.cache_usage().unwrap(), empty);
        }
        assert_limits(&file, cfg);
    }
}
