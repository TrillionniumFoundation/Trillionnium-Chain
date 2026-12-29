use super::*;
use crate::cell::{
    CellBep52PartialMemberV1, CellBep52ReleaseParallelPeersV1,
    CellBep52ReleasePreparedPartialSourceSessionV1, CellBep52StorageParallelismV1,
    CellBep52StorageRequestWindowV1,
};
use std::sync::{atomic::Ordering, mpsc, Arc};

struct SplitFixture {
    store: CellStoreV1,
    snapshot: CellReleaseSnapshotV1,
    member_id: CellDigestV1,
    payload: Vec<u8>,
    directory: tempfile::TempDir,
}

fn split_fixture() -> SplitFixture {
    let (directory, store, snapshot) = fixture();
    let original = snapshot.version().model().closure();
    let payload: Vec<_> = (0..32768)
        .map(|index| ((index * 17 + index / 16384) % 251) as u8)
        .collect();
    let chunks: Vec<_> = payload
        .chunks(16384)
        .map(|bytes| CellChunkV1 {
            size: bytes.len() as u32,
            sha256: Sha256::digest(bytes).into(),
        })
        .collect();
    assert_ne!(chunks[0].sha256, chunks[1].sha256);
    let manifest = CellManifestV1::new(
        original.release().context().clone(),
        payload.len() as u64,
        Sha256::digest(&payload).into(),
        16384,
        chunks,
    )
    .unwrap();
    for (chunk, bytes) in manifest.chunks().iter().zip(payload.chunks(16384)) {
        store.put_chunk(chunk, bytes).unwrap();
    }
    store
        .put_manifest(manifest.id(), &manifest.encode())
        .unwrap();
    let member_id = manifest.id();
    let mut files = original.files().to_vec();
    let file_index = files.len() as u16;
    files[0].dependencies.push(file_index);
    files.push(CellClosureFileV1 {
        path: "z-prepared-partial.cfg".into(),
        role: CellFileRoleV1::Configuration,
        manifest: member_id,
        payload_sha256: manifest.payload_sha256(),
        payload_bytes: manifest.size(),
        dependencies: vec![],
    });
    let closure = CellReleaseClosureV1::new(
        original.release().context().clone(),
        original.selected_generation(),
        original.loader_profile(),
        original.roots().to_vec(),
        files,
    )
    .unwrap();
    let root = CellModelReleaseRootV1::new(closure, snapshot.version().model().lineage().to_vec())
        .unwrap();
    let contract =
        CellTensorContractV1::new(root.id(), snapshot.tensors().contract().files().to_vec())
            .unwrap();
    let tensors = CellTensorModelManifestV1::new(root.clone(), contract).unwrap();
    let mut manifests = snapshot.version().manifests().to_vec();
    manifests.push(manifest);
    manifests.sort_by_key(CellManifestV1::id);
    let version =
        CellVersionManifestV1::new(root, snapshot.version().environment().clone(), manifests)
            .unwrap();
    let snapshot = CellReleaseSnapshotV1::new(
        version,
        tensors,
        snapshot.composition_file(),
        snapshot.composition_profile(),
    )
    .unwrap();
    SplitFixture {
        directory,
        store,
        snapshot,
        member_id,
        payload,
    }
}

fn split_plan(f: &SplitFixture, deadline: Instant) -> (CellBep52ReleasePlanV2, usize) {
    let plan = plan(&f.store, &f.snapshot, deadline);
    let index = plan
        .bindings()
        .iter()
        .position(|b| b.manifest_id() == f.member_id)
        .unwrap();
    (plan, index)
}

fn work_limits(loads: u64) -> CellBep52SourceWorkLimitsV1 {
    CellBep52SourceWorkLimitsV1 {
        max_chunk_loads: loads,
        max_reserved_read_bytes: 2 * loads * u64::from(MAX_CHUNK_BYTES),
        max_reserved_chunk_hash_bytes: 8 * loads * u64::from(MAX_CHUNK_BYTES),
        max_cpu_time: Duration::from_secs(5),
    }
}

