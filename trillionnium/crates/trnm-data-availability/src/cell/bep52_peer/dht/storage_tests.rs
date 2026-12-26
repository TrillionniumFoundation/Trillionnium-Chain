use super::*;
use crate::cell::{
    fetch_cell_bep52_storage_v2, CellBep52StorageSeedV2, CellCacheConfigV4, CellChunkV1,
    CellContextV1, CellManifestV1, CellReleaseLimitsV1,
};
use std::{fs, net::TcpListener, path::PathBuf, sync::mpsc, thread};

struct Fixture {
    directory: tempfile::TempDir,
    cache: PathBuf,
    bytes: Vec<u8>,
    binding: CellBep52StorageBindingV2,
}

fn config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 16 << 20,
        max_logical_bytes: 8 << 20,
        max_chunk_rows: 32,
        max_manifest_rows: 8,
    }
}

fn limits() -> CellBep52PeerLimitsV1 {
    CellBep52PeerLimitsV1 {
        deadline: Instant::now() + Duration::from_secs(10),
        request_timeout: Duration::from_secs(2),
        max_connections: 8,
        max_received_bytes: 2 << 20,
        max_sent_bytes: 2 << 20,
        max_messages: 256,
    }
}

// This offset varies public synthetic file contents, not a cryptographic salt.
fn fixture(pattern_offset: u8) -> Fixture {
    let directory = tempfile::tempdir().unwrap();
    let cache = directory.path().join("source.sqlite");
    let input = directory.path().join("source.bin");
    let bytes: Vec<_> = (0..65_787)
        .map(|i| ((i * 17 + i / 16_384 + usize::from(pattern_offset)) % 251) as u8)
        .collect();
    fs::write(&input, &bytes).unwrap();
    let store = CellStoreV1::open(&cache, config()).unwrap();
    let context = CellContextV1 {
        family: "storage-dht-v2-control".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime: [5; 32],
    };
    let manifest = store.pack_file(&input, context.clone(), 65_536).unwrap();
    // The existing V1 API cannot represent this ordinary storage-piece profile.
    assert!(CellBep52BindingV1::from_pinned_manifest(&manifest, manifest.id(), &context).is_err());
    let binding = CellBep52StorageBindingV2::from_pinned_store(
        &manifest,
        manifest.id(),
        &context,
        &store,
        CellReleaseLimitsV1 {
            max_payload_bytes: manifest.size(),
            max_chunks: manifest.chunks().len() as u64,
            deadline: limits().deadline,
        },
    )
    .unwrap();
    Fixture {
        directory,
        cache,
        bytes,
        binding,
    }
}

fn v1_binding() -> CellBep52BindingV1 {
    let f = fixture(0);
    let context = f.binding.manifest().context().clone();
    let bytes = b"independent V1 context";
    let digest = Sha256::digest(bytes).into();
    let manifest = CellManifestV1::new(
        context.clone(),
        bytes.len() as u64,
        digest,
        16_384,
        vec![CellChunkV1 {
            size: bytes.len() as u32,
            sha256: digest,
        }],
    )
    .unwrap();
    CellBep52BindingV1::from_pinned_manifest(&manifest, manifest.id(), &context).unwrap()
}

fn udp() -> (SocketAddrV4, UdpSocket) {
    let socket = UdpSocket::bind("127.0.0.1:0").unwrap();
    socket
        .set_read_timeout(Some(Duration::from_secs(2)))
        .unwrap();
    let SocketAddr::V4(address) = socket.local_addr().unwrap() else {
        unreachable!()
    };
    (address, socket)
}

