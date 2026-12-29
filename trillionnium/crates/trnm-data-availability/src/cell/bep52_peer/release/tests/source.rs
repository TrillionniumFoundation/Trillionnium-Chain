use super::*;
use crate::cell::{
    CellBep52ReleasePreparedSourceSessionV1, CellBep52ReleaseSourceSessionV1,
    CellBep52SourceWorkLimitsV1, MAX_CHUNK_BYTES,
};

#[path = "source/prepared_partial.rs"]
mod prepared_partial;

#[test]
fn source_release_member_retry_cannot_reset_read_hash_cpu_or_transport_owners() {
    let (directory, source, snapshot) = nine_member_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let pin = plan.commitment();
    let reservation = limits(&plan, deadline, 9, 1);
    let listeners: Vec<_> = (0..3)
        .map(|_| {
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            listener.set_nonblocking(true).unwrap();
            listener
        })
        .collect();
    let addresses: Vec<_> = listeners.iter().map(|l| l.local_addr().unwrap()).collect();
    let path = directory.path().join("cache.sqlite");
    let server_plan = plan.clone();
    let server_snapshot = snapshot.clone();
    let worker = thread::spawn(move || {
        let store = CellStoreV1::open_read_only(&path).unwrap();
        let (model, environment) = owners(&server_snapshot);
        let expected = owner_expected(&server_snapshot, &model, &environment);
        let release = CellBep52ReleaseSessionV2::new(
            [121; 32],
            &server_plan,
            pin,
            &expected.version,
            reservation,
        )
        .unwrap();
        let mut owner = CellBep52ReleaseSourceSessionV1::new(
            release,
            CellBep52SourceWorkLimitsV1 {
                max_chunk_loads: 2,
                max_reserved_read_bytes: 4 * u64::from(MAX_CHUNK_BYTES),
                max_reserved_chunk_hash_bytes: 16 * u64::from(MAX_CHUNK_BYTES),
                max_cpu_time: Duration::from_secs(5),
            },
        )
        .unwrap();
        for (index, listener) in listeners.iter().enumerate() {
            let stream = accept_until(listener, deadline).unwrap();
            let result = owner.serve_member(
                &store,
                index,
                pin,
                &expected.version,
                stream,
                *b"-CV2001-seed-peer001",
            );
            if index == 0 {
                result.unwrap();
            } else {
                assert!(result.unwrap_err().to_string().contains(if index == 1 {
                    "source chunk-load budget"
                } else {
                    "source work already refused"
                }));
            }
            assert_eq!(owner.deadline(), deadline);
            assert_eq!(owner.operation_id(), [121; 32]);
        }
        (owner.source_usage().clone(), owner.usage().clone())
    });
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let mut receiver =
        CellBep52ReleaseSessionV2::new([122; 32], &plan, pin, &expected.version, reservation)
            .unwrap();
    for (index, address) in addresses.iter().enumerate() {
        // A new actual empty cache forces every attempted member onto TCP,
        // even if two original manifests happen to share content.
        let destination = CellStoreV1::open(
            &directory
                .path()
                .join(format!("source-owner-cold-{index}.sqlite")),
            config(),
        )
        .unwrap();
        let result = receiver.fetch_member(
            &destination,
            index,
            pin,
            &expected.version,
            &[*address],
            *b"-CV2001-read-peer001",
        );
        if index == 0 {
            assert_eq!(result.unwrap().downloaded_chunks, 1);
        } else {
            assert!(result.is_err());
            assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
        }
    }
    let (work, wire) = worker.join().unwrap();
    assert_eq!(work.chunk_loads, 2);
    assert_eq!(work.reserved_read_bytes, 4 * u64::from(MAX_CHUNK_BYTES));
    assert!(work.reserved_chunk_hash_bytes > work.reserved_read_bytes);
    assert!(work.cpu_time_ns > 0);
    assert_eq!(work.cpu_scopes, 2);
    assert!(work.refusal_latched);
    assert_eq!(wire.connection_attempts, 2);
    assert_eq!(wire.refused_connections, 1);
    assert_eq!(receiver.usage().connection_attempts, 3);
}