fn partial_store(
    path: &std::path::Path,
    complete: &CellStoreV1,
    binding: &CellBep52StorageBindingV2,
    piece: usize,
) -> CellStoreV1 {
    let store = CellStoreV1::open(path, config()).unwrap();
    let manifest = binding.manifest();
    store
        .put_manifest(manifest.id(), &manifest.encode())
        .unwrap();
    let chunk = &manifest.chunks()[piece];
    let bytes = complete.chunk(chunk.sha256).unwrap().unwrap();
    binding.verify_storage_chunk(piece as u32, &bytes).unwrap();
    store.put_chunk(chunk, &bytes).unwrap();
    assert_eq!(store.cache_usage().unwrap().chunk_rows, 1);
    assert!(store
        .chunk(manifest.chunks()[1 - piece].sha256)
        .unwrap()
        .is_none());
    store
}

fn socket_pair() -> (TcpStream, TcpStream) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let client = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
    let (server, _) = listener.accept().unwrap();
    (client, server)
}

#[test]
fn prepared_partial_two_disjoint_stores_fetch_one_member_with_one_receiver_owner() {
    let f = split_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let (plan, index) = split_plan(&f, deadline);
    let pin = plan.commitment();
    let (ready_tx, ready_rx) = mpsc::channel();
    let mut workers = Vec::new();
    for piece in 0..2 {
        let path = f.directory.path().join(format!("partial-{piece}.sqlite"));
        drop(partial_store(
            &path,
            &f.store,
            &plan.bindings()[index],
            piece,
        ));
        let plan = plan.clone();
        let snapshot = f.snapshot.clone();
        let ready_tx = ready_tx.clone();
        workers.push(thread::spawn(move || {
            let store = CellStoreV1::open_read_only(&path).unwrap();
            let (model, environment) = owners(&snapshot);
            let expected = owner_expected(&snapshot, &model, &environment);
            let release = CellBep52ReleaseSessionV2::new(
                [131 + piece as u8; 32],
                &plan,
                pin,
                &expected.version,
                limits(&plan, deadline, 1, 1),
            )
            .unwrap();
            let original = CellBep52ReleaseSourceSessionV1::new(release, work_limits(2)).unwrap();
            let cancel = original.cancellation_handle();
            let mut owner = CellBep52ReleasePreparedPartialSourceSessionV1::new(original);
            owner
                .prepare_member(
                    &store,
                    CellBep52PartialMemberV1 {
                        member_index: index,
                        storage_pieces: &[piece as u32],
                    },
                    pin,
                    &expected.version,
                )
                .unwrap();
            assert_eq!(owner.source_usage().chunk_loads, 1);
            assert_eq!(owner.usage().connection_attempts, 0);
            assert!(Arc::ptr_eq(&cancel, &owner.cancellation_handle()));
            // The first listener and readiness publication occur after preparation.
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            listener.set_nonblocking(true).unwrap();
            ready_tx.send(listener.local_addr().unwrap()).unwrap();
            let stream = accept_until(&listener, deadline).unwrap();
            owner
                .serve_prepared_member(
                    index,
                    pin,
                    &expected.version,
                    stream,
                    *b"-PP1001-sourcepeer01",
                )
                .unwrap();
            assert_eq!(owner.source_usage().chunk_loads, 2);
            assert_eq!(owner.usage().connection_attempts, 1);
            let (_client, stream) = socket_pair();
            assert!(owner
                .serve_prepared_member(
                    index,
                    pin,
                    &expected.version,
                    stream,
                    *b"-PP1001-sourcepeer01"
                )
                .unwrap_err()
                .to_string()
                .contains("not prepared or already consumed"));
            assert_eq!(owner.source_usage().chunk_loads, 2);
            assert_eq!(owner.usage().connection_attempts, 1);
            assert_eq!(owner.deadline(), deadline);
            assert_eq!(owner.operation_id(), [131 + piece as u8; 32]);
            (owner.source_usage().clone(), owner.usage().clone())
        }));
    }
    drop(ready_tx);
    let addresses: Vec<_> = (0..2)
        .map(|_| ready_rx.recv_timeout(Duration::from_secs(10)).unwrap())
        .collect();
    let destination =
        CellStoreV1::open(&f.directory.path().join("receiver.sqlite"), config()).unwrap();
    let (model, environment) = owners(&f.snapshot);
    let expected = owner_expected(&f.snapshot, &model, &environment);
    let mut receiver = CellBep52ReleaseSessionV2::new(
        [133; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 2, 1),
    )
    .unwrap();
    let observed = receiver
        .fetch_member_parallel(
            &destination,
            index,
            pin,
            &expected.version,
            CellBep52ReleaseParallelPeersV1 {
                endpoints: &addresses,
                local_peer_id: *b"-PP1001-receiver001-",
                policy: CellBep52StorageParallelismV1::new(
                    2,
                    CellBep52StorageRequestWindowV1::new(4).unwrap(),
                )
                .unwrap(),
            },
        )
        .unwrap();
    assert_eq!(observed.fetch.downloaded_bytes, f.payload.len() as u64);
    assert_eq!(observed.fetch.downloaded_chunks, 2);
    assert_eq!(observed.fetch.cached_chunks, 0);
    assert_eq!(observed.fetch.supplying_peers.len(), 2);
    assert!(addresses
        .iter()
        .all(|a| observed.fetch.supplying_peers.contains(a)));
    assert_eq!(receiver.usage().connection_attempts, 2);
    assert_eq!(receiver.operation_id(), [133; 32]);
    assert_eq!(receiver.deadline(), deadline);
    let actual: Vec<u8> = plan.bindings()[index]
        .manifest()
        .chunks()
        .iter()
        .flat_map(|chunk| destination.chunk(chunk.sha256).unwrap().unwrap())
        .collect();
    assert_eq!(actual, f.payload);
    for worker in workers {
        let (work, wire) = worker.join().unwrap();
        assert_eq!(work.chunk_loads, 2);
        assert!(!work.refusal_latched);
        assert_eq!(wire.connection_attempts, 1);
    }
}

