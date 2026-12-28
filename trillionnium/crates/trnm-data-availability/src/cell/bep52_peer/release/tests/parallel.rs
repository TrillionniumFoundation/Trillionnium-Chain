use super::*;
use crate::cell::{CellBep52StorageParallelismV1, CellBep52StorageRequestWindowV1};

#[test]
fn parallel_member_api_keeps_nine_member_plan_context_and_one_connection_reservation() {
    let (directory, source, snapshot) = nine_member_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let pin = plan.commitment();
    let reservation = limits(&plan, deadline, 9, 1);
    let listeners: Vec<_> = (0..9)
        .map(|_| {
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            listener.set_nonblocking(true).unwrap();
            listener
        })
        .collect();
    let addresses: Vec<_> = listeners
        .iter()
        .map(|listener| listener.local_addr().unwrap())
        .collect();
    let server_plan = plan.clone();
    let server_snapshot = snapshot.clone();
    let source_path = directory.path().join("cache.sqlite");
    let worker = thread::spawn(move || -> CellResultV1<CellBep52PeerUsageV1> {
        let store = CellStoreV1::open_read_only(&source_path)?;
        let (model, environment) = owners(&server_snapshot);
        let expected = owner_expected(&server_snapshot, &model, &environment);
        let mut owner = CellBep52ReleaseSessionV2::new(
            [181; 32],
            &server_plan,
            pin,
            &expected.version,
            reservation,
        )?;
        for (index, listener) in listeners.iter().enumerate() {
            let stream = accept_until(listener, deadline)?;
            owner.serve_member(
                &store,
                index,
                pin,
                &expected.version,
                stream,
                *b"-CV2001-seed-peer001",
            )?;
        }
        Ok(owner.usage().clone())
    });
    let destination =
        CellStoreV1::open(&directory.path().join("parallel-release.sqlite"), config()).unwrap();
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let mut owner =
        CellBep52ReleaseSessionV2::new([182; 32], &plan, pin, &expected.version, reservation)
            .unwrap();
    let policy =
        CellBep52StorageParallelismV1::new(1, CellBep52StorageRequestWindowV1::new(8).unwrap())
            .unwrap();
    let first = [addresses[0]];
    let peer = CellBep52ReleaseParallelPeersV1 {
        endpoints: &first,
        local_peer_id: *b"-CV2001-read-peer001",
        policy,
    };
    assert!(owner
        .fetch_member_parallel(&destination, 0, [0; 64], &expected.version, peer)
        .is_err());
    let stale = CellVersionLoaderContextV1 {
        commitment: [0; 64],
        model: expected.version.model,
        environment: expected.version.environment,
    };
    assert!(owner
        .fetch_member_parallel(&destination, 0, pin, &stale, peer)
        .is_err());
    assert_eq!(owner.usage().connection_attempts, 0);
    let result = (|| -> CellResultV1<u64> {
        let mut total = 0;
        for (index, address) in addresses.iter().enumerate() {
            let endpoints = [*address];
            let report = owner.fetch_member_parallel(
                &destination,
                index,
                pin,
                &expected.version,
                CellBep52ReleaseParallelPeersV1 {
                    endpoints: &endpoints,
                    local_peer_id: *b"-CV2001-read-peer001",
                    policy,
                },
            )?;
            total += report.fetch.downloaded_bytes;
            assert_eq!(owner.operation_id(), [182; 32]);
            assert_eq!(owner.deadline(), deadline);
            assert_eq!(owner.usage().connection_attempts, index as u64 + 1);
        }
        Ok(total)
    })();
    let server = worker.join().unwrap().unwrap();
    assert_eq!(result.unwrap(), plan.payload_bytes());
    assert_eq!(owner.usage().connection_attempts, 9);
    assert_eq!(owner.usage().completed_fetches, 9);
    assert_eq!(owner.usage().received_bytes, server.sent_bytes);
    assert_eq!(owner.usage().sent_bytes, server.received_bytes);
    let readback = owner
        .verify_complete(&destination, pin, &expected.version)
        .unwrap();
    assert_eq!(readback.commitment, snapshot.version().commitment());
    assert_eq!(readback.manifests, 9);
    let empty = CellStoreV1::open(
        &directory.path().join("parallel-other-cache.sqlite"),
        config(),
    )
    .unwrap();
    let before = owner.usage().clone();
    assert!(owner
        .fetch_member_parallel(&empty, 0, pin, &expected.version, peer)
        .is_err());
    assert_eq!(*owner.usage(), before);
}