#[test]
fn partial_release_inherits_existing_transport_and_work_refusals_across_members() {
    use crate::cell::{CellBep52PartialMemberV1, CellBep52ReleasePartialSourceSessionV1};
    let (directory, source, snapshot) = nine_member_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let pin = plan.commitment();
    let reservation = limits(&plan, deadline, 4, 1);
    let listeners: Vec<_> = (0..4)
        .map(|_| {
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            listener.set_nonblocking(true).unwrap();
            listener
        })
        .collect();
    let addresses: Vec<_> = listeners.iter().map(|l| l.local_addr().unwrap()).collect();
    let path = directory.path().join("cache.sqlite");
    let server_plan = plan.clone();
    let server_snapshot = snapshot.clone();
    let worker = thread::spawn(move || {
        let store = CellStoreV1::open_read_only(&path).unwrap();
        let (model, environment) = owners(&server_snapshot);
        let expected = owner_expected(&server_snapshot, &model, &environment);
        let release = CellBep52ReleaseSessionV2::new(
            [123; 32],
            &server_plan,
            pin,
            &expected.version,
            reservation,
        )
        .unwrap();
        let original = CellBep52ReleaseSourceSessionV1::new(
            release,
            CellBep52SourceWorkLimitsV1 {
                max_chunk_loads: 2,
                max_reserved_read_bytes: 4 * u64::from(MAX_CHUNK_BYTES),
                max_reserved_chunk_hash_bytes: 16 * u64::from(MAX_CHUNK_BYTES),
                max_cpu_time: Duration::from_secs(5),
            },
        )
        .unwrap();
        let cancel = original.cancellation_handle();
        let mut owner = CellBep52ReleasePartialSourceSessionV1::new(original);
        assert!(std::sync::Arc::ptr_eq(
            &cancel,
            &owner.cancellation_handle()
        ));
        for (index, listener) in listeners.iter().enumerate() {
            let stream = accept_until(listener, deadline).unwrap();
            let selection = if index == 1 { &[99][..] } else { &[0][..] };
            let result = owner.serve_member(
                &store,
                CellBep52PartialMemberV1 {
                    member_index: index,
                    storage_pieces: selection,
                },
                pin,
                &expected.version,
                stream,
                *b"-CV2001-seed-peer001",
            );
            if index == 0 {
                result.unwrap();
            } else {
                let error = result.unwrap_err().to_string();
                assert!(
                    error.contains(match index {
                        1 => "canonical piece selection",
                        2 => "source chunk-load budget",
                        _ => "source work already refused",
                    }),
                    "{error}"
                );
            }
            assert_eq!(owner.operation_id(), [123; 32]);
            assert_eq!(owner.deadline(), deadline);
        }
        (owner.source_usage().clone(), owner.usage().clone())
    });
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let mut receiver =
        CellBep52ReleaseSessionV2::new([124; 32], &plan, pin, &expected.version, reservation)
            .unwrap();
    for (index, address) in addresses.iter().enumerate() {
        let destination = CellStoreV1::open(
            &directory
                .path()
                .join(format!("partial-owner-cold-{index}.sqlite")),
            config(),
        )
        .unwrap();
        let result = receiver.fetch_member(
            &destination,
            index,
            pin,
            &expected.version,
            &[*address],
            *b"-CV2001-read-peer001",
        );
        if index == 0 {
            assert_eq!(result.unwrap().downloaded_chunks, 1);
        } else {
            assert!(result.is_err());
            assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
        }
    }
    let (work, wire) = worker.join().unwrap();
    assert_eq!(work.chunk_loads, 2);
    assert!(work.refusal_latched);
    assert_eq!(wire.connection_attempts, 3);
    assert_eq!(wire.refused_connections, 2);
}

