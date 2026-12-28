use super::*;
use crate::cell::{CellBep52SourceWorkLimitsV1, CellBep52SourceWorkUsageV1};

fn source_limits(loads: u64) -> CellBep52SourceWorkLimitsV1 {
    CellBep52SourceWorkLimitsV1 {
        max_chunk_loads: loads,
        max_reserved_read_bytes: loads * 2 * u64::from(MAX_CHUNK_BYTES),
        max_reserved_chunk_hash_bytes: loads * 8 * u64::from(MAX_CHUNK_BYTES),
        max_cpu_time: Duration::from_secs(5),
    }
}

type SourceResult = (
    CellResultV1<()>,
    CellBep52SourceWorkUsageV1,
    crate::cell::CellBep52PeerUsageV1,
);

fn metered_seed(f: &Fixture, loads: u64) -> (SocketAddr, thread::JoinHandle<SourceResult>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let address = listener.local_addr().unwrap();
    let path = f.cache.clone();
    let binding = f.binding.clone();
    let reservation = limits();
    let worker = thread::spawn(move || {
        let store = CellStoreV1::open_read_only(&path).unwrap();
        let mut work = SourceWorkBudget::new(source_limits(loads)).unwrap();
        let mut session = CellBep52PeerSessionV1::new([111; 32], reservation).unwrap();
        let stream = loop {
            match listener.accept() {
                Ok((stream, _)) => break stream,
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    check_deadline(reservation.deadline).unwrap();
                    thread::sleep(Duration::from_millis(1));
                }
                Err(error) => panic!("{error}"),
            }
        };
        session.connection().unwrap();
        work.begin_cpu_scope().unwrap();
        let result = (|| {
            let seed = CellBep52StorageSeedV2::prepare_metered(
                &store,
                &binding,
                read_limits(&binding, reservation.deadline),
                &mut session,
                &mut work,
            )?;
            seed.serve_admitted_connection_with_work(
                stream,
                *b"-CV2001-seed-peer001",
                &mut session,
                Some(&mut work),
            )
        })();
        let cpu = work.finish_cpu_scope();
        let result = result.and(cpu);
        (result, work.usage().clone(), session.usage().clone())
    });
    (address, worker)
}

fn interested_peer(
    address: SocketAddr,
    binding: &CellBep52StorageBindingV2,
) -> (TcpStream, CellBep52PeerSessionV1) {
    let mut session = CellBep52PeerSessionV1::new([112; 32], limits()).unwrap();
    session.connection().unwrap();
    let mut stream = TcpStream::connect_timeout(&address, Duration::from_secs(5)).unwrap();
    stream.set_nodelay(true).unwrap();
    let deadline = session.request_deadline().unwrap();
    session
        .write_all(
            &mut stream,
            &handshake(binding, *b"-CV2001-read-peer001"),
            deadline,
        )
        .unwrap();
    receive_handshake(&mut stream, binding, &mut session, deadline).unwrap();
    assert_eq!(
        session
            .read_frame(&mut stream, deadline, false)
            .unwrap()
            .unwrap()[0],
        20
    );
    assert_eq!(
        session
            .read_frame(&mut stream, deadline, false)
            .unwrap()
            .unwrap()[0],
        5
    );
    session.send_frame(&mut stream, &[2], deadline).unwrap();
    assert_eq!(
        session
            .read_frame(&mut stream, deadline, false)
            .unwrap()
            .unwrap(),
        [1]
    );
    (stream, session)
}

#[test]
fn metered_source_normal_windowed_transfer_preserves_full_original_verification() {
    let f = fixture(MAX_CHUNK_BYTES as usize + 251, MAX_CHUNK_BYTES);
    let (address, worker) = metered_seed(&f, 4);
    let destination = CellStoreV1::open(
        &f.directory.path().join("metered-received.sqlite"),
        config(),
    )
    .unwrap();
    let mut session = CellBep52PeerSessionV1::new([113; 32], limits()).unwrap();
    let result = fetch_cell_bep52_storage_windowed_v2(
        &destination,
        &f.binding,
        &[address],
        *b"-CV2001-read-peer001",
        CellBep52StorageRequestWindowV1::new(64).unwrap(),
        &mut session,
    );
    let (served, work, wire) = worker.join().unwrap();
    served.unwrap();
    let report = result.unwrap();
    assert_eq!(report.downloaded_chunks, 2);
    assert_eq!(report.downloaded_bytes, f.bytes.len() as u64);
    assert_eq!(work.chunk_loads, 4); // two preparation reads + two served cache misses
    assert_eq!(work.reserved_read_bytes, 8 * u64::from(MAX_CHUNK_BYTES));
    assert!(work.cpu_time_ns > 0);
    assert!(!work.refusal_latched);
    assert_eq!(wire.sent_bytes, session.usage().received_bytes);
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 2);
}

