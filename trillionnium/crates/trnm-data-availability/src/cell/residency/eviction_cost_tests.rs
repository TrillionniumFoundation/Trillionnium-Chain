//! Exact cache-backed byte lifecycle and explicit resident-state cost observations.
//! These payloads are deterministic byte fixtures, not trained model checkpoints.

use std::{collections::BTreeSet, hint::black_box, time::Duration};

use super::*;
use crate::cell::{CellCacheConfigV4, CellChunkV1, CellClosureFileV1, CellContextV1};

const CHUNK_BYTES: usize = 16_384;

fn deadline() -> Instant {
    Instant::now() + Duration::from_secs(120)
}

fn cache_config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 128 * 1024 * 1024,
        max_logical_bytes: 96 * 1024 * 1024,
        max_chunk_rows: 32_768,
        max_manifest_rows: 32_768,
    }
}

fn pool_config() -> CellResidencyConfigV1 {
    CellResidencyConfigV1 {
        max_resident_bytes: 96 * 1024 * 1024,
        max_resident_closures: 4096,
        max_chunk_references: 32_768,
    }
}

struct ByteFixture {
    closure: CellReleaseClosureV1,
    expected: CellLoaderContextV1,
    payloads: Vec<Vec<u8>>,
}

impl ByteFixture {
    fn new(store: &CellStoreV1, identity: u64, payloads: Vec<Vec<u8>>) -> Self {
        let mut parent = [0x31; 32];
        parent[..8].copy_from_slice(&identity.to_be_bytes());
        let context = CellContextV1 {
            family: "resident-eviction-byte-controls-v1".into(),
            base: [0x32; 32],
            parent,
            tokenizer: [0x33; 32],
            layout: [0x34; 32],
            runtime: [0x35; 32],
        };
        let mut files = Vec::new();
        let mut references = 0;
        for (index, bytes) in payloads.iter().enumerate() {
            let chunks: Vec<_> = bytes
                .chunks(CHUNK_BYTES)
                .map(|chunk| CellChunkV1 {
                    size: chunk.len() as u32,
                    sha256: Sha256::digest(chunk).into(),
                })
                .collect();
            references += chunks.len();
            let manifest = CellManifestV1::new(
                context.clone(),
                bytes.len() as u64,
                Sha256::digest(bytes).into(),
                CHUNK_BYTES as u32,
                chunks,
            )
            .unwrap();
            store
                .put_manifest(manifest.id(), &manifest.encode())
                .unwrap();
            for (chunk, bytes) in manifest.chunks().iter().zip(bytes.chunks(CHUNK_BYTES)) {
                store.put_chunk(chunk, bytes).unwrap();
            }
            files.push(CellClosureFileV1 {
                path: format!("weight-{index:03}.bin"),
                role: CellFileRoleV1::Base,
                manifest: manifest.id(),
                payload_sha256: manifest.payload_sha256(),
                payload_bytes: manifest.size(),
                dependencies: vec![],
            });
        }
        let roots = (0..files.len()).map(|index| index as u16).collect();
        let closure =
            CellReleaseClosureV1::new(context, identity + 1, [0x36; 32], roots, files).unwrap();
        let expected = CellLoaderContextV1 {
            closure_id: closure.id(),
            context: closure.release().context().clone(),
            selected_generation: closure.selected_generation(),
            loader_profile: closure.loader_profile(),
            required_roles: vec![CellFileRoleV1::Base],
            max_payload_bytes: payloads.iter().map(|bytes| bytes.len() as u64).sum(),
            max_chunks: references as u64,
        };
        Self {
            closure,
            expected,
            payloads,
        }
    }

    fn prepare(&self, pool: &mut CellResidencyV1, store: &CellStoreV1) {
        pool.prepare_cached(
            store,
            &self.closure,
            &self.expected,
            deadline(),
            &AtomicBool::new(false),
        )
        .unwrap();
    }

    fn verify_bytes(&self, pool: &CellResidencyV1) {
        pool.with_local(&self.expected, deadline(), |view| {
            let actual: Vec<Vec<u8>> = view
                .files()
                .iter()
                .map(|file| file.chunks().flatten().copied().collect())
                .collect();
            assert_eq!(actual, self.payloads);
        })
        .unwrap();
    }
}

