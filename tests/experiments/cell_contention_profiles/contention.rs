//! One ready loopback service and four simultaneous cold native Cell clients.
//! Arm selection and ordering live in run.py. All protocol calls are public.
use serde_json::json;
use std::{
    fs,
    net::TcpListener,
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc, Arc, Barrier,
    },
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::{
    fetch_cell_persistent_rarest_first_to_file, fetch_cell_persistent_to_file,
    serve_cells_persistent_rarest_first_with_ready, serve_cells_persistent_with_ready,
    CellCacheConfigV4, CellContextV1, CellErrorV1, CellPeerLimitsV1, CellPersistentPeerLimitsV2,
    CellPersistentServeLimitsV2, CellServeLimitsV1, CellStoreV1,
};

const CLIENTS: usize = 4;
const CHUNK: usize = 16384;
const FULL: u64 = 2 << 20;
const LIMITED: u64 = 3 * 263119;
const CONDITIONS: [(usize, u64); 3] = [(2, FULL), (4, FULL), (4, LIMITED)];
const ORDER: [[usize; 3]; 6] = [
    [0, 1, 2],
    [0, 2, 1],
    [1, 0, 2],
    [1, 2, 0],
    [2, 0, 1],
    [2, 1, 0],
];
const SHORT: Duration = Duration::from_secs(3);
const LONG: Duration = Duration::from_secs(10);

