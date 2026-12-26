//! Matched synthetic localhost measurements. Only native cold fetch through
//! publication is timed. Server startup, post-fetch byte comparison, shutdown
//! and all model operations are outside the timing interval.
use serde_json::json;
use std::{
    fs,
    net::TcpListener,
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc, Arc,
    },
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::{
    fetch_cell_persistent_rarest_first_to_file, fetch_cell_persistent_to_file, fetch_cell_to_file,
    serve_cells_bounded_with_ready, serve_cells_persistent_rarest_first_with_ready,
    serve_cells_persistent_with_ready, CellCacheConfigV4, CellContextV1, CellPeerLimitsV1,
    CellPersistentPeerLimitsV2, CellPersistentServeLimitsV2, CellServeLimitsV1, CellStoreV1,
};

const ORDER: [[u8; 3]; 6] = [
    [1, 2, 3],
    [1, 3, 2],
    [2, 1, 3],
    [2, 3, 1],
    [3, 1, 2],
    [3, 2, 1],
];
const SHORT: Duration = Duration::from_secs(3);
const LONG: Duration = Duration::from_secs(10);

fn run(profile: u8, chunk_size: u32, round: usize, payload: &[u8]) {
    let directory = tempfile::tempdir().unwrap();
    let source = directory.path().join("source.db");
    let input = directory.path().join("input");
    let output = directory.path().join("output");
    let config = CellCacheConfigV4 {
        max_database_bytes: 8 << 20,
        max_logical_bytes: 4 << 20,
        max_chunk_rows: 128,
        max_manifest_rows: 16,
    };
    fs::write(&input, payload).unwrap();
    let store = CellStoreV1::open(&source, config).unwrap();
    let context = CellContextV1 {
        family: "synthetic-cold-profile".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime: [5; 32],
    };
    let expected = store.pack_file(&input, context, chunk_size).unwrap();
    drop(store);
    let target = CellStoreV1::open(&directory.path().join("destination.db"), config).unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let peers = [listener.local_addr().unwrap()];
    let stop = Arc::new(AtomicBool::new(false));
    let shutdown = Arc::clone(&stop);
    let (sender, receiver) = mpsc::channel();
    let worker = thread::spawn(move || {
        let ready = || {
            sender.send(()).unwrap();
            Ok(())
        };
        let serving = CellServeLimitsV1 {
            request_timeout: SHORT,
            overall_timeout: LONG,
            max_workers: 4,
            max_connections: 64,
            max_response_bytes: 2 << 20,
        };
        let persistent = CellPersistentServeLimitsV2 {
            serving,
            max_requests: 64,
            max_requests_per_connection: 32,
        };
        match profile {
            1 => serve_cells_bounded_with_ready(&listener, &source, &shutdown, serving, &ready),
            2 => {
                serve_cells_persistent_with_ready(&listener, &source, &shutdown, persistent, &ready)
                    .map(|r| r.serving)
            }
            3 => serve_cells_persistent_rarest_first_with_ready(
                &listener, &source, &shutdown, persistent, &ready,
            )
            .map(|r| r.serving),
            _ => unreachable!(),
        }
    });
    receiver.recv_timeout(LONG).unwrap();
    let peer = CellPeerLimitsV1 {
        request_timeout: SHORT,
        overall_timeout: LONG,
        max_cell_bytes: payload.len() as u64,
        parallelism: 2,
        max_connections: 64,
        max_response_bytes: 2 << 20,
    };
    let persistent = CellPersistentPeerLimitsV2 {
        peer,
        max_requests: 64,
        max_requests_per_connection: 32,
    };
    let pin = expected.id();
    let start = Instant::now();
    let result = match profile {
        1 => fetch_cell_to_file(&target, pin, &peers, peer, &output),
        2 => fetch_cell_persistent_to_file(&target, pin, &peers, persistent, &output)
            .map(|(m, r)| (m, r.fetch)),
        3 => fetch_cell_persistent_rarest_first_to_file(&target, pin, &peers, persistent, &output)
            .map(|(m, r)| (m, r.fetch)),
        _ => unreachable!(),
    };
    let elapsed = start.elapsed();
    stop.store(true, Ordering::Relaxed);
    let server = worker.join().unwrap().unwrap();
    let (actual, report) = result.unwrap();
    assert_eq!(actual, expected);
    assert_eq!(fs::read(output).unwrap(), payload);
    assert_eq!(report.downloaded_bytes, payload.len() as u64);
    assert_eq!(report.downloaded_chunks, expected.chunks().len());
    assert_eq!(report.connection_attempts, server.accepted_connections);
    assert_eq!(report.received_response_bytes, server.sent_response_bytes);
    assert_eq!(report.cached_chunks, 0);
    assert_eq!(report.rejected_responses, 0);
    println!(
        "{}",
        json!({
            "profile":profile,"chunk_bytes":chunk_size,"round":round,
            "native_fetch_publish_ns":elapsed.as_nanos(),"payload_bytes":payload.len(),
            "connections":report.connection_attempts,"responses":server.completed_requests,
            "response_bytes":server.sent_response_bytes,
        })
    );
}

fn main() {
    let payload: Vec<_> = (0..262144usize)
        .map(|i| ((i * 17 + i / 16384) % 251) as u8)
        .collect();
    // Twelve repetitions per cell of the 2 x 3 matrix. Each profile occupies
    // each order position equally, alternating the first chunk size by round.
    let round: usize = std::env::args().nth(1).expect("one round").parse().unwrap();
    assert!(round < 12);
    {
        let sizes = if round % 2 == 0 {
            [16384, 65536]
        } else {
            [65536, 16384]
        };
        for chunk_size in sizes {
            for profile in ORDER[round % ORDER.len()] {
                run(profile, chunk_size, round, &payload);
            }
        }
    }
}
