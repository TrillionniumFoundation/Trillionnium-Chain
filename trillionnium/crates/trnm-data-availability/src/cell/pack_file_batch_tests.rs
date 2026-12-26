use super::*;
use crate::cell::{CellCacheConfigV4, CellCacheUsageV2};
use std::time::Duration;

const TEST_CHUNK: u32 = 16_384;

fn context() -> CellContextV1 {
    CellContextV1 {
        family: "local-file-bounded-pack".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime: [5; 32],
    }
}

fn config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 64 * 1024 * 1024,
        max_logical_bytes: 48 * 1024 * 1024,
        max_chunk_rows: 64,
        max_manifest_rows: 16,
    }
}

fn deadline() -> Instant {
    Instant::now() + Duration::from_secs(30)
}

fn distinct_payload(size: usize, chunk_bytes: u32) -> Vec<u8> {
    (0..size)
        .map(|index| ((index / chunk_bytes as usize + index % 251) % 251) as u8)
        .collect()
}

fn expected_manifest(bytes: &[u8], chunk_bytes: u32) -> CellManifestV1 {
    CellManifestV1::new(
        context(),
        bytes.len() as u64,
        Sha256::digest(bytes).into(),
        chunk_bytes,
        bytes
            .chunks(chunk_bytes as usize)
            .map(|part| CellChunkV1 {
                size: part.len() as u32,
                sha256: Sha256::digest(part).into(),
            })
            .collect(),
    )
    .unwrap()
}

fn assert_complete(cache: &CellStoreV1, manifest: &CellManifestV1, bytes: &[u8]) {
    assert_eq!(
        cache.manifest(manifest.id()).unwrap(),
        Some(manifest.clone())
    );
    for (chunk, part) in manifest
        .chunks()
        .iter()
        .zip(bytes.chunks(manifest.chunk_bytes() as usize))
    {
        assert_eq!(cache.chunk(chunk.sha256).unwrap().as_deref(), Some(part));
    }
    cache.verify_complete(manifest).unwrap();
}

fn assert_physical_limits(path: &Path, limits: CellCacheConfigV4) {
    assert!(fs::metadata(path).unwrap().len() <= limits.max_database_bytes);
    for (suffix, cap) in [
        ("-wal", limits.max_wal_bytes().unwrap()),
        ("-shm", limits.max_shm_bytes().unwrap()),
    ] {
        match fs::symlink_metadata(crate::cell::cache_wal::sidecar(path, suffix)) {
            Ok(metadata) => assert!(metadata.is_file() && metadata.len() <= cap),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => panic!("sidecar metadata: {error}"),
        }
    }
}

#[test]
fn bounded_pack_matches_original_wire_payload_and_cold_reopen() {
    for (chunk_bytes, size) in [
        (TEST_CHUNK, 1),
        (TEST_CHUNK, 16_383),
        (TEST_CHUNK, 16_384),
        (TEST_CHUNK, 16_385),
        (TEST_CHUNK, 8 * 16_384),
        (TEST_CHUNK, 8 * 16_384 + 1),
        (TEST_CHUNK, 9 * 16_384 + 17),
        (TEST_CHUNK, 16 * 16_384 + 7),
        (MAX_CHUNK_BYTES, MAX_CHUNK_BYTES as usize + 1),
    ] {
        let dir = tempfile::tempdir().unwrap();
        let input = dir.path().join("input.bin");
        let legacy_path = dir.path().join("legacy.sqlite");
        let batched_path = dir.path().join("batched.sqlite");
        let bytes = distinct_payload(size, chunk_bytes);
        fs::write(&input, &bytes).unwrap();
        let expected = expected_manifest(&bytes, chunk_bytes);
        let legacy = CellStoreV1::open(&legacy_path, config()).unwrap();
        let batched = CellStoreV1::open(&batched_path, config()).unwrap();
        let old = legacy.pack_file(&input, context(), chunk_bytes).unwrap();
        let new = batched
            .pack_file_batched_with_deadline(&input, context(), chunk_bytes, deadline())
            .unwrap();
        assert_eq!(old, expected);
        assert_eq!(new, expected);
        assert_eq!(old.encode(), new.encode());
        assert_complete(&legacy, &expected, &bytes);
        assert_complete(&batched, &expected, &bytes);
        assert_eq!(
            legacy.cache_usage().unwrap(),
            batched.cache_usage().unwrap()
        );
        let materialized = dir.path().join("materialized.bin");
        batched.materialize(&new, &materialized).unwrap();
        assert_eq!(fs::read(&materialized).unwrap(), bytes);
        assert_physical_limits(&batched_path, config());
        drop(legacy);
        drop(batched);
        for path in [&legacy_path, &batched_path] {
            let reopened = CellStoreV1::open_read_only(path).unwrap();
            assert_complete(&reopened, &expected, &bytes);
        }
    }
}

