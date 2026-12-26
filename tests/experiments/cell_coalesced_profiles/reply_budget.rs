//! Public API check for actual response-byte accounting across short writes.
//! Exercise the exact header and payload boundaries, using loopback TCP only.
use std::{
    fs,
    io::{Read, Write},
    net::{Shutdown, TcpListener, TcpStream},
    sync::atomic::AtomicBool,
    thread,
    time::Duration,
};
use trnm_data_availability::cell::{
    serve_cells_persistent, serve_cells_persistent_rarest_first, CellCacheConfigV4, CellContextV1,
    CellPersistentServeLimitsV2, CellServeLimitsV1, CellStoreV1,
};

#[test]
fn persistent_short_writes_charge_only_the_actual_response_prefix() {
    let folder = tempfile::tempdir().unwrap();
    let path = folder.path().join("source.db");
    let store = CellStoreV1::open(
        &path,
        CellCacheConfigV4 {
            max_database_bytes: 2 << 20,
            max_logical_bytes: 1 << 20,
            max_chunk_rows: 16,
            max_manifest_rows: 16,
        },
    )
    .unwrap();
    let input = folder.path().join("chunk");
    let payload = vec![13u8; 16384];
    fs::write(&input, &payload).unwrap();
    let manifest = store
        .pack_file(
            &input,
            CellContextV1 {
                family: "persistent-budget".into(),
                base: [1; 32],
                parent: [2; 32],
                tokenizer: [3; 32],
                layout: [4; 32],
                runtime: [5; 32],
            },
            16384,
        )
        .unwrap();
    drop(store);
    for profile in [b'2', b'3'] {
        let mut request = b"TCQ".to_vec();
        request.extend_from_slice(&[profile, 2]);
        request.extend_from_slice(&manifest.chunks()[0].sha256);
        let mut reply = b"TCS".to_vec();
        reply.extend_from_slice(&[profile, 0]);
        reply.extend_from_slice(&(payload.len() as u32).to_be_bytes());
        reply.extend_from_slice(&payload);
        for quota in [1, 8, 9, 10, reply.len() - 1, reply.len()] {
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            let address = listener.local_addr().unwrap();
            let timeout = Duration::from_secs(3);
            let limits = CellPersistentServeLimitsV2 {
                serving: CellServeLimitsV1 {
                    request_timeout: timeout,
                    overall_timeout: timeout,
                    max_workers: 1,
                    max_connections: 1,
                    max_response_bytes: quota as u64,
                },
                max_requests: 1,
                max_requests_per_connection: 1,
            };
            let shutdown = AtomicBool::new(false);
            thread::scope(|scope| {
                let server = scope.spawn(|| {
                    if profile == b'2' {
                        serve_cells_persistent(&listener, &path, &shutdown, limits)
                    } else {
                        serve_cells_persistent_rarest_first(&listener, &path, &shutdown, limits)
                    }
                });
                let mut client = TcpStream::connect_timeout(&address, timeout).unwrap();
                client.set_write_timeout(Some(timeout)).unwrap();
                client.set_read_timeout(Some(timeout)).unwrap();
                client.write_all(&request).unwrap();
                client.shutdown(Shutdown::Write).unwrap();
                let mut received = Vec::new();
                client.read_to_end(&mut received).unwrap();
                let report = server.join().unwrap().unwrap();
                assert_eq!(received, reply[..quota]);
                assert_eq!(report.request_attempts, 1);
                assert_eq!(report.serving.accepted_connections, 1);
                assert_eq!(report.serving.sent_response_bytes, quota as u64);
                assert_eq!(
                    report.serving.completed_requests,
                    u64::from(quota == reply.len())
                );
            });
        }
    }
}
