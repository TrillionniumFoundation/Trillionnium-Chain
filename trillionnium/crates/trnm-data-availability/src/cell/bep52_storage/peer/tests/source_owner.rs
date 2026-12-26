use super::*;
use crate::cell::CellBep52StorageSourceSessionV1;
use std::sync::Arc;

#[test]
fn native_metered_storage_owner_retains_cumulative_work_and_original_transport() {
    let f = fixture(32_768 + 13, 16_384);
    let reservation = limits();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let address = listener.local_addr().unwrap();
    let source_path = f.cache.clone();
    let binding = f.binding.clone();
    let count = binding.manifest().chunks().len() as u64;
    let work_limits = CellBep52SourceWorkLimitsV1 {
        max_chunk_loads: 4 * count,
        max_reserved_read_bytes: 8 * count * u64::from(MAX_CHUNK_BYTES),
        max_reserved_chunk_hash_bytes: 32 * count * u64::from(MAX_CHUNK_BYTES),
        max_cpu_time: Duration::from_secs(10),
    };
    let (ready, ready_rx) = mpsc::channel();
    let worker = thread::spawn(move || -> CellResultV1<_> {
        let store = CellStoreV1::open_read_only(&source_path)?;
        let transport = CellBep52PeerSessionV1::new([111; 32], reservation)?;
        let original_cancel = transport.cancellation_handle();
        let original_usage = transport.usage().clone();
        let mut source = CellBep52StorageSourceSessionV1::new(&binding, transport, work_limits)?;
        assert_eq!(source.usage(), &original_usage);
        assert_eq!(source.operation_id(), [111; 32]);
        assert_eq!(source.deadline(), reservation.deadline);
        assert!(Arc::ptr_eq(&source.cancellation_handle(), &original_cancel));
        ready.send(()).unwrap();
        let mut observations = Vec::new();
        for _ in 0..2 {
            let stream = loop {
                match listener.accept() {
                    Ok((stream, _)) => break stream,
                    Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                        check_deadline(reservation.deadline)?;
                        thread::sleep(Duration::from_millis(1));
                    }
                    Err(error) => return Err(error.into()),
                }
            };
            source.serve_connection(&store, stream, *b"-CV2001-seed-peer001")?;
            assert_eq!(source.operation_id(), [111; 32]);
            assert_eq!(source.deadline(), reservation.deadline);
            assert!(Arc::ptr_eq(&source.cancellation_handle(), &original_cancel));
            observations.push((source.usage().clone(), source.source_usage().clone()));
        }
        assert!(source.refusals().is_empty());
        Ok(observations)
    });
    ready_rx
        .recv_timeout(
            reservation
                .deadline
                .saturating_duration_since(Instant::now()),
        )
        .unwrap();

    let mut transport = CellBep52PeerSessionV1::new([112; 32], reservation).unwrap();
    let policy =
        CellBep52StorageParallelismV1::new(1, CellBep52StorageRequestWindowV1::new(16).unwrap())
            .unwrap();
    let mut destinations = Vec::new();
    for index in 0..2 {
        let path = f
            .directory
            .path()
            .join(format!("metered-receiver-{index}.sqlite"));
        let store = CellStoreV1::open(&path, config()).unwrap();
        let report = fetch_cell_bep52_storage_parallel_v1(
            &store,
            &f.binding,
            &[address],
            *b"-CV2001-read-peer001",
            policy,
            &mut transport,
        )
        .unwrap();
        assert_eq!(report.fetch.payload_bytes, f.bytes.len() as u64);
        assert_eq!(report.fetch.downloaded_bytes, f.bytes.len() as u64);
        assert_eq!(report.fetch.downloaded_chunks, count as usize);
        assert_eq!(report.fetch.manifest_id, f.binding.manifest_id());
        assert_eq!(report.fetch.mapping_id, f.binding.mapping_id());
        assert_eq!(report.fetch.supplying_peers.len(), 1);
        store.verify_complete(f.binding.manifest()).unwrap();
        let mut observed = Vec::new();
        for chunk in f.binding.manifest().chunks() {
            observed.extend(store.chunk(chunk.sha256).unwrap().unwrap());
        }
        assert_eq!(observed, f.bytes);
        destinations.push(store);
    }
    let observations = worker.join().unwrap().unwrap();
    let (first_wire, first_work) = &observations[0];
    let (last_wire, last_work) = &observations[1];
    assert_eq!(first_wire.connection_attempts, 1);
    assert_eq!(last_wire.connection_attempts, 2);
    assert_eq!(last_wire.sent_bytes, transport.usage().received_bytes);
    assert_eq!(last_wire.received_bytes, transport.usage().sent_bytes);
    assert!(last_wire.sent_bytes > first_wire.sent_bytes);
    assert!(last_wire.received_bytes > first_wire.received_bytes);
    assert_eq!(first_work.chunk_loads, 2 * count);
    assert_eq!(last_work.chunk_loads, 4 * count);
    assert_eq!(
        last_work.reserved_read_bytes,
        2 * first_work.reserved_read_bytes
    );
    assert_eq!(
        last_work.reserved_chunk_hash_bytes,
        2 * first_work.reserved_chunk_hash_bytes
    );
    assert_eq!(first_work.cpu_scopes, 1);
    assert_eq!(last_work.cpu_scopes, 2);
    assert!(first_work.cpu_time_ns > 0);
    assert!(last_work.cpu_time_ns >= first_work.cpu_time_ns);
    assert!(!last_work.cpu_clock_fault && !last_work.refusal_latched);
    assert!(last_work.cpu_time_ns <= 10_000_000_000);
    assert_eq!(transport.usage().completed_fetches, 2);

    // Both source connections/listener have ended. The same consumer owner
    // revalidates its existing original chunks without another network charge.
    let before = transport.usage().clone();
    let warm = fetch_cell_bep52_storage_parallel_v1(
        &destinations[1],
        &f.binding,
        &[],
        *b"-CV2001-read-peer001",
        policy,
        &mut transport,
    )
    .unwrap();
    assert_eq!(warm.fetch.downloaded_bytes, 0);
    assert_eq!(warm.fetch.cached_chunks, count as usize);
    assert_eq!(
        transport.usage().connection_attempts,
        before.connection_attempts
    );
    assert_eq!(transport.usage().received_bytes, before.received_bytes);
    assert_eq!(transport.usage().sent_bytes, before.sent_bytes);
    assert_eq!(
        transport.usage().completed_fetches,
        before.completed_fetches + 1
    );
    assert_eq!(transport.operation_id(), [112; 32]);
    assert_eq!(transport.deadline(), reservation.deadline);
}