#[test]
fn bounded_pack_real_eight_by_four_mib_group_reopens_and_reads_all_bytes() {
    let dir = tempfile::tempdir().unwrap();
    let input = dir.path().join("real-32mib.bin");
    let path = dir.path().join("cache.sqlite");
    let bytes = distinct_payload(8 * MAX_CHUNK_BYTES as usize, MAX_CHUNK_BYTES);
    assert_eq!(bytes.len(), 32 * 1024 * 1024);
    fs::write(&input, &bytes).unwrap();
    let expected = expected_manifest(&bytes, MAX_CHUNK_BYTES);
    let cache = CellStoreV1::open(&path, config()).unwrap();
    let original_deadline = deadline();
    let started = Instant::now();
    let manifest = cache
        .pack_file_batched_with_deadline(&input, context(), MAX_CHUNK_BYTES, original_deadline)
        .unwrap();
    let pack_elapsed = started.elapsed();
    assert_eq!(manifest, expected);
    assert_eq!(manifest.chunks().len(), 8);
    assert_eq!(cache.cache_usage().unwrap().chunk_rows, 8);
    assert_complete(&cache, &manifest, &bytes);
    assert_physical_limits(&path, config());
    drop(cache);
    let reopened = CellStoreV1::open_read_only(&path).unwrap();
    assert_complete(&reopened, &manifest, &bytes);
    assert_eq!(reopened.cache_usage().unwrap().chunk_rows, 8);
    println!(
        "bounded_pack_32mib bytes={} chunks=8 pack_elapsed_ns={} writer_budget_unchanged_seconds=5",
        bytes.len(),
        pack_elapsed.as_nanos()
    );
}

#[test]
fn bounded_pack_duplicate_chunks_and_same_deadline_repack_keep_exact_accounting() {
    let dir = tempfile::tempdir().unwrap();
    let input = dir.path().join("repeated.bin");
    let path = dir.path().join("cache.sqlite");
    let bytes = vec![73; 11 * TEST_CHUNK as usize];
    fs::write(&input, &bytes).unwrap();
    let mut limits = config();
    limits.max_chunk_rows = 1;
    let cache = CellStoreV1::open(&path, limits).unwrap();
    let original_deadline = deadline();
    let first = cache
        .pack_file_batched_with_deadline(&input, context(), TEST_CHUNK, original_deadline)
        .unwrap();
    let expected = CellCacheUsageV2 {
        logical_bytes: TEST_CHUNK as u64 + first.encode().len() as u64 + 64,
        chunk_rows: 1,
        manifest_rows: 1,
    };
    assert_eq!(cache.cache_usage().unwrap(), expected);
    let second = cache
        .pack_file_batched_with_deadline(&input, context(), TEST_CHUNK, original_deadline)
        .unwrap();
    assert_eq!(first, second);
    assert_eq!(cache.cache_usage().unwrap(), expected);
    assert_complete(&cache, &first, &bytes);
    assert_physical_limits(&path, limits);
    drop(cache);
    let reopened = CellStoreV1::open_read_only(&path).unwrap();
    assert_eq!(reopened.cache_usage().unwrap(), expected);
    assert_complete(&reopened, &first, &bytes);
}

