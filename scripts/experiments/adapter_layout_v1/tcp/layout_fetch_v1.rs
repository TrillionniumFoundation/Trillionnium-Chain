//! Bounded transfer of CPU-fitted synthetic candidate layouts over loopback.
use serde_json::json;
use sha2::{Digest, Sha256};
use std::{
    fs,
    net::TcpListener,
    path::Path,
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc,
    },
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::{
    fetch_delta_to_file, serve_cells_bounded, CellCacheConfigV4, CellChunkDeltaV1, CellContextV1,
    CellPeerLimitsV1, CellReleaseFetchLimitsV1, CellReleaseLimitsV1, CellServeLimitsV1,
    CellStoreV1,
};
const CHUNK: u64 = 16384;
const FILE: u64 = 65 * CHUNK;
const MAX: u64 = 70;
fn config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 32 * 1024 * 1024,
        max_logical_bytes: 16 * 1024 * 1024,
        max_chunk_rows: 256,
        max_manifest_rows: 8,
    }
}
fn ctx(parent: [u8; 32], profile: u8) -> CellContextV1 {
    CellContextV1 {
        family: "layout-trial-v1".into(),
        base: [1; 32],
        parent,
        tokenizer: [3; 32],
        layout: [profile; 32],
        runtime: [5; 32],
    }
}
fn trial(root: &Path, i: usize, factored: bool) {
    let layout = if factored { "factored" } else { "folded" };
    let target_file = root.join(format!("{i}-{layout}"));
    let expected = fs::read(&target_file).unwrap();
    assert_eq!(expected.len(), FILE as usize);
    let h: [u8; 32] = Sha256::digest(&expected).into();
    let tmp = tempfile::tempdir().unwrap();
    let client_path = tmp.path().join("cache.sqlite");
    let client = CellStoreV1::open(&client_path, config()).unwrap();
    let base = client
        .pack_file(&root.join("parent"), ctx([2; 32], 7), CHUNK as u32)
        .unwrap();
    let source = tempfile::tempdir().unwrap();
    let origin_path = source.path().join("origin.sqlite");
    let origin = CellStoreV1::open(&origin_path, config()).unwrap();
    let target = origin
        .pack_file(
            &target_file,
            ctx(base.id(), if factored { 8 } else { 9 }),
            CHUNK as u32,
        )
        .unwrap();
    assert_eq!(target.payload_sha256(), h);
    let delta = CellChunkDeltaV1::between(&base, &target).unwrap();
    let pins = (delta.id(), base.id(), target.id());
    let wire = delta.encode();
    drop(origin);
    drop(client);
    let client = CellStoreV1::open(&client_path, config()).unwrap();
    let decoded = CellChunkDeltaV1::decode(&wire).unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let addr = listener.local_addr().unwrap();
    let stop = Arc::new(AtomicBool::new(false));
    let done = stop.clone();
    let request_timeout = Duration::from_secs(2);
    let overall_timeout = Duration::from_secs(15);
    let cap = MAX * (CHUNK + 9);
    let server = thread::spawn(move || {
        serve_cells_bounded(
            &listener,
            &origin_path,
            &done,
            CellServeLimitsV1 {
                request_timeout,
                overall_timeout,
                max_workers: 4,
                max_connections: MAX,
                max_response_bytes: cap,
            },
        )
    });
    let limits = CellReleaseFetchLimitsV1 {
        peer: CellPeerLimitsV1 {
            request_timeout,
            overall_timeout,
            max_cell_bytes: FILE,
            parallelism: 1,
            max_connections: MAX,
            max_response_bytes: cap,
        },
        release: CellReleaseLimitsV1 {
            max_payload_bytes: 2 * FILE,
            max_chunks: 130,
            deadline: Instant::now() + overall_timeout,
        },
    };
    let out = tmp.path().join("fetched");
    let begin = Instant::now();
    let fetched = fetch_delta_to_file(&client, &decoded, pins, &[addr], limits, &out);
    let elapsed = begin.elapsed().as_micros();
    stop.store(true, Ordering::Relaxed);
    let sent = server.join().unwrap().unwrap();
    let (plan, report) = fetched.unwrap();
    let need = if factored { 1u64 } else { 64u64 };
    assert_eq!(plan.new_chunks, need);
    assert_eq!(plan.reused_chunks, 65 - need);
    assert_eq!(plan.new_bytes, need * CHUNK);
    assert_eq!(plan.reused_bytes, (65 - need) * CHUNK);
    assert_eq!(report.cached_chunks, (65 - need) as usize);
    assert_eq!(report.downloaded_chunks, need as usize);
    assert_eq!(report.downloaded_bytes, need * CHUNK);
    assert_eq!(report.received_response_bytes, need * (CHUNK + 9));
    assert_eq!(report.connection_attempts, need);
    assert_eq!(report.rejected_responses, 0);
    assert_eq!(report.manifest_id, target.id());
    assert_eq!(report.payload_sha256, h);
    assert_eq!(report.supplying_peers.len(), 1);
    assert!(report.supplying_peers.contains(&addr));
    assert_eq!(sent.accepted_connections, need);
    assert_eq!(sent.completed_requests, need);
    assert_eq!(sent.overloaded_connections, 0);
    assert_eq!(sent.sent_response_bytes, report.received_response_bytes);
    assert_eq!(fs::read(&out).unwrap(), expected);
    drop(client);
    source.close().unwrap();
    fs::remove_file(&out).unwrap();
    let cold = CellStoreV1::open_read_only(&client_path).unwrap();
    let pinned = cold.manifest(pins.2).unwrap().unwrap();
    cold.verify_complete(&base).unwrap();
    cold.verify_complete(&pinned).unwrap();
    let output = root.join(format!("read-{i}-{layout}"));
    assert!(!output.exists());
    cold.materialize(&pinned, &output).unwrap();
    assert_eq!(fs::read(output).unwrap(), expected);
    println!(
        "CELLTCP{}",
        json!({"i":i,"layout":layout,"target":hex::encode(h),"cold_equal":true,
 "downloaded":report.downloaded_bytes,"received":report.received_response_bytes,"served":sent.sent_response_bytes,
 "connections":report.connection_attempts,"delta_bytes":wire.len(),"elapsed_us":elapsed,"manifest":hex::encode(pins.2)})
    );
}
#[test]
fn replay_both_layouts() {
    let dir = std::env::var_os("TRNM_LAYOUT_EXPERIMENT").unwrap();
    let root = Path::new(&dir);
    for i in 0..32 {
        // Both conditions rotate order on alternate seeds.
        let first = i % 4 == 0 || i % 4 == 3;
        trial(root, i, first);
        trial(root, i, !first);
    }
}