#[test]
fn prepared_partial_invalid_and_duplicate_selection_precede_io() {
    let f = split_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let (plan, index) = split_plan(&f, deadline);
    let pin = plan.commitment();
    let (model, environment) = owners(&f.snapshot);
    let expected = owner_expected(&f.snapshot, &model, &environment);
    let alternate =
        CellStoreV1::open(&f.directory.path().join("alternate.sqlite"), config()).unwrap();
    let release = CellBep52ReleaseSessionV2::new(
        [134; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 2, 1),
    )
    .unwrap();
    let mut owner = CellBep52ReleasePreparedPartialSourceSessionV1::new(
        CellBep52ReleaseSourceSessionV1::new(release, work_limits(4)).unwrap(),
    );
    let mut stale = pin;
    stale[0] ^= 1;
    assert!(owner
        .prepare_member(
            &f.store,
            CellBep52PartialMemberV1 {
                member_index: index,
                storage_pieces: &[0]
            },
            stale,
            &expected.version
        )
        .is_err());
    for pieces in [&[][..], &[0, 0], &[1, 0], &[2]] {
        assert!(owner
            .prepare_member(
                &f.store,
                CellBep52PartialMemberV1 {
                    member_index: index,
                    storage_pieces: pieces
                },
                pin,
                &expected.version
            )
            .is_err());
        assert_eq!(owner.source_usage().chunk_loads, 0);
        assert_eq!(owner.usage().connection_attempts, 0);
    }
    owner
        .prepare_member(
            &f.store,
            CellBep52PartialMemberV1 {
                member_index: index,
                storage_pieces: &[0],
            },
            pin,
            &expected.version,
        )
        .unwrap();
    assert!(owner
        .prepare_member(
            &alternate,
            CellBep52PartialMemberV1 {
                member_index: index,
                storage_pieces: &[1]
            },
            pin,
            &expected.version
        )
        .unwrap_err()
        .to_string()
        .contains("already prepared"));
    assert_eq!(owner.source_usage().chunk_loads, 1);
    let (_client, stream) = socket_pair();
    assert!(owner
        .serve_prepared_member(
            index,
            stale,
            &expected.version,
            stream,
            *b"-PP1001-sourcepeer01"
        )
        .is_err());
    assert_eq!(owner.usage().connection_attempts, 0);
    let (client, stream) = socket_pair();
    drop(client);
    assert!(owner
        .serve_prepared_member(
            index,
            pin,
            &expected.version,
            stream,
            *b"-PP1001-sourcepeer01"
        )
        .is_err());
    assert_eq!(owner.usage().connection_attempts, 1);
    assert_eq!(owner.source_usage().chunk_loads, 1);
}