#[test]
fn bounded_pack_quota_failure_keeps_whole_prior_groups_not_legacy_chunk_prefix() {
    let bytes = distinct_payload(10 * TEST_CHUNK as usize, TEST_CHUNK);
    let manifest = expected_manifest(&bytes, TEST_CHUNK);
    for (quota, committed) in [(7_u64, 0_usize), (9, 8)] {
        let dir = tempfile::tempdir().unwrap();
        let input = dir.path().join("input.bin");
        fs::write(&input, &bytes).unwrap();
        let mut limits = config();
        limits.max_chunk_rows = quota;
        let path = dir.path().join("batched.sqlite");
        let cache = CellStoreV1::open(&path, limits).unwrap();
        assert!(matches!(
            cache.pack_file_batched_with_deadline(&input, context(), TEST_CHUNK, deadline()),
            Err(CellErrorV1::CacheQuotaExceeded)
        ));
        let expected = CellCacheUsageV2 {
            logical_bytes: committed as u64 * (TEST_CHUNK as u64 + 32),
            chunk_rows: committed as u64,
            manifest_rows: 0,
        };
        assert_eq!(cache.cache_usage().unwrap(), expected);
        assert!(cache.manifest(manifest.id()).unwrap().is_none());
        assert_physical_limits(&path, limits);
        drop(cache);
        let reopened = CellStoreV1::open_read_only(&path).unwrap();
        assert_eq!(reopened.cache_usage().unwrap(), expected);
        for (index, chunk) in manifest.chunks().iter().enumerate() {
            let actual = reopened.chunk(chunk.sha256).unwrap();
            if index < committed {
                let offset = index * TEST_CHUNK as usize;
                assert_eq!(
                    actual.as_deref(),
                    Some(&bytes[offset..offset + TEST_CHUNK as usize])
                );
            } else {
                assert!(actual.is_none());
            }
        }
        let legacy = CellStoreV1::open(&dir.path().join("legacy.sqlite"), limits).unwrap();
        assert!(matches!(
            legacy.pack_file(&input, context(), TEST_CHUNK),
            Err(CellErrorV1::CacheQuotaExceeded)
        ));
        assert_eq!(legacy.cache_usage().unwrap().chunk_rows, quota);
        assert_eq!(legacy.cache_usage().unwrap().manifest_rows, 0);
    }
}

#[test]
fn bounded_pack_final_manifest_failure_leaves_verified_chunks_and_old_manifest() {
    let dir = tempfile::tempdir().unwrap();
    let input = dir.path().join("input.bin");
    let seed_input = dir.path().join("seed.bin");
    let path = dir.path().join("cache.sqlite");
    let bytes = distinct_payload(9 * TEST_CHUNK as usize + 1, TEST_CHUNK);
    fs::write(&input, &bytes).unwrap();
    fs::write(&seed_input, [255]).unwrap();
    let mut limits = config();
    limits.max_manifest_rows = 1;
    let cache = CellStoreV1::open(&path, limits).unwrap();
    let seed = cache.pack_file(&seed_input, context(), TEST_CHUNK).unwrap();
    let before = cache.cache_usage().unwrap();
    let expected = expected_manifest(&bytes, TEST_CHUNK);
    assert!(matches!(
        cache.pack_file_batched_with_deadline(&input, context(), TEST_CHUNK, deadline()),
        Err(CellErrorV1::CacheQuotaExceeded)
    ));
    assert!(cache.manifest(expected.id()).unwrap().is_none());
    assert_complete(&cache, &seed, &[255]);
    let after = cache.cache_usage().unwrap();
    assert_eq!(after.manifest_rows, before.manifest_rows);
    assert_eq!(
        after.chunk_rows,
        before.chunk_rows + expected.chunks().len() as u64
    );
    assert_eq!(
        after.logical_bytes,
        before.logical_bytes + bytes.len() as u64 + 32 * expected.chunks().len() as u64
    );
    cache.verify_complete(&expected).unwrap();
    assert_physical_limits(&path, limits);
    drop(cache);
    let reopened = CellStoreV1::open_read_only(&path).unwrap();
    assert_eq!(reopened.cache_usage().unwrap(), after);
    assert!(reopened.manifest(expected.id()).unwrap().is_none());
    assert_complete(&reopened, &seed, &[255]);
    reopened.verify_complete(&expected).unwrap();
}