fn expected_usage(fixtures: &[ByteFixture], live: &[bool]) -> CellResidencyUsageV1 {
    // Independent oracle from the original exact fixture bytes, not resident
    // keys, reference counts or the eviction implementation.
    let mut unique = BTreeSet::<Vec<u8>>::new();
    let mut references = 0;
    let mut resident_closures = 0;
    for (fixture, present) in fixtures.iter().zip(live) {
        if !present {
            continue;
        }
        resident_closures += 1;
        for payload in &fixture.payloads {
            for chunk in payload.chunks(CHUNK_BYTES) {
                unique.insert(chunk.to_vec());
                references += 1;
            }
        }
    }
    CellResidencyUsageV1 {
        unique_payload_bytes: unique.iter().map(|bytes| bytes.len() as u64).sum(),
        unique_chunks: unique.len(),
        resident_closures,
        chunk_references: references,
    }
}

#[test]
fn eviction_repeated_chunks_and_cross_file_sharing_release_only_last_owner() {
    let directory = tempfile::tempdir().unwrap();
    let store = CellStoreV1::open(&directory.path().join("cache.sqlite"), cache_config()).unwrap();
    let shared = vec![0x51; CHUNK_BYTES];
    let fixtures = vec![
        ByteFixture::new(
            &store,
            1,
            vec![
                [shared.clone(), shared.clone(), vec![0x52; 19]].concat(),
                [shared.clone(), vec![0x53; 23]].concat(),
            ],
        ),
        ByteFixture::new(&store, 2, vec![[shared.clone(), vec![0x54; 29]].concat()]),
        ByteFixture::new(&store, 3, vec![vec![0x55; 31]]),
    ];
    let mut pool = CellResidencyV1::new(pool_config()).unwrap();
    let mut live = vec![true; fixtures.len()];
    for fixture in &fixtures {
        fixture.prepare(&mut pool, &store);
    }
    assert_eq!(pool.usage(), expected_usage(&fixtures, &live));
    for index in [0, 2, 1] {
        pool.evict(fixtures[index].closure.id()).unwrap();
        live[index] = false;
        assert_eq!(pool.usage(), expected_usage(&fixtures, &live));
        for (fixture, present) in fixtures.iter().zip(&live) {
            if *present {
                fixture.verify_bytes(&pool);
            }
        }
        assert!(pool.evict(fixtures[index].closure.id()).is_err());
        assert_eq!(pool.usage(), expected_usage(&fixtures, &live));
    }
    assert_eq!(pool.usage(), CellResidencyUsageV1::default());
    // Re-admission gets exactly one fresh charge for every distinct live chunk.
    fixtures[0].prepare(&mut pool, &store);
    live[0] = true;
    assert_eq!(pool.usage(), expected_usage(&fixtures, &live));
    fixtures[0].verify_bytes(&pool);
}

#[test]
fn eviction_mixed_order_churn_matches_original_byte_inventory_and_preserves_pins() {
    let directory = tempfile::tempdir().unwrap();
    let store = CellStoreV1::open(&directory.path().join("cache.sqlite"), cache_config()).unwrap();
    let fixtures: Vec<_> = (0_u64..32)
        .map(|identity| {
            let common = vec![(identity % 4) as u8 + 1; CHUNK_BYTES];
            let unique = vec![identity as u8 + 41; 97];
            ByteFixture::new(
                &store,
                identity,
                vec![[common.clone(), common, unique].concat()],
            )
        })
        .collect();
    let mut pool = CellResidencyV1::new(pool_config()).unwrap();
    let mut live = vec![true; fixtures.len()];
    for fixture in &fixtures {
        fixture.prepare(&mut pool, &store);
    }
    let running = AtomicBool::new(false);
    let first = pool
        .select_local(None, &fixtures[0].expected, deadline(), &running)
        .unwrap();
    pool.pin_hot(&fixtures[1].expected).unwrap();
    let before = pool.usage();
    assert!(pool.evict(fixtures[0].closure.id()).is_err());
    assert!(pool.evict(fixtures[1].closure.id()).is_err());
    assert_eq!(pool.usage(), before);
    pool.unpin_hot(fixtures[1].closure.id()).unwrap();
    let selected = pool
        .select_local(Some(first), &fixtures[31].expected, deadline(), &running)
        .unwrap();
    for step in 0..31 {
        let index = (step * 7) % 31;
        pool.evict(fixtures[index].closure.id()).unwrap();
        live[index] = false;
        assert_eq!(pool.usage(), expected_usage(&fixtures, &live));
        fixtures[31].verify_bytes(&pool);
        assert_eq!(pool.selection(), Some(selected));
    }
    fixtures[0].prepare(&mut pool, &store);
    live[0] = true;
    pool.select_local(Some(selected), &fixtures[0].expected, deadline(), &running)
        .unwrap();
    pool.evict(fixtures[31].closure.id()).unwrap();
    live[31] = false;
    assert_eq!(pool.usage(), expected_usage(&fixtures, &live));
    fixtures[0].verify_bytes(&pool);
}