#[test]
fn prepared_partial_prepare_and_serve_share_latched_work_budget() {
    let f = split_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let (plan, index) = split_plan(&f, deadline);
    let pin = plan.commitment();
    let other = (0..plan.bindings().len()).find(|i| *i != index).unwrap();
    let (model, environment) = owners(&f.snapshot);
    let expected = owner_expected(&f.snapshot, &model, &environment);
    let release = CellBep52ReleaseSessionV2::new(
        [135; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 1, 1),
    )
    .unwrap();
    let mut owner = CellBep52ReleasePreparedPartialSourceSessionV1::new(
        CellBep52ReleaseSourceSessionV1::new(release, work_limits(1)).unwrap(),
    );
    owner
        .prepare_member(
            &f.store,
            CellBep52PartialMemberV1 {
                member_index: index,
                storage_pieces: &[0],
            },
            pin,
            &expected.version,
        )
        .unwrap();
    assert!(owner
        .prepare_member(
            &f.store,
            CellBep52PartialMemberV1 {
                member_index: other,
                storage_pieces: &[0]
            },
            pin,
            &expected.version
        )
        .unwrap_err()
        .to_string()
        .contains("source chunk-load budget"));
    assert!(owner.source_usage().refusal_latched);
    let before = owner.source_usage().clone();
    let (_client, stream) = socket_pair();
    assert!(owner
        .serve_prepared_member(
            index,
            pin,
            &expected.version,
            stream,
            *b"-PP1001-sourcepeer01"
        )
        .unwrap_err()
        .to_string()
        .contains("source work already refused"));
    assert_eq!(owner.source_usage(), &before);
    assert_eq!(owner.usage().connection_attempts, 0);
    assert_eq!(owner.operation_id(), [135; 32]);
    assert_eq!(owner.deadline(), deadline);
}

#[test]
fn prepared_partial_missing_piece_keeps_charged_reservation() {
    let f = split_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let (plan, index) = split_plan(&f, deadline);
    let partial = partial_store(
        &f.directory.path().join("missing.sqlite"),
        &f.store,
        &plan.bindings()[index],
        0,
    );
    let pin = plan.commitment();
    let (model, environment) = owners(&f.snapshot);
    let expected = owner_expected(&f.snapshot, &model, &environment);
    let release = CellBep52ReleaseSessionV2::new(
        [136; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 1, 1),
    )
    .unwrap();
    let mut owner = CellBep52ReleasePreparedPartialSourceSessionV1::new(
        CellBep52ReleaseSourceSessionV1::new(release, work_limits(1)).unwrap(),
    );
    assert!(owner
        .prepare_member(
            &partial,
            CellBep52PartialMemberV1 {
                member_index: index,
                storage_pieces: &[1]
            },
            pin,
            &expected.version
        )
        .is_err());
    assert_eq!(owner.source_usage().chunk_loads, 1);
    assert!(owner.source_usage().reserved_read_bytes > 0);
    let (_client, stream) = socket_pair();
    assert!(owner
        .serve_prepared_member(
            index,
            pin,
            &expected.version,
            stream,
            *b"-PP1001-sourcepeer01"
        )
        .unwrap_err()
        .to_string()
        .contains("not prepared or already consumed"));
    assert!(owner
        .prepare_member(
            &partial,
            CellBep52PartialMemberV1 {
                member_index: index,
                storage_pieces: &[0]
            },
            pin,
            &expected.version
        )
        .unwrap_err()
        .to_string()
        .contains("source chunk-load budget"));
    assert!(owner.source_usage().refusal_latched);
    assert_eq!(owner.usage().connection_attempts, 0);
    assert_eq!(owner.source_usage().chunk_loads, 1);
}