#[test]
fn bounded_pack_rejects_expired_deadline_invalid_size_and_read_only_store() {
    let dir = tempfile::tempdir().unwrap();
    let input = dir.path().join("input.bin");
    let empty = dir.path().join("empty.bin");
    let path = dir.path().join("cache.sqlite");
    fs::write(&input, [9]).unwrap();
    fs::write(&empty, b"").unwrap();
    let cache = CellStoreV1::open(&path, config()).unwrap();
    let before = cache.cache_usage().unwrap();
    let expired = Instant::now() - Duration::from_secs(1);
    assert!(cache
        .pack_file_batched_with_deadline(&input, context(), TEST_CHUNK, expired)
        .is_err());
    for chunk_bytes in [0, 16_383, MAX_CHUNK_BYTES + 1] {
        assert!(matches!(
            cache.pack_file_batched_with_deadline(&input, context(), chunk_bytes, deadline()),
            Err(CellErrorV1::Invalid("chunk size"))
        ));
    }
    assert!(matches!(
        cache.pack_file_batched_with_deadline(&empty, context(), TEST_CHUNK, deadline()),
        Err(CellErrorV1::Invalid("input file size/type"))
    ));
    assert_eq!(cache.cache_usage().unwrap(), before);
    drop(cache);
    let read_only = CellStoreV1::open_read_only(&path).unwrap();
    assert!(matches!(
        read_only.pack_file_batched_with_deadline(&input, context(), TEST_CHUNK, deadline()),
        Err(CellErrorV1::Invalid("read-only cache"))
    ));
    assert_eq!(read_only.cache_usage().unwrap(), before);
}

#[test]
fn bounded_pack_reader_refusal_then_same_deadline_retry_survives_reopen() {
    let dir = tempfile::tempdir().unwrap();
    let input = dir.path().join("input.bin");
    let path = dir.path().join("cache.sqlite");
    let bytes = distinct_payload(9 * TEST_CHUNK as usize + 1, TEST_CHUNK);
    fs::write(&input, &bytes).unwrap();
    let cache = CellStoreV1::open(&path, config()).unwrap();
    let seed = CellChunkV1 {
        size: 1,
        sha256: Sha256::digest([255]).into(),
    };
    cache.put_chunk(&seed, &[255]).unwrap();
    let before = cache.cache_usage().unwrap();
    let snapshot = Connection::open_with_flags(&path, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    snapshot.execute_batch("BEGIN").unwrap();
    let _: u64 = snapshot
        .query_row("SELECT count(*) FROM cell_chunks_v1", [], |row| row.get(0))
        .unwrap();
    let original_deadline = deadline();
    assert!(matches!(
        cache.pack_file_batched_with_deadline(&input, context(), TEST_CHUNK, original_deadline),
        Err(CellErrorV1::CacheWriterBusy)
    ));
    assert_eq!(cache.cache_usage().unwrap(), before);
    snapshot.execute_batch("ROLLBACK").unwrap();
    drop(snapshot);
    let manifest = cache
        .pack_file_batched_with_deadline(&input, context(), TEST_CHUNK, original_deadline)
        .unwrap();
    assert_eq!(manifest, expected_manifest(&bytes, TEST_CHUNK));
    assert_complete(&cache, &manifest, &bytes);
    assert_eq!(cache.chunk(seed.sha256).unwrap(), Some(vec![255]));
    assert_physical_limits(&path, config());
    let after = cache.cache_usage().unwrap();
    drop(cache);
    let reopened = CellStoreV1::open_read_only(&path).unwrap();
    assert_eq!(reopened.cache_usage().unwrap(), after);
    assert_complete(&reopened, &manifest, &bytes);
    assert_eq!(reopened.chunk(seed.sha256).unwrap(), Some(vec![255]));
}
