//! Two fixed response windows on the same state, followed by offline readback.
//! Run each window in a separate process. All network and cache calls are public.
use serde_json::{json, Value};
use std::{
    fs,
    net::TcpListener,
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc, Barrier,
    },
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::{
    digest_hex, fetch_cell_persistent_rarest_first_to_file as fetch,
    serve_cells_persistent_rarest_first_with_ready as serve, CellCacheConfigV4, CellContextV1,
    CellErrorV1, CellManifestV1, CellPeerLimitsV1, CellPersistentPeerLimitsV2,
    CellPersistentServeLimitsV2, CellServeLimitsV1, CellStoreV1,
};

const CLIENTS: usize = 4;
const CHUNK: usize = 16384;
const LIMIT: u64 = 789357;
const SHORT: Duration = Duration::from_secs(3);
const LONG: Duration = Duration::from_secs(10);
const CONFIG: CellCacheConfigV4 = CellCacheConfigV4 {
    max_database_bytes: 8 << 20,
    max_logical_bytes: 4 << 20,
    max_chunk_rows: 128,
    max_manifest_rows: 128,
};

fn limits() -> CellPersistentPeerLimitsV2 {
    CellPersistentPeerLimitsV2 {
        peer: CellPeerLimitsV1 {
            request_timeout: SHORT,
            overall_timeout: LONG,
            max_cell_bytes: 262144,
            parallelism: 2,
            max_connections: 64,
            max_response_bytes: 2 << 20,
        },
        max_requests: 64,
        max_requests_per_connection: 32,
    }
}

fn cache(id: usize) -> PathBuf {
    format!("receiver-{id}.sqlite").into()
}

fn output(id: usize) -> PathBuf {
    format!("published-{id}").into()
}

