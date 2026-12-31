use super::*;
use crate::cell::CellCacheConfigV4;
use std::time::Duration;

fn config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 32 * 1024 * 1024,
        max_logical_bytes: 16 * 1024 * 1024,
        max_chunk_rows: 32,
        max_manifest_rows: 32,
    }
}

fn material(byte: u8) -> (CellManifestV1, Vec<u8>) {
    let bytes = vec![byte; 16_384];
    let digest = Sha256::digest(&bytes).into();
    let manifest = CellManifestV1::new(
        CellContextV1 {
            family: "cache-read-statement".into(),
            base: [1; 32],
            parent: [2; 32],
            tokenizer: [3; 32],
            layout: [4; 32],
            runtime: [5; 32],
        },
        bytes.len() as u64,
        digest,
        16_384,
        vec![CellChunkV1 {
            size: bytes.len() as u32,
            sha256: digest,
        }],
    )
    .unwrap();
    (manifest, bytes)
}

fn put(cache: &CellStoreV1, manifest: &CellManifestV1, bytes: &[u8]) {
    cache.put_chunk(&manifest.chunks()[0], bytes).unwrap();
    cache
        .put_manifest(manifest.id(), &manifest.encode())
        .unwrap();
}

fn assert_present(cache: &CellStoreV1, manifest: &CellManifestV1, bytes: &[u8]) {
    assert_eq!(
        cache.manifest(manifest.id()).unwrap(),
        Some(manifest.clone())
    );
    assert_eq!(
        cache.chunk(manifest.chunks()[0].sha256).unwrap().as_deref(),
        Some(bytes)
    );
}

#[test]
fn warm_reads_rebind_keys_and_do_not_retain_a_writer_blocking_snapshot() {
    let dir = tempfile::tempdir().unwrap();
    let cache = CellStoreV1::open(&dir.path().join("bindings.sqlite"), config()).unwrap();
    let (first, first_bytes) = material(1);
    let (second, second_bytes) = material(2);
    let (late, late_bytes) = material(3);
    put(&cache, &first, &first_bytes);
    put(&cache, &second, &second_bytes);
    for _ in 0..16 {
        assert_present(&cache, &first, &first_bytes);
        assert!(cache.manifest(late.id()).unwrap().is_none());
        assert!(cache.chunk(late.chunks()[0].sha256).unwrap().is_none());
        assert_present(&cache, &second, &second_bytes);
    }
    // A cached plan must neither cache a miss nor retain its read cursor.
    // The original writer performs a real WAL checkpoint before publication.
    put(&cache, &late, &late_bytes);
    assert_present(&cache, &late, &late_bytes);
    assert_present(&cache, &first, &first_bytes);
    assert_eq!(cache.cache_usage().unwrap().chunk_rows, 3);
    assert_eq!(cache.cache_usage().unwrap().manifest_rows, 3);
}

#[test]
fn warm_reads_observe_external_changes_and_read_only_never_repairs() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("changed.sqlite");
    let cache = CellStoreV1::open(&path, config()).unwrap();
    let (first, bytes) = material(4);
    let (different, changed) = material(5);
    put(&cache, &first, &bytes);
    let read_only = CellStoreV1::open_read_only(&path).unwrap();
    assert_present(&cache, &first, &bytes);
    assert_present(&read_only, &first, &bytes);
    let external = Connection::open(&path).unwrap();
    external
        .execute(
            "UPDATE cell_chunks_v1 SET bytes=?1 WHERE hash=?2",
            params![changed, first.chunks()[0].sha256.as_slice()],
        )
        .unwrap();
    external
        .execute(
            "UPDATE cell_manifests_v1 SET wire=?1 WHERE id=?2",
            params![different.encode(), first.id().as_slice()],
        )
        .unwrap();
    let corrupted_usage = cache.cache_usage().unwrap();
    assert!(read_only.chunk(first.chunks()[0].sha256).unwrap().is_none());
    assert_eq!(cache.cache_usage().unwrap(), corrupted_usage);
    for reader in [&cache, &read_only] {
        assert!(matches!(
            reader.manifest(first.id()),
            Err(CellErrorV1::Invalid("cached manifest digest"))
        ));
    }
    assert!(cache.chunk(first.chunks()[0].sha256).unwrap().is_none());
    assert_eq!(cache.cache_usage().unwrap().chunk_rows, 0);
    external
        .execute(
            "UPDATE cell_manifests_v1 SET wire=?1 WHERE id=?2",
            params![first.encode(), first.id().as_slice()],
        )
        .unwrap();
    cache.put_chunk(&first.chunks()[0], &bytes).unwrap();
    assert_present(&cache, &first, &bytes);
    assert_present(&read_only, &first, &bytes);
}

