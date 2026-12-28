//! The compatibility method preserves the current ordinary pack owner bound.
use super::*;
use crate::cell::CellCacheConfigV4;

#[test]
fn bounded_pack_rejects_later_than_current_sixty_second_owner_before_writing() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("cache.sqlite");
    let input = directory.path().join("valid.bin");
    fs::write(&input, [7_u8; 16_384]).unwrap();
    let context = CellContextV1 {
        family: "bounded-pack-owner-v1".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime: [5; 32],
    };
    let cache = CellStoreV1::open(
        &path,
        CellCacheConfigV4 {
            max_database_bytes: 64 << 20,
            max_logical_bytes: 32 << 20,
            max_chunk_rows: 64,
            max_manifest_rows: 16,
        },
    )
    .unwrap();
    let before = cache.cache_usage().unwrap();
    assert!(matches!(
        cache.pack_file_batched_with_deadline(
            &input,
            context,
            16_384,
            Instant::now() + std::time::Duration::from_secs(61)
        ),
        Err(CellErrorV1::Invalid("batch pack remaining deadline"))
    ));
    assert_eq!(cache.cache_usage().unwrap(), before);
}