#[test]
fn prepared_partial_inherits_existing_connection_and_work_usage() {
    let f = split_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let (plan, index) = split_plan(&f, deadline);
    let other = (0..plan.bindings().len())
        .find(|i| *i != index && plan.bindings()[*i].manifest().chunks().len() == 1)
        .unwrap();
    let pin = plan.commitment();
    let (ready_tx, ready_rx) = mpsc::channel();
    let server_plan = plan.clone();
    let snapshot = f.snapshot.clone();
    let path = f.directory.path().join("cache.sqlite");
    let worker = thread::spawn(move || {
        let store = CellStoreV1::open_read_only(&path).unwrap();
        let (model, environment) = owners(&snapshot);
        let expected = owner_expected(&snapshot, &model, &environment);
        let release = CellBep52ReleaseSessionV2::new(
            [137; 32],
            &server_plan,
            pin,
            &expected.version,
            limits(&server_plan, deadline, 1, 1),
        )
        .unwrap();
        let mut original = CellBep52ReleaseSourceSessionV1::new(release, work_limits(4)).unwrap();
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        listener.set_nonblocking(true).unwrap();
        ready_tx.send(listener.local_addr().unwrap()).unwrap();
        original
            .serve_member(
                &store,
                other,
                pin,
                &expected.version,
                accept_until(&listener, deadline).unwrap(),
                *b"-PP1001-sourcepeer01",
            )
            .unwrap();
        let prior_wire = original.usage().clone();
        let prior_work = original.source_usage().clone();
        let cancel = original.cancellation_handle();
        assert_eq!(prior_wire.connection_attempts, 1);
        assert_eq!(prior_work.chunk_loads, 2);
        let mut owner = CellBep52ReleasePreparedPartialSourceSessionV1::new(original);
        assert_eq!(owner.usage(), &prior_wire);
        assert_eq!(owner.source_usage(), &prior_work);
        assert!(Arc::ptr_eq(&cancel, &owner.cancellation_handle()));
        owner
            .prepare_member(
                &store,
                CellBep52PartialMemberV1 {
                    member_index: index,
                    storage_pieces: &[0],
                },
                pin,
                &expected.version,
            )
            .unwrap();
        assert_eq!(owner.source_usage().chunk_loads, 3);
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        listener.set_nonblocking(true).unwrap();
        ready_tx.send(listener.local_addr().unwrap()).unwrap();
        assert!(owner
            .serve_prepared_member(
                index,
                pin,
                &expected.version,
                accept_until(&listener, deadline).unwrap(),
                *b"-PP1001-sourcepeer01"
            )
            .is_err());
        assert_eq!(owner.usage().connection_attempts, 1);
        assert_eq!(owner.source_usage().chunk_loads, 3);
        assert_eq!(owner.deadline(), deadline);
        assert_eq!(owner.operation_id(), [137; 32]);
    });
    let (model, environment) = owners(&f.snapshot);
    let expected = owner_expected(&f.snapshot, &model, &environment);
    let mut receiver = CellBep52ReleaseSessionV2::new(
        [138; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 2, 1),
    )
    .unwrap();
    for (attempt, member) in [other, index].into_iter().enumerate() {
        let address = ready_rx.recv_timeout(Duration::from_secs(10)).unwrap();
        let destination = CellStoreV1::open(
            &f.directory
                .path()
                .join(format!("used-owner-{attempt}.sqlite")),
            config(),
        )
        .unwrap();
        let result = receiver.fetch_member(
            &destination,
            member,
            pin,
            &expected.version,
            &[address],
            *b"-PP1001-receiver001-",
        );
        if attempt == 0 {
            result.unwrap();
        } else {
            assert!(result.is_err());
            assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
        }
    }
    worker.join().unwrap();
}

