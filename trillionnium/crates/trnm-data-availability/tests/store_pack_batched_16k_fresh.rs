//! Independent development-only input bytes, not the historical pinned fixture.
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    fs,
    path::Path,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::{CellCacheConfigV4, CellContextV1, CellManifestV1, CellStoreV1};

const CHUNK: usize = 16_384;
fn digest(bytes: &[u8]) -> [u8; 32] {
    Sha256::digest(bytes).into()
}
fn context() -> CellContextV1 {
    CellContextV1 {
        family: "fresh-batch-pack-v1".to_owned(),
        base: digest(b"fresh-pack-base"),
        parent: digest(b"fresh-pack-parent"),
        tokenizer: digest(b"fresh-pack-tokenizer"),
        layout: digest(b"fresh-pack-layout"),
        runtime: digest(b"fresh-pack-unattested-runtime"),
    }
}
fn config(max_chunk_rows: u64) -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 8 * 1024 * 1024,
        max_logical_bytes: 4 * 1024 * 1024,
        max_chunk_rows,
        max_manifest_rows: 8,
    }
}
fn bytes(tag: u8, len: usize) -> Vec<u8> {
    let mut data = Vec::with_capacity(len);
    for i in 0..len.div_ceil(32) {
        let mut seed = b"fresh-chain-batch-pack-v1".to_vec();
        seed.push(tag);
        seed.extend_from_slice(&(i as u64).to_be_bytes());
        data.extend_from_slice(&digest(&seed));
    }
    data.truncate(len);
    data
}
fn oracle(payload: &[u8]) -> CellManifestV1 {
    // Frame TCM1 independently from the public wire specification. Do not call
    // either pack path or an internal manifest constructor for this oracle.
    let ctx = context();
    let mut wire = b"TCM1".to_vec();
    wire.push(ctx.family.len() as u8);
    wire.extend_from_slice(ctx.family.as_bytes());
    for field in [ctx.base, ctx.parent, ctx.tokenizer, ctx.layout, ctx.runtime] {
        wire.extend_from_slice(&field);
    }
    wire.extend_from_slice(&(payload.len() as u64).to_be_bytes());
    wire.extend_from_slice(&digest(payload));
    wire.extend_from_slice(&(CHUNK as u32).to_be_bytes());
    wire.extend_from_slice(&(payload.len().div_ceil(CHUNK) as u32).to_be_bytes());
    for part in payload.chunks(CHUNK) {
        wire.extend_from_slice(&(part.len() as u32).to_be_bytes());
        wire.extend_from_slice(&digest(part));
    }
    let mut id_preimage = b"trnm.cell-manifest.v1\0".to_vec();
    id_preimage.extend_from_slice(&wire);
    let result = CellManifestV1::decode(&wire).unwrap();
    assert_eq!(result.encode(), wire);
    assert_eq!(result.id(), digest(&id_preimage));
    result
}