fn response(
    transaction: [u8; 8],
    nodes: &[([u8; 20], SocketAddrV4)],
    peers: &[SocketAddrV4],
) -> Vec<u8> {
    let mut bytes = b"d1:rd2:id20:".to_vec();
    bytes.extend(if nodes.is_empty() { [9; 20] } else { [8; 20] });
    bytes.extend(format!("5:nodes{}:", nodes.len() * 26).as_bytes());
    for (id, address) in nodes {
        bytes.extend(id);
        bytes.extend(address.ip().octets());
        bytes.extend(address.port().to_be_bytes());
    }
    bytes.extend(b"5:token1:t6:valuesl");
    for address in peers {
        bytes.extend(b"6:");
        bytes.extend(address.ip().octets());
        bytes.extend(address.port().to_be_bytes());
    }
    bytes.extend(b"ee1:t8:");
    bytes.extend(transaction);
    bytes.extend(b"1:y1:re");
    bytes
}

fn reply(
    socket: UdpSocket,
    expected_hash: CellDigestV1,
    bytes: Vec<u8>,
) -> thread::JoinHandle<usize> {
    thread::spawn(move || {
        let mut query = [0; 1200];
        let (count, caller) = socket.recv_from(&mut query).unwrap();
        let (value, used) = decode(&query[..count]).unwrap();
        assert_eq!(used, count);
        assert_eq!(value.field(b"q").unwrap().bytes().unwrap(), b"get_peers");
        assert_eq!(value.number(b"ro").unwrap(), 1);
        assert_eq!(
            value
                .field(b"a")
                .unwrap()
                .field(b"info_hash")
                .unwrap()
                .bytes()
                .unwrap(),
            &expected_hash[..20]
        );
        socket.send_to(&bytes, caller).unwrap();
        count
    })
}

fn seed(f: &Fixture) -> (SocketAddrV4, thread::JoinHandle<CellResultV1<()>>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let SocketAddr::V4(address) = listener.local_addr().unwrap() else {
        unreachable!()
    };
    let path = f.cache.clone();
    let binding = f.binding.clone();
    let reservation = limits();
    let (ready, receive) = mpsc::channel();
    let worker = thread::spawn(move || {
        let store = CellStoreV1::open_read_only(&path)?;
        let seed = CellBep52StorageSeedV2::prepare(
            &store,
            &binding,
            CellReleaseLimitsV1 {
                max_payload_bytes: binding.manifest().size(),
                max_chunks: binding.manifest().chunks().len() as u64,
                deadline: reservation.deadline,
            },
        )?;
        ready.send(()).unwrap();
        let stream = loop {
            match listener.accept() {
                Ok((stream, _)) => break stream,
                Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                    require(
                        Instant::now() < reservation.deadline,
                        "DHT test seed deadline",
                    )?;
                    thread::sleep(Duration::from_millis(1));
                }
                Err(error) => return Err(error.into()),
            }
        };
        let mut session = CellBep52PeerSessionV1::new([91; 32], reservation)?;
        seed.serve_connection(stream, [92; 20], &mut session)
    });
    receive.recv_timeout(Duration::from_secs(2)).unwrap();
    (address, worker)
}

#[test]
fn storage_v2_one_hop_keeps_full_pin_and_counts_actual_query_and_response() {
    let f = fixture(0);
    let (address, socket) = udp();
    let response = response([7; 8], &[], &[]);
    let response_len = response.len();
    let worker = reply(socket, f.binding.info_hash(), response);
    let mut session = CellBep52PeerSessionV1::new([41; 32], limits()).unwrap();
    let report =
        query_cell_bep52_storage_dht_peers_v2(&f.binding, address, [6; 20], [7; 8], &mut session)
            .unwrap();
    assert_eq!(report.info_hash, f.binding.info_hash());
    assert_eq!(report.operation_id, [41; 32]);
    assert_eq!(session.usage().sent_bytes, worker.join().unwrap() as u64);
    assert_eq!(session.usage().received_bytes, response_len as u64);
    assert_eq!(session.usage().dht_query_attempts, 1);
    assert_eq!(session.usage().connection_attempts, 0);
    assert_eq!(session.usage().completed_fetches, 0);
}