#[test]
fn prepared_partial_rechecks_changed_piece_and_consumes_failed_token() {
    let f = split_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let (plan, index) = split_plan(&f, deadline);
    let pin = plan.commitment();
    let path = f.directory.path().join("changed.sqlite");
    drop(partial_store(&path, &f.store, &plan.bindings()[index], 0));
    let server_plan = plan.clone();
    let snapshot = f.snapshot.clone();
    let (ready_tx, ready_rx) = mpsc::channel();
    let worker = thread::spawn(move || {
        let store = CellStoreV1::open_read_only(&path).unwrap();
        let (model, environment) = owners(&snapshot);
        let expected = owner_expected(&snapshot, &model, &environment);
        let release = CellBep52ReleaseSessionV2::new(
            [139; 32],
            &server_plan,
            pin,
            &expected.version,
            limits(&server_plan, deadline, 2, 1),
        )
        .unwrap();
        let mut owner = CellBep52ReleasePreparedPartialSourceSessionV1::new(
            CellBep52ReleaseSourceSessionV1::new(release, work_limits(4)).unwrap(),
        );
        owner
            .prepare_member(
                &store,
                CellBep52PartialMemberV1 {
                    member_index: index,
                    storage_pieces: &[0],
                },
                pin,
                &expected.version,
            )
            .unwrap();
        // Mutate only this test's private CAS after its real prepared read.
        let changed = rusqlite::Connection::open(&path).unwrap();
        let hash = server_plan.bindings()[index].manifest().chunks()[0].sha256;
        assert_eq!(
            changed
                .execute(
                    "UPDATE cell_chunks_v1 SET bytes = ?1 WHERE hash = ?2",
                    rusqlite::params![vec![0u8; 16384], hash.as_slice()]
                )
                .unwrap(),
            1
        );
        drop(changed);
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        listener.set_nonblocking(true).unwrap();
        ready_tx.send(listener.local_addr().unwrap()).unwrap();
        assert!(owner
            .serve_prepared_member(
                index,
                pin,
                &expected.version,
                accept_until(&listener, deadline).unwrap(),
                *b"-PP1001-sourcepeer01"
            )
            .is_err());
        assert_eq!(owner.source_usage().chunk_loads, 2);
        assert_eq!(owner.usage().connection_attempts, 1);
        let (_client, stream) = socket_pair();
        assert!(owner
            .serve_prepared_member(
                index,
                pin,
                &expected.version,
                stream,
                *b"-PP1001-sourcepeer01"
            )
            .unwrap_err()
            .to_string()
            .contains("not prepared or already consumed"));
        assert_eq!(owner.source_usage().chunk_loads, 2);
        assert_eq!(owner.usage().connection_attempts, 1);
    });
    let address = ready_rx.recv_timeout(Duration::from_secs(10)).unwrap();
    let (model, environment) = owners(&f.snapshot);
    let expected = owner_expected(&f.snapshot, &model, &environment);
    let mut receiver = CellBep52ReleaseSessionV2::new(
        [140; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 1, 1),
    )
    .unwrap();
    let destination = CellStoreV1::open(
        &f.directory.path().join("changed-receiver.sqlite"),
        config(),
    )
    .unwrap();
    assert!(receiver
        .fetch_member(
            &destination,
            index,
            pin,
            &expected.version,
            &[address],
            *b"-PP1001-receiver001-"
        )
        .is_err());
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
    worker.join().unwrap();
}

#[test]
fn prepared_partial_preserves_cancellation_and_absolute_deadline() {
    let f = split_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let (plan, index) = split_plan(&f, deadline);
    let pin = plan.commitment();
    let (model, environment) = owners(&f.snapshot);
    let expected = owner_expected(&f.snapshot, &model, &environment);
    let release = CellBep52ReleaseSessionV2::new(
        [141; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 1, 1),
    )
    .unwrap();
    let original = CellBep52ReleaseSourceSessionV1::new(release, work_limits(2)).unwrap();
    let cancel = original.cancellation_handle();
    let mut owner = CellBep52ReleasePreparedPartialSourceSessionV1::new(original);
    owner
        .prepare_member(
            &f.store,
            CellBep52PartialMemberV1 {
                member_index: index,
                storage_pieces: &[0],
            },
            pin,
            &expected.version,
        )
        .unwrap();
    cancel.store(true, Ordering::Release);
    let (_client, stream) = socket_pair();
    assert!(owner
        .serve_prepared_member(
            index,
            pin,
            &expected.version,
            stream,
            *b"-PP1001-sourcepeer01"
        )
        .is_err());
    assert_eq!(owner.usage().connection_attempts, 0);
    assert_eq!(owner.source_usage().chunk_loads, 1);
    assert!(Arc::ptr_eq(&cancel, &owner.cancellation_handle()));
    assert_eq!(owner.deadline(), deadline);
    assert_eq!(owner.operation_id(), [141; 32]);

    let short = Instant::now() + Duration::from_millis(100);
    let release = CellBep52ReleaseSessionV2::new(
        [142; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, short, 1, 1),
    )
    .unwrap();
    let mut owner = CellBep52ReleasePreparedPartialSourceSessionV1::new(
        CellBep52ReleaseSourceSessionV1::new(release, work_limits(2)).unwrap(),
    );
    thread::sleep(short.saturating_duration_since(Instant::now()) + Duration::from_millis(1));
    assert!(owner
        .prepare_member(
            &f.store,
            CellBep52PartialMemberV1 {
                member_index: index,
                storage_pieces: &[0]
            },
            pin,
            &expected.version
        )
        .is_err());
    assert_eq!(owner.usage().connection_attempts, 0);
    assert_eq!(owner.source_usage().chunk_loads, 0);
    assert_eq!(owner.deadline(), short);
    assert_eq!(owner.operation_id(), [142; 32]);
}