#[test]
fn prepared_release_source_checks_before_advertisement_and_consumes_one_seed() {
    let (directory, source, snapshot) = nine_member_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let pin = plan.commitment();
    let reservation = limits(&plan, deadline, 3, 1);
    let path = directory.path().join("cache.sqlite");
    let server_plan = plan.clone();
    let server_snapshot = snapshot.clone();
    let (ready_tx, ready_rx) = std::sync::mpsc::channel();
    let worker = thread::spawn(move || {
        let store = CellStoreV1::open_read_only(&path).unwrap();
        let (model, environment) = owners(&server_snapshot);
        let expected = owner_expected(&server_snapshot, &model, &environment);
        let release = CellBep52ReleaseSessionV2::new(
            [125; 32],
            &server_plan,
            pin,
            &expected.version,
            reservation,
        )
        .unwrap();
        let owner = CellBep52ReleaseSourceSessionV1::new(
            release,
            CellBep52SourceWorkLimitsV1 {
                max_chunk_loads: 2,
                max_reserved_read_bytes: 4 * u64::from(MAX_CHUNK_BYTES),
                max_reserved_chunk_hash_bytes: 16 * u64::from(MAX_CHUNK_BYTES),
                max_cpu_time: Duration::from_secs(5),
            },
        )
        .unwrap();
        let mut owner = CellBep52ReleasePreparedSourceSessionV1::new(owner);
        owner
            .prepare_member(&store, 0, pin, &expected.version)
            .unwrap();
        assert_eq!(owner.source_usage().chunk_loads, 1);
        assert_eq!(owner.usage().connection_attempts, 0);
        assert!(owner
            .prepare_member(&store, 0, pin, &expected.version)
            .unwrap_err()
            .to_string()
            .contains("already prepared"));
        assert_eq!(owner.source_usage().chunk_loads, 1);
        let listeners: Vec<_> = (0..3)
            .map(|_| {
                let listener = TcpListener::bind("127.0.0.1:0").unwrap();
                listener.set_nonblocking(true).unwrap();
                listener
            })
            .collect();
        ready_tx
            .send(
                listeners
                    .iter()
                    .map(|l| l.local_addr().unwrap())
                    .collect::<Vec<_>>(),
            )
            .unwrap();
        for (attempt, listener) in listeners.iter().enumerate() {
            let stream = accept_until(listener, deadline).unwrap();
            let mut selected_pin = pin;
            if attempt == 0 {
                selected_pin[0] ^= 1;
            }
            let result = owner.serve_prepared_member(
                0,
                selected_pin,
                &expected.version,
                stream,
                *b"-CV2001-seed-peer001",
            );
            if attempt == 1 {
                result.unwrap();
            } else {
                assert!(result.is_err());
            }
            assert_eq!(owner.operation_id(), [125; 32]);
            assert_eq!(owner.deadline(), deadline);
        }
        (owner.source_usage().clone(), owner.usage().clone())
    });
    let addresses = ready_rx.recv_timeout(Duration::from_secs(10)).unwrap();
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let mut receiver =
        CellBep52ReleaseSessionV2::new([126; 32], &plan, pin, &expected.version, reservation)
            .unwrap();
    for (attempt, address) in addresses.iter().enumerate() {
        let store = CellStoreV1::open(
            &directory
                .path()
                .join(format!("prepared-cold-{attempt}.sqlite")),
            config(),
        )
        .unwrap();
        let result = receiver.fetch_member(
            &store,
            0,
            pin,
            &expected.version,
            &[*address],
            *b"-CV2001-read-peer001",
        );
        if attempt == 1 {
            assert_eq!(result.unwrap().downloaded_chunks, 1);
        } else {
            assert!(result.is_err());
            assert_eq!(store.cache_usage().unwrap().chunk_rows, 0);
        }
    }
    let (work, wire) = worker.join().unwrap();
    assert_eq!(work.chunk_loads, 2);
    assert_eq!(wire.connection_attempts, 1);
    assert!(!work.refusal_latched);
    assert!(work.cpu_time_ns > 0);
    assert_eq!(receiver.usage().connection_attempts, 3);
}

#[test]
fn prepared_release_source_cannot_bypass_latched_preparation_budget() {
    let (_directory, source, snapshot) = nine_member_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let pin = plan.commitment();
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let release = CellBep52ReleaseSessionV2::new(
        [127; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 1, 1),
    )
    .unwrap();
    let owner = CellBep52ReleaseSourceSessionV1::new(
        release,
        CellBep52SourceWorkLimitsV1 {
            max_chunk_loads: 1,
            max_reserved_read_bytes: 2 * u64::from(MAX_CHUNK_BYTES),
            max_reserved_chunk_hash_bytes: 8 * u64::from(MAX_CHUNK_BYTES),
            max_cpu_time: Duration::from_secs(5),
        },
    )
    .unwrap();
    let mut owner = CellBep52ReleasePreparedSourceSessionV1::new(owner);
    owner
        .prepare_member(&source, 0, pin, &expected.version)
        .unwrap();
    assert!(owner
        .prepare_member(&source, 1, pin, &expected.version)
        .unwrap_err()
        .to_string()
        .contains("source chunk-load budget"));
    assert!(owner.source_usage().refusal_latched);
    let before = owner.source_usage().clone();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let _peer = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
    let (stream, _) = listener.accept().unwrap();
    assert!(owner
        .serve_prepared_member(0, pin, &expected.version, stream, *b"-CV2001-seed-peer001",)
        .unwrap_err()
        .to_string()
        .contains("source work already refused"));
    assert_eq!(owner.source_usage(), &before);
    assert_eq!(owner.usage().connection_attempts, 0);
    assert_eq!(owner.deadline(), deadline);
    assert_eq!(owner.operation_id(), [127; 32]);
}

#[test]
fn prepared_source_extension_keeps_legacy_source_owners_send() {
    fn assert_send<T: Send>() {}
    assert_send::<CellBep52ReleaseSourceSessionV1<'_>>();
    assert_send::<crate::cell::CellBep52ReleasePartialSourceSessionV1<'_>>();
}