#[test]
fn storage_v2_two_hop_then_cold_native_fetch_uses_one_original_session() {
    let f = fixture(0);
    let (peer, seed_worker) = seed(&f);
    let (first, first_socket) = udp();
    let (second, second_socket) = udp();
    let first_worker = reply(
        first_socket,
        f.binding.info_hash(),
        response([7; 8], &[([9; 20], second)], &[]),
    );
    let second_worker = reply(
        second_socket,
        f.binding.info_hash(),
        response([8; 8], &[], &[peer]),
    );
    let mut session = CellBep52PeerSessionV1::new([41; 32], limits()).unwrap();
    let deadline = session.deadline();
    let report = lookup_cell_bep52_storage_dht_peers_v2(
        &f.binding,
        &[first],
        [6; 20],
        &[[7; 8], [8; 8]],
        &CellBep52DhtEndpointPolicyV1::explicit(&[first, second, peer]).unwrap(),
        &mut session,
    )
    .unwrap();
    first_worker.join().unwrap();
    second_worker.join().unwrap();
    assert_eq!(report.successful_queries, 2);
    assert_eq!(report.info_hash, f.binding.info_hash());
    assert_eq!(report.peer_candidates, [peer]);
    let before = session.usage().clone();
    let destination =
        CellStoreV1::open(&f.directory.path().join("destination.sqlite"), config()).unwrap();
    let peers: Vec<_> = report
        .peer_candidates
        .into_iter()
        .map(SocketAddr::V4)
        .collect();
    let fetched =
        fetch_cell_bep52_storage_v2(&destination, &f.binding, &peers, [93; 20], &mut session)
            .unwrap();
    seed_worker.join().unwrap().unwrap();
    assert_eq!(fetched.cached_chunks, 0);
    assert_eq!(fetched.downloaded_chunks, 2);
    assert_eq!(fetched.downloaded_bytes, f.bytes.len() as u64);
    destination.verify_complete(f.binding.manifest()).unwrap();
    assert_eq!(session.operation_id(), [41; 32]);
    assert_eq!(session.deadline(), deadline);
    assert_eq!(session.usage().dht_query_attempts, 2);
    assert_eq!(session.usage().connection_attempts, 1);
    assert_eq!(session.usage().completed_fetches, 1);
    assert!(session.usage().received_bytes > before.received_bytes + f.bytes.len() as u64);
}

#[test]
fn storage_v2_discovery_does_not_refund_connections_for_payload_fetch() {
    let f = fixture(0);
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let SocketAddr::V4(peer) = listener.local_addr().unwrap() else {
        unreachable!()
    };
    let (address, socket) = udp();
    let worker = reply(
        socket,
        f.binding.info_hash(),
        response([7; 8], &[], &[peer]),
    );
    let mut reservation = limits();
    reservation.max_connections = 1;
    let mut session = CellBep52PeerSessionV1::new([41; 32], reservation).unwrap();
    let report =
        query_cell_bep52_storage_dht_peers_v2(&f.binding, address, [6; 20], [7; 8], &mut session)
            .unwrap();
    worker.join().unwrap();
    let before = session.usage().clone();
    let destination =
        CellStoreV1::open(&f.directory.path().join("destination.sqlite"), config()).unwrap();
    assert_eq!(report.peer_candidates, [peer]);
    assert!(fetch_cell_bep52_storage_v2(
        &destination,
        &f.binding,
        &[peer.into()],
        [93; 20],
        &mut session
    )
    .is_err());
    assert_eq!(*session.usage(), before);
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
    assert_eq!(
        listener.accept().unwrap_err().kind(),
        io::ErrorKind::WouldBlock
    );
}