#[test]
#[ignore = "explicit cache-backed state-size observation; no timing threshold or production claim"]
fn residency_state_size_cost_observation() {
    let directory = tempfile::tempdir().unwrap();
    let cache_path = directory.path().join("cache.sqlite");
    let store = CellStoreV1::open(&cache_path, cache_config()).unwrap();
    let setup_start = Instant::now();
    let fixtures: Vec<_> = (0_u64..4096)
        .map(|identity| {
            let mut payload = vec![0x68; 8192];
            payload[..8].copy_from_slice(&identity.to_be_bytes());
            ByteFixture::new(&store, identity, vec![payload])
        })
        .collect();
    let setup_ns = setup_start.elapsed().as_nanos();
    let cache_usage = store.cache_usage().unwrap();
    // Make every measured preparation read an already committed SQLite image.
    // This is a cold RAM pool, not an OS page-cache flush or a network fetch.
    drop(store);
    let store = CellStoreV1::open_read_only(&cache_path).unwrap();
    let running = AtomicBool::new(false);
    for count in [64, 256, 1024, 4096] {
        let mut pool = CellResidencyV1::new(pool_config()).unwrap();
        let fill_start = Instant::now();
        for fixture in &fixtures[..count] {
            fixture.prepare(&mut pool, &store);
        }
        let fill_ns = fill_start.elapsed().as_nanos();
        let expected_usage = pool.usage();
        let anchor = pool
            .select_local(None, &fixtures[0].expected, deadline(), &running)
            .unwrap();
        let target = &fixtures[count - 1];
        let mut rounds = Vec::new();
        let mut current = anchor;
        // Every round returns to the same complete pool and same selected anchor.
        // Intervals are recorded in actual execution order on this one thread.
        for round in 0..31 {
            let cutoff = deadline();
            let start = Instant::now();
            pool.evict(target.closure.id()).unwrap();
            let evicted = Instant::now();
            pool.prepare_cached(&store, &target.closure, &target.expected, cutoff, &running)
                .unwrap();
            let admitted = Instant::now();
            let selected = pool
                .select_local(Some(current), &target.expected, cutoff, &running)
                .unwrap();
            let switched = Instant::now();
            current = pool
                .select_local(Some(selected), &fixtures[0].expected, cutoff, &running)
                .unwrap();
            let returned = Instant::now();
            assert_eq!(pool.usage(), expected_usage);
            // Verify actual bytes outside the measured execution interval.
            target.verify_bytes(&pool);
            rounds.push(serde_json::json!({
                "round": round,
                "evict_ns": evicted.duration_since(start).as_nanos(),
                "cache_read_validate_admit_ns": admitted.duration_since(evicted).as_nanos(),
                "select_target_ns": switched.duration_since(admitted).as_nanos(),
                "select_anchor_ns": returned.duration_since(switched).as_nanos(),
                "total_ns": returned.duration_since(start).as_nanos(),
            }));
            black_box(&pool);
        }
        println!(
            "RESIDENCY_COST {}",
            serde_json::json!({
                "profile": "sqlite-cache-ram-selection-eviction-v1",
                "resident_closures": count,
                "resident_unique_chunks": expected_usage.unique_chunks,
                "resident_payload_bytes": expected_usage.unique_payload_bytes,
                "evicted_chunk_references": 1,
                "fixture_payload_bytes": 8192,
                "setup_ns": setup_ns,
                "fill_ns": fill_ns,
                "cache_chunk_rows": cache_usage.chunk_rows,
                "cache_manifest_rows": cache_usage.manifest_rows,
                "cache_logical_bytes": cache_usage.logical_bytes,
                "resource_order": ["RAM eviction", "SQLite read and validation plus RAM admission", "RAM select target", "RAM select anchor"],
                "network_fetches": 0,
                "model_forward_calls": 0,
                "rounds": rounds,
            })
        );
    }
}