fn cold_verify(path: &Path, expected: &[(Vec<u8>, CellManifestV1)], root: &Path, prefix: &str) {
    let cold = CellStoreV1::open_read_only(path).unwrap();
    let mut unique = BTreeMap::new();
    let mut logical = 0;
    for (i, (payload, expected)) in expected.iter().enumerate() {
        let manifest = cold.manifest(expected.id()).unwrap().unwrap();
        assert_eq!(manifest.encode(), expected.encode());
        let out = root.join(format!("{prefix}-{i}.restored"));
        cold.materialize_until(&manifest, &out, Instant::now() + Duration::from_secs(10))
            .unwrap();
        assert_eq!(fs::read(out).unwrap(), *payload);
        logical += manifest.encode().len() as u64 + 32;
        for (chunk, part) in manifest.chunks().iter().zip(payload.chunks(CHUNK)) {
            assert_eq!(chunk.sha256, digest(part));
            assert_eq!(cold.chunk(chunk.sha256).unwrap().unwrap(), part);
            unique.insert(chunk.sha256, chunk.size);
        }
    }
    logical += unique
        .values()
        .map(|size| u64::from(*size) + 32)
        .sum::<u64>();
    let usage = cold.cache_usage().unwrap();
    assert_eq!(usage.chunk_rows, unique.len() as u64);
    assert_eq!(usage.manifest_rows, expected.len() as u64);
    assert_eq!(usage.logical_bytes, logical);
}
#[test]
fn fresh_stable_inputs_preserve_manifest_payload_and_cold_cache_equivalence() {
    let root = tempfile::tempdir().unwrap();
    let old_path = root.path().join("legacy.sqlite");
    let new_path = root.path().join("batched.sqlite");
    let old = CellStoreV1::open(&old_path, config(32)).unwrap();
    let new = CellStoreV1::open(&new_path, config(32)).unwrap();
    let mut expected = Vec::new();
    let shared = bytes(4, CHUNK);
    let mut repeated = shared.clone();
    repeated.extend_from_slice(&shared);
    repeated.extend_from_slice(&bytes(5, 37));
    for (i, payload) in [
        bytes(1, 37),
        bytes(2, CHUNK),
        bytes(3, 8 * CHUNK + 37),
        repeated,
    ]
    .into_iter()
    .enumerate()
    {
        let input = root.path().join(format!("fresh-{i}.bin"));
        fs::write(&input, &payload).unwrap();
        let truth = oracle(&payload);
        let legacy = old.pack_file(&input, context(), CHUNK as u32).unwrap();
        let batched = new
            .pack_file_batched_16k_until(
                &input,
                context(),
                Instant::now() + Duration::from_secs(10),
            )
            .unwrap();
        assert_eq!(legacy.encode(), truth.encode());
        assert_eq!(batched.encode(), truth.encode());
        assert_eq!(batched.id(), truth.id());
        assert_eq!(fs::read(input).unwrap(), payload);
        expected.push((payload, truth));
    }
    assert_eq!(old.cache_usage().unwrap(), new.cache_usage().unwrap());
    drop(old);
    drop(new);
    cold_verify(&old_path, &expected, root.path(), "legacy");
    cold_verify(&new_path, &expected, root.path(), "batch");
}
#[test]
fn original_deadline_and_invalid_inputs_refuse_before_cache_publication() {
    let root = tempfile::tempdir().unwrap();
    let input = root.path().join("input.bin");
    fs::write(&input, bytes(1, 37)).unwrap();
    let store = CellStoreV1::open(&root.path().join("fresh.sqlite"), config(32)).unwrap();
    let before = store.cache_usage().unwrap();
    for deadline in [
        Instant::now() - Duration::from_secs(1),
        Instant::now() + Duration::from_secs(61),
    ] {
        assert!(store
            .pack_file_batched_16k_until(&input, context(), deadline)
            .is_err());
        assert_eq!(store.cache_usage().unwrap(), before);
    }
    let mut invalid_context = context();
    invalid_context.family.clear();
    assert!(store
        .pack_file_batched_16k_until(
            &input,
            invalid_context,
            Instant::now() + Duration::from_secs(10)
        )
        .is_err());
    fs::write(&input, []).unwrap();
    assert!(store
        .pack_file_batched_16k_until(&input, context(), Instant::now() + Duration::from_secs(10))
        .is_err());
    assert_eq!(store.cache_usage().unwrap(), before);
}
#[test]
fn quota_rolls_back_only_failing_batch_never_publishes_incomplete_manifest() {
    let root = tempfile::tempdir().unwrap();
    let payload = bytes(9, 8 * CHUNK + 37);
    let expected = oracle(&payload);
    let input = root.path().join("input.bin");
    fs::write(&input, &payload).unwrap();
    for (quota, retained) in [(7, 0), (8, 8)] {
        let db = root.path().join(format!("quota-{quota}.sqlite"));
        let store = CellStoreV1::open(&db, config(quota)).unwrap();
        assert!(store
            .pack_file_batched_16k_until(
                &input,
                context(),
                Instant::now() + Duration::from_secs(10)
            )
            .is_err());
        drop(store);
        let cold = CellStoreV1::open_read_only(&db).unwrap();
        let usage = cold.cache_usage().unwrap();
        assert_eq!(usage.chunk_rows, retained);
        assert_eq!(usage.manifest_rows, 0);
        assert_eq!(usage.logical_bytes, retained * (CHUNK as u64 + 32));
        assert!(cold.manifest(expected.id()).unwrap().is_none());
        for (i, chunk) in expected.chunks().iter().enumerate() {
            let actual = cold.chunk(chunk.sha256).unwrap();
            if i < retained as usize {
                assert_eq!(actual.unwrap(), &payload[i * CHUNK..(i + 1) * CHUNK]);
            } else {
                assert!(actual.is_none());
            }
        }
    }
}