fn trial(round: usize, profile: u8, workers: usize, budget: u64, payload: &[u8]) {
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path();
    let source = root.join("source.db");
    let input = root.join("input");
    let config = CellCacheConfigV4 {
        max_database_bytes: 8 << 20,
        max_logical_bytes: 4 << 20,
        max_chunk_rows: 128,
        max_manifest_rows: 128,
    };
    fs::write(&input, payload).unwrap();
    let store = CellStoreV1::open(&source, config).unwrap();
    let expected = store
        .pack_file(
            &input,
            CellContextV1 {
                family: "synthetic-cold-profile".into(),
                base: [1; 32],
                parent: [2; 32],
                tokenizer: [3; 32],
                layout: [4; 32],
                runtime: [5; 32],
            },
            CHUNK as u32,
        )
        .unwrap();
    drop(store);
    assert_eq!(expected.chunks().len(), 16);
    assert_eq!(expected.encode().len() + 9, 820);
    let pin = expected.id();
    let targets: Vec<_> = (0..CLIENTS)
        .map(|id| {
            let path = root.join(format!("receiver-{id}.db"));
            let output = root.join(format!("published-{id}"));
            let cache = CellStoreV1::open(&path, config).unwrap();
            (id, cache, path, output)
        })
        .collect();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let peers = [listener.local_addr().unwrap()];
    let stop = Arc::new(AtomicBool::new(false));
    let shutdown = Arc::clone(&stop);
    let (sender, receiver) = mpsc::channel();
    let service = thread::spawn(move || {
        let ready = || {
            sender.send(()).unwrap();
            Ok(())
        };
        let limits = CellPersistentServeLimitsV2 {
            serving: CellServeLimitsV1 {
                request_timeout: SHORT,
                overall_timeout: LONG,
                max_workers: workers,
                max_connections: 64,
                max_response_bytes: budget,
            },
            // Four complete sessions need up to 72 frames plus idle read slots.
            max_requests: 128,
            max_requests_per_connection: 32,
        };
        if profile == 2 {
            serve_cells_persistent_with_ready(&listener, &source, &shutdown, limits, &ready)
        } else {
            serve_cells_persistent_rarest_first_with_ready(
                &listener, &source, &shutdown, limits, &ready,
            )
        }
    });
    receiver.recv_timeout(LONG).unwrap();
    let limits = CellPersistentPeerLimitsV2 {
        peer: CellPeerLimitsV1 {
            request_timeout: SHORT,
            overall_timeout: LONG,
            max_cell_bytes: payload.len() as u64,
            parallelism: 2,
            max_connections: 64,
            max_response_bytes: FULL,
        },
        max_requests: 64,
        max_requests_per_connection: 32,
    };
    let barrier = Barrier::new(CLIENTS);
    let gate = &barrier;
    let origin = Instant::now();
    let results = thread::scope(|scope| {
        let mut jobs = Vec::new();
        for (id, cache, path, output) in targets {
            jobs.push(scope.spawn(move || {
                gate.wait();
                let start = Instant::now();
                let result = if profile == 2 {
                    fetch_cell_persistent_to_file(&cache, pin, &peers, limits, &output)
                } else {
                    fetch_cell_persistent_rarest_first_to_file(&cache, pin, &peers, limits, &output)
                };
                let elapsed = start.elapsed().as_nanos();
                let offset = start.duration_since(origin).as_nanos();
                (id, cache, path, output, offset, elapsed, result)
            }));
        }
        jobs.into_iter()
            .map(|job| job.join().unwrap())
            .collect::<Vec<_>>()
    });
    stop.store(true, Ordering::Relaxed);
    let report = service.join().unwrap().unwrap();
    let server = report.serving;
    assert!(server.sent_response_bytes <= budget);
    assert!(server.overloaded_connections <= server.accepted_connections);
    assert!(server.accepted_connections <= 64);
    assert!(server.peak_active_workers <= workers);
    assert!(server.completed_requests <= report.request_attempts);
    assert!(report.request_attempts <= 128);
    let first = results.iter().map(|entry| entry.4).min().unwrap();
    let mut clients = Vec::new();
    let mut accounted = 0;
    for (id, cache, path, output, offset, elapsed, result) in results {
        drop(cache);
        // A failed fetch has no native client report. Audit the bytes committed
        // to its own cold cache independently of the publication outcome.
        let readback = CellStoreV1::open_read_only(&path).unwrap();
        let manifest = readback.manifest(pin).unwrap();
        if let Some(actual) = &manifest {
            assert_eq!(actual, &expected);
        }
        let mut chunks = 0_u64;
        for (chunk, original) in expected.chunks().iter().zip(payload.chunks_exact(CHUNK)) {
            if let Some(bytes) = readback.chunk(chunk.sha256).unwrap() {
                assert_eq!(bytes, original);
                chunks += 1;
            }
        }
        let (outcome, receipt) = match result {
            Ok((actual, paid)) => {
                assert_eq!(actual, expected);
                assert_eq!(fs::read(&output).unwrap(), payload);
                assert!(manifest.is_some());
                assert_eq!(chunks, 16);
                let fetch = paid.fetch;
                assert_eq!(fetch.cached_chunks, 0);
                assert_eq!(fetch.downloaded_bytes, payload.len() as u64);
                assert_eq!(fetch.downloaded_chunks, 16);
                assert_eq!(fetch.manifest_id, pin);
                assert_eq!(fetch.payload_sha256, expected.payload_sha256());
                accounted += fetch.received_response_bytes;
                (
                    "published",
                    json!({
                        "rx":fetch.received_response_bytes,
                        "dials":fetch.connection_attempts,
                        "requests":paid.request_attempts,
                        "rejected":fetch.rejected_responses,
                    }),
                )
            }
            Err(error) => {
                assert!(!output.try_exists().unwrap());
                accounted += u64::from(manifest.is_some()) * 820 + chunks * (CHUNK as u64 + 9);
                let reason = match error {
                    CellErrorV1::Unavailable => "unavailable",
                    CellErrorV1::Io(_) => "io",
                    CellErrorV1::ResponseByteBudgetExhausted { .. } => "local_budget",
                    other => panic!("unexpected client result {other:?}"),
                };
                (reason, json!(null))
            }
        };
        clients.push(json!({
            "id":id,"start_ns":offset-first,"elapsed_ns":elapsed,
            "result":outcome,"manifest":manifest.is_some(),"chunks":chunks,
            "receipt":receipt,
        }));
    }
    assert!(accounted <= server.sent_response_bytes);
    println!(
        "{}",
        json!({
            "round":round,"profile":profile,"workers":workers,"budget":budget,
            "accepted":server.accepted_connections,"overloaded":server.overloaded_connections,
            "peak":server.peak_active_workers,"read_slots":report.request_attempts,
            "completed":server.completed_requests,"sent":server.sent_response_bytes,
            "clients":clients,
        })
    );
}

fn main() {
    let round: usize = std::env::args().nth(1).expect("one round").parse().unwrap();
    assert!(round < 12);
    let payload: Vec<_> = (0..262144usize)
        .map(|i| ((i * 17 + i / CHUNK) % 251) as u8)
        .collect();
    let profiles = if round % 2 == 0 { [2, 3] } else { [3, 2] };
    for profile in profiles {
        for index in ORDER[(round / 2 + 1) % 6] {
            let (workers, budget) = CONDITIONS[index];
            trial(round, profile, workers, budget, &payload);
        }
    }
}