#[test]
#[ignore = "explicit sparse/dense/repeated byte-lifecycle observation; no timing threshold"]
fn residency_eviction_shape_cost_observation() {
    for (name, unique_chunks, target_references, mode) in [
        ("sparse-shared", 1024, 1, 0),
        ("medium-shared", 1024, 64, 0),
        ("dense-shared", 1024, 1024, 0),
        ("sparse-unshared", 1024, 1, 1),
        ("medium-unshared", 1024, 64, 1),
        ("dense-unshared", 1024, 1023, 1),
        ("repeated-with-background", 1024, 1024, 2),
        ("repeated-one-live-key", 1, 4096, 2),
    ] {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("cache.sqlite");
        let store = CellStoreV1::open(&path, cache_config()).unwrap();
        let payload = |index: usize| {
            let mut bytes = vec![0x69; CHUNK_BYTES];
            bytes[..8].copy_from_slice(&(index as u64).to_be_bytes());
            bytes
        };
        let background_start = if mode == 1 { target_references } else { 0 };
        let background = ByteFixture::new(
            &store,
            50_000,
            vec![(background_start..unique_chunks)
                .flat_map(payload)
                .collect()],
        );
        let target = ByteFixture::new(
            &store,
            50_001,
            vec![(0..target_references)
                .flat_map(|index| payload(if mode == 2 { 0 } else { index }))
                .collect()],
        );
        drop(store);
        let store = CellStoreV1::open_read_only(&path).unwrap();
        let mut pool = CellResidencyV1::new(pool_config()).unwrap();
        background.prepare(&mut pool, &store);
        target.prepare(&mut pool, &store);
        let before = pool.usage();
        assert_eq!(before.unique_chunks, unique_chunks);
        let running = AtomicBool::new(false);
        let mut selected = pool
            .select_local(None, &background.expected, deadline(), &running)
            .unwrap();
        let mut rounds = Vec::new();
        for round in 0..7 {
            let cutoff = deadline();
            let start = Instant::now();
            pool.evict(target.closure.id()).unwrap();
            let evicted = Instant::now();
            let after_evict = pool.usage();
            pool.prepare_cached(&store, &target.closure, &target.expected, cutoff, &running)
                .unwrap();
            let admitted = Instant::now();
            let target_selection = pool
                .select_local(Some(selected), &target.expected, cutoff, &running)
                .unwrap();
            let switched = Instant::now();
            selected = pool
                .select_local(
                    Some(target_selection),
                    &background.expected,
                    cutoff,
                    &running,
                )
                .unwrap();
            let returned = Instant::now();
            assert_eq!(pool.usage(), before);
            assert_eq!(after_evict.resident_closures, 1);
            let released = if mode == 1 { target_references } else { 0 };
            assert_eq!(after_evict.unique_chunks, before.unique_chunks - released);
            assert_eq!(
                after_evict.unique_payload_bytes,
                before.unique_payload_bytes - (released * CHUNK_BYTES) as u64
            );
            target.verify_bytes(&pool);
            rounds.push(serde_json::json!({
                "round": round,
                "evict_ns": evicted.duration_since(start).as_nanos(),
                "cache_read_validate_admit_ns": admitted.duration_since(evicted).as_nanos(),
                "select_target_ns": switched.duration_since(admitted).as_nanos(),
                "select_anchor_ns": returned.duration_since(switched).as_nanos(),
                "total_ns": returned.duration_since(start).as_nanos(),
            }));
        }
        println!(
            "RESIDENCY_SHAPE_COST {}",
            serde_json::json!({
                "profile": "sparse-dense-repeated-byte-lifecycle-v1",
                "shape": name,
                "resident_unique_chunks": unique_chunks,
                "evicted_chunk_references": target_references,
                "resident_payload_bytes": before.unique_payload_bytes,
                "target_payload_bytes": target.expected.max_payload_bytes,
                "actual_key_layout_bytes": std::mem::size_of::<ChunkKey>(),
                "network_fetches": 0,
                "model_forward_calls": 0,
                "rounds": rounds,
            })
        );
    }
}