#[test]
fn warm_reads_keep_length_guards_and_recover_after_invalid_rows() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("length.sqlite");
    let cache = CellStoreV1::open(&path, config()).unwrap();
    let (manifest, bytes) = material(6);
    put(&cache, &manifest, &bytes);
    let read_only = CellStoreV1::open_read_only(&path).unwrap();
    assert_present(&read_only, &manifest, &bytes);
    // External disposable-cache corruption changes no production connection
    // policy. The reader must still apply its original SQL length bounds.
    let external = Connection::open(&path).unwrap();
    external
        .pragma_update(None, "ignore_check_constraints", true)
        .unwrap();
    external
        .execute(
            "UPDATE cell_manifests_v1 SET wire=zeroblob(?1) WHERE id=?2",
            params![(MAX_MANIFEST_BYTES + 1) as i64, manifest.id().as_slice()],
        )
        .unwrap();
    external
        .execute(
            "UPDATE cell_chunks_v1 SET bytes=zeroblob(?1) WHERE hash=?2",
            params![
                i64::from(MAX_CHUNK_BYTES) + 1,
                manifest.chunks()[0].sha256.as_slice()
            ],
        )
        .unwrap();
    let before = cache.cache_usage().unwrap();
    assert!(matches!(
        read_only.manifest(manifest.id()),
        Err(CellErrorV1::Invalid("cached manifest length"))
    ));
    assert!(read_only
        .chunk(manifest.chunks()[0].sha256)
        .unwrap()
        .is_none());
    assert_eq!(cache.cache_usage().unwrap(), before);
    external
        .execute(
            "UPDATE cell_manifests_v1 SET wire=?1 WHERE id=?2",
            params![manifest.encode(), manifest.id().as_slice()],
        )
        .unwrap();
    external
        .execute(
            "UPDATE cell_chunks_v1 SET bytes=?1 WHERE hash=?2",
            params![bytes.as_slice(), manifest.chunks()[0].sha256.as_slice()],
        )
        .unwrap();
    assert_present(&read_only, &manifest, &bytes);
}

#[test]
fn warm_schema_invalidation_preserves_deadline_precedence_and_sql_errors() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("schema.sqlite");
    let cache = CellStoreV1::open(&path, config()).unwrap();
    let (manifest, bytes) = material(7);
    put(&cache, &manifest, &bytes);
    assert_present(&cache, &manifest, &bytes);
    let external = Connection::open(&path).unwrap();
    external
        .execute_batch(
            "ALTER TABLE cell_manifests_v1 RENAME TO moved_manifests;
         ALTER TABLE cell_chunks_v1 RENAME TO moved_chunks;",
        )
        .unwrap();
    let expired = Instant::now() - Duration::from_secs(1);
    assert!(
        matches!(cache.manifest_with_deadline(manifest.id(), Some(expired)),
        Err(CellErrorV1::Io(error)) if error.kind() == std::io::ErrorKind::TimedOut)
    );
    assert!(
        matches!(cache.chunk_with_deadline(manifest.chunks()[0].sha256, Some(expired)),
        Err(CellErrorV1::Io(error)) if error.kind() == std::io::ErrorKind::TimedOut)
    );
    assert!(matches!(
        cache.manifest(manifest.id()),
        Err(CellErrorV1::Sql(_))
    ));
    assert!(matches!(
        cache.chunk(manifest.chunks()[0].sha256),
        Err(CellErrorV1::Sql(_))
    ));
    external
        .execute_batch(
            "ALTER TABLE moved_manifests RENAME TO cell_manifests_v1;
         ALTER TABLE moved_chunks RENAME TO cell_chunks_v1;",
        )
        .unwrap();
    assert_present(&cache, &manifest, &bytes);
    cache.verify_complete(&manifest).unwrap();
}

#[test]
fn full_readback_after_warm_success_rechecks_mutable_cache_bytes() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("readback.sqlite");
    let cache = CellStoreV1::open(&path, config()).unwrap();
    let (manifest, bytes) = material(8);
    put(&cache, &manifest, &bytes);
    let read_only = CellStoreV1::open_read_only(&path).unwrap();
    read_only.verify_complete(&manifest).unwrap();
    let mut changed = bytes.clone();
    *changed.last_mut().unwrap() ^= 1;
    let external = Connection::open(&path).unwrap();
    external
        .execute(
            "UPDATE cell_chunks_v1 SET bytes=?1 WHERE hash=?2",
            params![changed, manifest.chunks()[0].sha256.as_slice()],
        )
        .unwrap();
    assert!(matches!(
        read_only.verify_complete(&manifest),
        Err(CellErrorV1::Unavailable)
    ));
    assert_eq!(cache.cache_usage().unwrap().chunk_rows, 1);
    external
        .execute(
            "UPDATE cell_chunks_v1 SET bytes=?1 WHERE hash=?2",
            params![bytes, manifest.chunks()[0].sha256.as_slice()],
        )
        .unwrap();
    read_only.verify_complete(&manifest).unwrap();
}
