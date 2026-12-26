//! Normal complete transfers through the explicit ready-set publication API.
use super::*;

#[test]
fn ready_batch_preserves_valid_bytes_staging_and_same_owner_reopen() {
    let f = fixture(2 * MAX_CHUNK_BYTES as usize + 251, MAX_CHUNK_BYTES);
    let chunks = f.binding.manifest().chunks();
    assert_eq!(chunks.len(), 3);
    assert_eq!(
        chunks
            .iter()
            .map(|chunk| chunk.sha256)
            .collect::<BTreeSet<_>>()
            .len(),
        3
    );

    for maximum_peers in [1, 2] {
        let reservation = limits();
        let mut addresses = Vec::new();
        let mut workers = Vec::new();
        for _ in 0..maximum_peers {
            let (address, worker) = start_seed(&f.cache, &f.binding, reservation);
            addresses.push(address);
            workers.push(worker);
        }
        let path = f
            .directory
            .path()
            .join(format!("ready-batch-{maximum_peers}.sqlite"));
        let destination = CellStoreV1::open(&path, config()).unwrap();
        let mut session = CellBep52PeerSessionV1::new([215; 32], reservation).unwrap();
        let policy = CellBep52StorageParallelismV1::new(
            maximum_peers,
            CellBep52StorageRequestWindowV1::new(64).unwrap(),
        )
        .unwrap();
        let result = fetch_cell_bep52_storage_parallel_ready_batch_v1(
            &destination,
            &f.binding,
            &addresses,
            *b"-CV2001-read-peer001",
            policy,
            &mut session,
        );
        for worker in workers {
            worker.join().unwrap().unwrap();
        }
        let report = result.unwrap();
        assert_eq!(report.parallel.fetch.downloaded_bytes, f.bytes.len() as u64);
        assert_eq!(report.parallel.fetch.downloaded_chunks, chunks.len());
        assert_eq!(report.published_chunks, chunks.len() as u64);
        assert!(
            (chunks.len().div_ceil(maximum_peers) as u64..=chunks.len() as u64)
                .contains(&report.successful_publication_batches)
        );
        assert!((1..=maximum_peers).contains(&report.largest_publication_batch));
        assert!(report.parallel.peak_active_peers <= maximum_peers);
        assert!(report.parallel.peak_staged_payload_bytes <= policy.maximum_staged_payload_bytes());
        assert_eq!(
            destination.cache_usage().unwrap().chunk_rows,
            chunks.len() as u64
        );
        destination.verify_complete(f.binding.manifest()).unwrap();
        assert_eq!(session.operation_id(), [215; 32]);
        assert_eq!(session.deadline(), reservation.deadline);
        assert_eq!(session.usage().connection_attempts, maximum_peers as u64);
        assert_eq!(session.usage().refused_connections, 0);
        assert_eq!(session.usage().completed_fetches, 1);
        drop(destination);

        // A fresh connection reads the exact successful bytes. This is normal
        // cold reopen, not a power-loss or hardware-cache durability experiment.
        let reopened = CellStoreV1::open(&path, config()).unwrap();
        reopened.verify_complete(f.binding.manifest()).unwrap();
        let mut offset = 0;
        for chunk in chunks {
            let bytes = reopened.chunk(chunk.sha256).unwrap().unwrap();
            let end = offset + chunk.size as usize;
            assert_eq!(bytes, f.bytes[offset..end]);
            offset = end;
        }
        assert_eq!(offset, f.bytes.len());
        let before = session.usage().clone();
        let warm = fetch_cell_bep52_storage_parallel_ready_batch_v1(
            &reopened,
            &f.binding,
            &[],
            *b"-CV2001-read-peer001",
            policy,
            &mut session,
        )
        .unwrap();
        assert_eq!(warm.parallel.fetch.cached_chunks, chunks.len());
        assert_eq!(warm.parallel.fetch.downloaded_chunks, 0);
        assert_eq!(warm.parallel.fetch.downloaded_bytes, 0);
        assert_eq!(warm.successful_publication_batches, 0);
        assert_eq!(warm.published_chunks, 0);
        assert_eq!(warm.largest_publication_batch, 0);
        assert_eq!(session.operation_id(), [215; 32]);
        assert_eq!(session.deadline(), reservation.deadline);
        assert_eq!(session.usage().received_bytes, before.received_bytes);
        assert_eq!(session.usage().sent_bytes, before.sent_bytes);
        assert_eq!(
            session.usage().connection_attempts,
            before.connection_attempts
        );
        assert_eq!(
            session.usage().completed_fetches,
            before.completed_fetches + 1
        );
    }
}

#[test]
fn ready_batch_normal_capacity_refusal_retains_valid_cache_and_spent_owner() {
    let f = fixture(3 * 16_384, 16_384);
    for maximum_peers in [1, 2] {
        let reservation = limits();
        let mut addresses = Vec::new();
        let mut workers = Vec::new();
        for _ in 0..maximum_peers {
            let (address, worker) = start_seed(&f.cache, &f.binding, reservation);
            addresses.push(address);
            workers.push(worker);
        }
        let path = f
            .directory
            .path()
            .join(format!("ready-capacity-{maximum_peers}.sqlite"));
        let mut cache_config = config();
        cache_config.max_chunk_rows = 1;
        let destination = CellStoreV1::open(&path, cache_config).unwrap();
        let mut session = CellBep52PeerSessionV1::new([216; 32], reservation).unwrap();
        let policy = CellBep52StorageParallelismV1::new(
            maximum_peers,
            CellBep52StorageRequestWindowV1::new(64).unwrap(),
        )
        .unwrap();
        let result = fetch_cell_bep52_storage_parallel_ready_batch_v1(
            &destination,
            &f.binding,
            &addresses,
            *b"-CV2001-read-peer001",
            policy,
            &mut session,
        );
        // The ordinary capacity failure ends receiver connections. Keep each
        // seed's actual shutdown outcome; it need not be a completed transfer.
        let endings: Vec<_> = workers
            .into_iter()
            .map(|worker| worker.join().unwrap().err().map(|error| error.to_string()))
            .collect();
        eprintln!("ready_batch_capacity_endings peers={maximum_peers}: {endings:?}");
        assert!(result.is_err());
        assert_eq!(session.operation_id(), [216; 32]);
        assert_eq!(session.deadline(), reservation.deadline);
        assert_eq!(session.usage().connection_attempts, maximum_peers as u64);
        assert!(session.usage().received_bytes > 16_384);
        assert!(session.usage().sent_bytes > 0);
        assert_eq!(session.usage().completed_fetches, 0);
        assert!(destination.cache_usage().unwrap().chunk_rows <= 1);
        drop(destination);

        let reopened = CellStoreV1::open(&path, cache_config).unwrap();
        let mut offset = 0;
        let mut retained = 0;
        for chunk in f.binding.manifest().chunks() {
            let end = offset + chunk.size as usize;
            if let Some(bytes) = reopened.chunk(chunk.sha256).unwrap() {
                assert_eq!(bytes, f.bytes[offset..end]);
                retained += 1;
            }
            offset = end;
        }
        assert!(retained <= 1);
        if maximum_peers == 1 {
            // A singleton first batch succeeds before the second reaches the
            // original row quota: failure must not erase that prior commit.
            assert_eq!(retained, 1);
        }
        assert!(reopened.verify_complete(f.binding.manifest()).is_err());
    }
}