#[test]
fn metered_source_one_byte_piece_thrashing_exhausts_work_while_cache_hits_are_free() {
    let f = fixture(2 * MAX_CHUNK_BYTES as usize, MAX_CHUNK_BYTES);
    let (address, worker) = metered_seed(&f, 4);
    let (mut stream, mut session) = interested_peer(address, &f.binding);
    let deadline = session.request_deadline().unwrap();
    // Repeated requests on one loaded original chunk incur no additional CAS
    // read reservation. Alternating chunks cannot buy another 4 MiB hash for 1 B.
    for index in [0, 0, 0, 0, 1] {
        session
            .send_frame(&mut stream, &block_request(6, index, 0, 1), deadline)
            .unwrap();
        let response = session
            .read_frame(&mut stream, deadline, false)
            .unwrap()
            .unwrap();
        assert_eq!(response.len(), 10);
        assert_eq!(response[0], 7);
        assert_eq!(read_u32(&response[1..5]), index);
    }
    session
        .send_frame(&mut stream, &block_request(6, 0, 0, 1), deadline)
        .unwrap();
    assert!(session.read_frame(&mut stream, deadline, false).is_err());
    let (served, work, wire) = worker.join().unwrap();
    assert!(served
        .unwrap_err()
        .to_string()
        .contains("source chunk-load budget"));
    assert_eq!(work.chunk_loads, 4);
    assert_eq!(work.reserved_read_bytes, 8 * u64::from(MAX_CHUNK_BYTES));
    assert!(work.refusal_latched);
    assert_eq!(wire.refused_connections, 1);
    assert!(wire.sent_bytes < 1024);
}

#[test]
fn metered_source_cross_piece_hash_requests_share_the_same_work_budget() {
    let f = fixture(131_072, 65_536);
    let (address, worker) = metered_seed(&f, 4);
    let (mut stream, mut session) = interested_peer(address, &f.binding);
    let deadline = session.request_deadline().unwrap();
    for (attempt, index) in [0_u32, 4, 0].into_iter().enumerate() {
        let mut request = vec![21];
        request.extend_from_slice(&f.binding.pieces_root());
        request.extend_from_slice(&0_u32.to_be_bytes());
        request.extend_from_slice(&index.to_be_bytes());
        request.extend_from_slice(&2_u32.to_be_bytes());
        request.extend_from_slice(&0_u32.to_be_bytes());
        session.send_frame(&mut stream, &request, deadline).unwrap();
        let response = session.read_frame(&mut stream, deadline, false);
        if attempt == 2 {
            assert!(response.is_err());
            break;
        }
        let response = response.unwrap().unwrap();
        assert_eq!(response[0], 22);
        assert_eq!(response.len(), 49 + 2 * 32);
    }
    let (served, work, wire) = worker.join().unwrap();
    assert!(served
        .unwrap_err()
        .to_string()
        .contains("source chunk-load budget"));
    assert_eq!(work.chunk_loads, 4);
    assert!(work.refusal_latched);
    assert_eq!(wire.refused_connections, 1);
}