fn setup(source: &Path, payload: &[u8]) {
    fs::create_dir("provider").unwrap();
    let input = Path::new("provider/input");
    fs::write(input, payload).unwrap();
    let store = CellStoreV1::open(source, CONFIG).unwrap();
    let m = store
        .pack_file(
            input,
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
    fs::write("manifest", m.encode()).unwrap();
    for id in 0..CLIENTS {
        assert!(!cache(id).exists() && !output(id).exists());
        drop(CellStoreV1::open(&cache(id), CONFIG).unwrap());
    }
}

// Bits 0..15 are verified chunks, bit 16 is the manifest, bit 17 is publication.
fn inspect(m: &CellManifestV1, payload: &[u8]) -> [u32; CLIENTS] {
    std::array::from_fn(|id| {
        let store = CellStoreV1::open_read_only(&cache(id)).unwrap();
        let mut mask = 0;
        if let Some(saved) = store.manifest(m.id()).unwrap() {
            assert_eq!(saved, *m);
            mask |= 1 << 16;
        }
        for (n, (chunk, bytes)) in m
            .chunks()
            .iter()
            .zip(payload.chunks_exact(CHUNK))
            .enumerate()
        {
            if let Some(saved) = store.chunk(chunk.sha256).unwrap() {
                assert_eq!(saved, bytes);
                mask |= 1 << n;
            }
        }
        if output(id).try_exists().unwrap() {
            assert_eq!(mask, (1 << 17) - 1);
            assert_eq!(fs::read(output(id)).unwrap(), payload);
            store.verify_complete(m).unwrap();
            mask |= 1 << 17;
        }
        mask
    })
}

fn offline(m: &CellManifestV1, before: [u32; CLIENTS], payload: &[u8]) -> Value {
    let mut trials = Vec::new();
    for (id, mask) in before.into_iter().enumerate() {
        if mask & (1 << 17) == 0 {
            continue;
        }
        for pass in 0..2 {
            let store = CellStoreV1::open(&cache(id), CONFIG).unwrap();
            let out = PathBuf::from(format!("offline-{id}-{pass}"));
            let start = Instant::now();
            let (actual, receipt) = fetch(&store, m.id(), &[], limits(), &out).unwrap();
            let elapsed = start.elapsed().as_nanos();
            assert_eq!(actual, *m);
            assert_eq!(fs::read(out).unwrap(), payload);
            let x = receipt.fetch;
            assert_eq!(
                (x.cached_chunks, x.downloaded_chunks, x.downloaded_bytes),
                (16, 0, 0)
            );
            assert_eq!(
                (
                    x.connection_attempts,
                    receipt.request_attempts,
                    x.received_response_bytes
                ),
                (0, 0, 0)
            );
            trials.push(json!([
                id,
                pass,
                elapsed,
                x.cached_chunks,
                x.connection_attempts,
                receipt.request_attempts,
                x.received_response_bytes
            ]));
        }
    }
    assert_eq!(before, inspect(m, payload));
    json!({"state":before,"reads":trials})
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let phase: usize = args[1].parse().unwrap();
    let mask: usize = args[2].parse().unwrap();
    assert!((1..=3).contains(&phase) && mask < 16);
    let source = Path::new("provider/source.sqlite");
    let payload: Vec<_> = (0..262144usize)
        .map(|i| ((i * 17 + i / CHUNK) % 251) as u8)
        .collect();
    if phase == 1 {
        setup(source, &payload);
    }
    let m = CellManifestV1::decode(&fs::read("manifest").unwrap()).unwrap();
    let pin = m.id();
    assert_eq!(m.chunks().len(), 16);
    assert_eq!(m.encode().len(), 811);
    let before = inspect(&m, &payload);
    if phase == 3 {
        assert_eq!(mask, 0);
        assert!(!source.exists());
        println!("{}", offline(&m, before, &payload));
        return;
    }
    let origin = CellStoreV1::open_read_only(source).unwrap();
    assert_eq!(origin.manifest(pin).unwrap().as_ref(), Some(&m));
    origin.verify_complete(&m).unwrap();
    drop(origin);
    if phase == 1 {
        assert_eq!(before, [0; CLIENTS]);
        assert!((3..=4).contains(&mask.count_ones()));
    } else {
        for (id, word) in before.iter().enumerate() {
            assert_eq!(mask & (1 << id) != 0, word & (1 << 17) == 0);
        }
    }
    let targets: Vec<_> = (0..CLIENTS)
        .filter(|id| mask & (1 << id) != 0)
        .map(|id| (id, CellStoreV1::open(&cache(id), CONFIG).unwrap()))
        .collect();
    assert!(!targets.is_empty());
    let gate = Barrier::new(targets.len());
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let peers = [listener.local_addr().unwrap()];
    let stop = AtomicBool::new(false);
    let (sender, receiver) = mpsc::channel();
    let (server, wall, results) = thread::scope(|scope| {
        // The service owns the listener. Closing admission releases the socket
        // even if a client is still unwinding a failed fetch.
        let shutdown = &stop;
        let worker = scope.spawn(move || {
            let bounds = CellPersistentServeLimitsV2 {
                serving: CellServeLimitsV1 {
                    request_timeout: SHORT,
                    overall_timeout: LONG,
                    max_workers: 4,
                    max_connections: 64,
                    max_response_bytes: LIMIT,
                },
                max_requests: 128,
                max_requests_per_connection: 32,
            };
            let ready = || {
                sender.send(()).unwrap();
                Ok(())
            };
            let start = Instant::now();
            let report = serve(&listener, source, shutdown, bounds, &ready).unwrap();
            (report, start.elapsed().as_nanos())
        });
        receiver.recv_timeout(LONG).unwrap();
        let origin = Instant::now();
        let gate = &gate;
        let handles: Vec<_> = targets
            .into_iter()
            .map(|(id, store)| {
                scope.spawn(move || {
                    let path = output(id);
                    gate.wait();
                    let start = Instant::now();
                    let result = fetch(&store, pin, &peers, limits(), &path);
                    let elapsed = start.elapsed().as_nanos();
                    (
                        id,
                        store,
                        start.duration_since(origin).as_nanos(),
                        elapsed,
                        result,
                    )
                })
            })
            .collect();
        let results = handles
            .into_iter()
            .map(|h| h.join().unwrap())
            .collect::<Vec<_>>();
        stop.store(true, Ordering::Relaxed);
        let (report, wall) = worker.join().unwrap();
        (report, wall, results)
    });
    let t0 = results.iter().map(|r| r.2).min().unwrap();
    let mut clients = Vec::new();
    for (id, store, offset, elapsed, result) in results {
        drop(store);
        let (status, receipt) = match result {
            Ok((manifest, paid)) => {
                assert_eq!(manifest, m);
                assert_eq!(fs::read(output(id)).unwrap(), payload);
                let x = paid.fetch;
                let held = (before[id] & 65535).count_ones() as usize;
                assert_eq!(x.cached_chunks, held);
                assert_eq!(x.downloaded_chunks, 16 - held);
                assert_eq!(x.downloaded_bytes, ((16 - held) * CHUNK) as u64);
                (
                    "published",
                    json!({
                        "cached":x.cached_chunks,"downloaded":x.downloaded_chunks,
                        "payload":x.downloaded_bytes,"rx":x.received_response_bytes,
                        "dials":x.connection_attempts,"requests":paid.request_attempts,
                        "rejected":x.rejected_responses,
                    }),
                )
            }
            Err(error) => {
                assert!(!output(id).try_exists().unwrap());
                let class = match error {
                    CellErrorV1::Unavailable => "unavailable",
                    CellErrorV1::Io(_) => "io",
                    CellErrorV1::ResponseByteBudgetExhausted { .. } => "local_budget",
                    other => panic!("unexpected client result {other:?}"),
                };
                (class, json!(null))
            }
        };
        clients.push(
            json!({"id":id,"status":status,"start_ns":offset-t0,"elapsed_ns":elapsed,
                            "receipt":receipt}),
        );
    }
    let after = inspect(&m, &payload);
    let sent = server.serving;
    assert!(sent.sent_response_bytes <= LIMIT);
    assert!(sent.completed_requests <= server.request_attempts && server.request_attempts <= 128);
    println!(
        "{}",
        json!({
            "phase":phase,"mask":mask,"pin":digest_hex(pin),"before":before,"after":after,
            "budget":LIMIT,"workers":4,"request_ms":SHORT.as_millis(),"overall_ms":LONG.as_millis(),
            "service_ns":wall,"accepted":sent.accepted_connections,"overloaded":sent.overloaded_connections,
            "peak":sent.peak_active_workers,"read_slots":server.request_attempts,
            "completed":sent.completed_requests,"sent":sent.sent_response_bytes,"clients":clients,
        })
    );
}