#[test]
fn storage_v2_discovered_wrong_swarm_never_publishes_payload() {
    let wanted = fixture(0);
    let wrong = fixture(1);
    assert_ne!(wanted.binding.info_hash(), wrong.binding.info_hash());
    let (peer, seed_worker) = seed(&wrong);
    let (address, socket) = udp();
    let worker = reply(
        socket,
        wanted.binding.info_hash(),
        response([7; 8], &[], &[peer]),
    );
    let mut session = CellBep52PeerSessionV1::new([41; 32], limits()).unwrap();
    query_cell_bep52_storage_dht_peers_v2(&wanted.binding, address, [6; 20], [7; 8], &mut session)
        .unwrap();
    worker.join().unwrap();
    let destination = CellStoreV1::open(
        &wanted.directory.path().join("destination.sqlite"),
        config(),
    )
    .unwrap();
    assert!(fetch_cell_bep52_storage_v2(
        &destination,
        &wanted.binding,
        &[peer.into()],
        [93; 20],
        &mut session
    )
    .is_err());
    assert!(seed_worker.join().unwrap().is_err());
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
    assert_eq!(session.usage().dht_query_attempts, 1);
    assert_eq!(session.usage().connection_attempts, 1);
    assert_eq!(session.usage().completed_fetches, 0);
    assert!(session.usage().refused_connections > 0);
}

#[test]
fn storage_v2_and_v1_share_transaction_replay_and_failure_accounting() {
    let f = fixture(0);
    let (address, socket) = udp();
    let worker = reply(socket, f.binding.info_hash(), vec![b'x'; 16_384]);
    let mut session = CellBep52PeerSessionV1::new([41; 32], limits()).unwrap();
    assert!(query_cell_bep52_storage_dht_peers_v2(
        &f.binding,
        address,
        [6; 20],
        [7; 8],
        &mut session
    )
    .is_err());
    worker.join().unwrap();
    assert_eq!(session.usage().received_bytes, 16_384);
    assert_eq!(session.usage().refused_dht_queries, 1);
    let before = session.usage().clone();
    let (silent, socket) = udp();
    socket.set_nonblocking(true).unwrap();
    assert!(
        query_cell_bep52_dht_peers(&v1_binding(), silent, [6; 20], [7; 8], &mut session).is_err()
    );
    assert_eq!(*session.usage(), before);
    assert_eq!(
        socket.recv_from(&mut [0; 1200]).unwrap_err().kind(),
        io::ErrorKind::WouldBlock
    );
}

#[test]
fn storage_v2_lookup_enforces_endpoint_policy_before_network() {
    let f = fixture(0);
    let (denied, socket) = udp();
    socket.set_nonblocking(true).unwrap();
    let (allowed, _guard) = udp();
    let mut session = CellBep52PeerSessionV1::new([41; 32], limits()).unwrap();
    let before = session.usage().clone();
    assert!(lookup_cell_bep52_storage_dht_peers_v2(
        &f.binding,
        &[denied],
        [6; 20],
        &[[7; 8]],
        &CellBep52DhtEndpointPolicyV1::explicit(&[allowed]).unwrap(),
        &mut session
    )
    .is_err());
    assert_eq!(*session.usage(), before);
    assert_eq!(
        socket.recv_from(&mut [0; 1200]).unwrap_err().kind(),
        io::ErrorKind::WouldBlock
    );
}

#[test]
fn storage_v2_lookup_observes_the_original_latched_cancellation() {
    let f = fixture(0);
    let (address, socket) = udp();
    socket.set_nonblocking(true).unwrap();
    let mut session = CellBep52PeerSessionV1::new([41; 32], limits()).unwrap();
    let cancel = session.cancellation_handle();
    cancel.store(true, Ordering::Relaxed);
    assert!(query_cell_bep52_storage_dht_peers_v2(
        &f.binding,
        address,
        [6; 20],
        [7; 8],
        &mut session
    )
    .is_err());
    cancel.store(false, Ordering::Relaxed);
    assert!(lookup_cell_bep52_storage_dht_peers_v2(
        &f.binding,
        &[address],
        [6; 20],
        &[[7; 8]],
        &CellBep52DhtEndpointPolicyV1::explicit(&[address]).unwrap(),
        &mut session
    )
    .is_err());
    assert_eq!(session.usage().dht_query_attempts, 0);
    assert_eq!(
        socket.recv_from(&mut [0; 1200]).unwrap_err().kind(),
        io::ErrorKind::WouldBlock
    );
}