#[test]
fn metered_preparation_missing_bytes_retain_full_cas_reservation() {
    let f = fixture(1, 16_384);
    let empty = CellStoreV1::open(&f.directory.path().join("empty.sqlite"), config()).unwrap();
    let mut wire = CellBep52PeerSessionV1::new([114; 32], limits()).unwrap();
    let mut work = SourceWorkBudget::new(source_limits(1)).unwrap();
    work.begin_cpu_scope().unwrap();
    assert!(CellBep52StorageSeedV2::prepare_metered(
        &empty,
        &f.binding,
        read_limits(&f.binding, wire.deadline()),
        &mut wire,
        &mut work,
    )
    .is_err());
    work.finish_cpu_scope().unwrap();
    assert_eq!(work.usage().chunk_loads, 1);
    assert_eq!(
        work.usage().reserved_read_bytes,
        2 * u64::from(MAX_CHUNK_BYTES)
    );
    work.begin_cpu_scope().unwrap();
    let source = CellStoreV1::open_read_only(&f.cache).unwrap();
    let result = CellBep52StorageSeedV2::prepare_metered(
        &source,
        &f.binding,
        read_limits(&f.binding, wire.deadline()),
        &mut wire,
        &mut work,
    );
    assert!(result
        .err()
        .unwrap()
        .to_string()
        .contains("chunk-load budget"));
    assert!(work.finish_cpu_scope().is_err());
    assert_eq!(work.usage().chunk_loads, 1);
}

#[test]
fn metered_preparation_rejects_valid_chunks_with_wrong_complete_payload_digest() {
    let f = fixture(65_537, 65_536);
    let old = f.binding.manifest();
    let manifest = CellManifestV1::new(
        old.context().clone(),
        old.size(),
        [251; 32],
        old.chunk_bytes(),
        old.chunks().to_vec(),
    )
    .unwrap();
    let mut mapping = f.binding.mapping_bytes();
    mapping[4..36].copy_from_slice(&manifest.id());
    let binding = CellBep52StorageBindingV2::from_pinned_mapping(
        &manifest,
        manifest.id(),
        manifest.context(),
        crate::cell::bep52_storage::mapping_digest(&mapping),
        &mapping,
    )
    .unwrap();
    let store = CellStoreV1::open_read_only(&f.cache).unwrap();
    let mut session = CellBep52PeerSessionV1::new([115; 32], limits()).unwrap();
    let mut work = SourceWorkBudget::new(source_limits(2)).unwrap();
    work.begin_cpu_scope().unwrap();
    let result = CellBep52StorageSeedV2::prepare_metered(
        &store,
        &binding,
        read_limits(&binding, session.deadline()),
        &mut session,
        &mut work,
    );
    assert!(result
        .err()
        .unwrap()
        .to_string()
        .contains("complete payload digest"));
    work.finish_cpu_scope().unwrap();
    assert_eq!(work.usage().chunk_loads, 2);
    assert_eq!(
        work.usage().reserved_read_bytes,
        4 * u64::from(MAX_CHUNK_BYTES)
    );
}

#[test]
fn metered_preparation_corrupt_maximum_blob_retains_repair_read_reservation() {
    // The manifest declares a one-byte tail, but hostile disposable CAS state
    // contains a maximum-size blob under that hash. The writable read path
    // rechecks the row inside its repair transaction before deleting it.
    let f = fixture(1, 16_384);
    let hash = f.binding.manifest().chunks()[0].sha256;
    let connection = rusqlite::Connection::open(&f.cache).unwrap();
    assert_eq!(
        connection
            .execute(
                "UPDATE cell_chunks_v1 SET bytes=?1 WHERE hash=?2",
                rusqlite::params![vec![255_u8; MAX_CHUNK_BYTES as usize], hash.as_slice()],
            )
            .unwrap(),
        1,
    );
    drop(connection);
    let store = CellStoreV1::open(&f.cache, config()).unwrap();
    let mut session = CellBep52PeerSessionV1::new([116; 32], limits()).unwrap();
    let mut work = SourceWorkBudget::new(source_limits(1)).unwrap();
    work.begin_cpu_scope().unwrap();
    let result = CellBep52StorageSeedV2::prepare_metered(
        &store,
        &f.binding,
        read_limits(&f.binding, session.deadline()),
        &mut session,
        &mut work,
    );
    assert!(matches!(result, Err(CellErrorV1::Unavailable)));
    work.finish_cpu_scope().unwrap();
    assert_eq!(work.usage().chunk_loads, 1);
    assert_eq!(
        work.usage().reserved_read_bytes,
        2 * u64::from(MAX_CHUNK_BYTES)
    );
    assert!(work.usage().cpu_time_ns > 0);
    assert_eq!(store.cache_usage().unwrap().chunk_rows, 0);
}
