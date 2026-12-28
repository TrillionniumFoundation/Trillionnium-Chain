use super::*;
use crate::cell::{
    lookup_cell_bep52_storage_dht_peers, query_cell_bep52_storage_dht_peers, CellChunkV1,
    CellContextV1, CellManifestV1, CellReleaseLimitsV1,
};
use std::{io::Cursor, net::TcpListener, thread};

fn storage_binding() -> CellBep52StorageBindingV2 {
    let context = CellContextV1 {
        family: "storage-dht-test".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime: [5; 32],
    };
    let bytes: Vec<_> = (0..65_537).map(|index| (index % 251) as u8).collect();
    let manifest = CellManifestV1::new(
        context.clone(),
        bytes.len() as u64,
        Sha256::digest(&bytes).into(),
        32_768,
        bytes
            .chunks(32_768)
            .map(|chunk| CellChunkV1 {
                size: chunk.len() as u32,
                sha256: Sha256::digest(chunk).into(),
            })
            .collect(),
    )
    .unwrap();
    // This actual larger-piece mapping cannot enter the legacy V1 API.
    assert!(CellBep52BindingV1::from_pinned_manifest(&manifest, manifest.id(), &context,).is_err());
    CellBep52StorageBindingV2::from_pinned_reader(
        &manifest,
        manifest.id(),
        &context,
        &mut Cursor::new(&bytes),
        CellReleaseLimitsV1 {
            max_payload_bytes: bytes.len() as u64,
            max_chunks: manifest.chunks().len() as u64,
            deadline: Instant::now() + Duration::from_secs(5),
        },
    )
    .unwrap()
}

fn session() -> CellBep52PeerSessionV1 {
    CellBep52PeerSessionV1::new(
        [51; 32],
        CellBep52PeerLimitsV1 {
            deadline: Instant::now() + Duration::from_secs(5),
            request_timeout: Duration::from_millis(500),
            max_connections: 8,
            max_received_bytes: 8 * 65_536,
            max_sent_bytes: 8192,
            max_messages: 32,
        },
    )
    .unwrap()
}

fn socket() -> (SocketAddrV4, UdpSocket) {
    let socket = UdpSocket::bind("127.0.0.1:0").unwrap();
    socket
        .set_read_timeout(Some(Duration::from_secs(2)))
        .unwrap();
    let SocketAddr::V4(address) = socket.local_addr().unwrap() else {
        unreachable!()
    };
    (address, socket)
}

fn reply(
    transaction: [u8; 8],
    id: [u8; 20],
    nodes: &[([u8; 20], SocketAddrV4)],
    peers: &[SocketAddrV4],
) -> Vec<u8> {
    let mut bytes = b"d1:rd2:id20:".to_vec();
    bytes.extend(id);
    bytes.extend(format!("5:nodes{}:", nodes.len() * 26).as_bytes());
    for (node, address) in nodes {
        bytes.extend(node);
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

fn serve(
    socket: UdpSocket,
    expected_hash: CellDigestV1,
    transaction: [u8; 8],
    response: Vec<u8>,
) -> thread::JoinHandle<usize> {
    thread::spawn(move || {
        let mut bytes = [0; 1200];
        let (count, caller) = socket.recv_from(&mut bytes).unwrap();
        let (query, used) = decode(&bytes[..count]).unwrap();
        assert_eq!(used, count);
        assert_eq!(query.field(b"q").unwrap().bytes().unwrap(), b"get_peers");
        assert_eq!(query.number(b"ro").unwrap(), 1);
        assert_eq!(query.field(b"t").unwrap().bytes().unwrap(), transaction);
        assert_eq!(
            query
                .field(b"a")
                .unwrap()
                .field(b"info_hash")
                .unwrap()
                .bytes()
                .unwrap(),
            &expected_hash[..20],
        );
        socket.send_to(&response, caller).unwrap();
        response.len()
    })
}

fn assert_silent(socket: &UdpSocket) {
    socket.set_nonblocking(true).unwrap();
    assert_eq!(
        socket.recv_from(&mut [0; 1200]).unwrap_err().kind(),
        io::ErrorKind::WouldBlock
    );
}

#[test]
fn storage_v2_udp_queries_the_larger_piece_infohash_and_retains_all_32_bytes() {
    let binding = storage_binding();
    let (endpoint, listener) = socket();
    let peer = "127.0.0.1:6881".parse().unwrap();
    let worker = serve(
        listener,
        binding.info_hash(),
        [7; 8],
        reply([7; 8], [1; 20], &[], &[peer]),
    );
    let mut session = session();
    let original_deadline = session.deadline();
    let report =
        query_cell_bep52_storage_dht_peers(&binding, endpoint, [6; 20], [7; 8], &mut session)
            .unwrap();
    let received = worker.join().unwrap();
    assert_eq!(report.info_hash, binding.info_hash());
    assert_eq!(report.operation_id, session.operation_id());
    assert_eq!(report.peer_candidates, vec![peer]);
    assert_eq!(session.deadline(), original_deadline);
    assert_eq!(session.usage().received_bytes, received as u64);
    assert_eq!(session.usage().dht_query_attempts, 1);
    assert_eq!(session.usage().connection_attempts, 0);
    assert_eq!(session.usage().completed_fetches, 0);
}

#[test]
fn storage_v2_lookup_follows_only_admitted_nodes_and_never_dials_returned_peers() {
    let binding = storage_binding();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let SocketAddr::V4(peer) = listener.local_addr().unwrap() else {
        unreachable!()
    };
    let peer_udp = UdpSocket::bind(peer).unwrap();
    let (first, first_socket) = socket();
    let (second, second_socket) = socket();
    let (unlisted, unlisted_socket) = socket();
    let first_worker = serve(
        first_socket,
        binding.info_hash(),
        [7; 8],
        reply(
            [7; 8],
            [1; 20],
            &[([2; 20], second), ([3; 20], unlisted)],
            &[unlisted],
        ),
    );
    let second_worker = serve(
        second_socket,
        binding.info_hash(),
        [8; 8],
        reply([8; 8], [2; 20], &[], &[peer]),
    );
    let policy = CellBep52DhtEndpointPolicyV1::explicit(&[first, second, peer]).unwrap();
    let mut session = session();
    let report = lookup_cell_bep52_storage_dht_peers(
        &binding,
        &[first],
        [6; 20],
        &[[7; 8], [8; 8]],
        &policy,
        &mut session,
    )
    .unwrap();
    let received = first_worker.join().unwrap() + second_worker.join().unwrap();
    assert_eq!(report.info_hash, binding.info_hash());
    assert_eq!(report.queried_endpoints, vec![first, second]);
    assert_eq!(report.peer_candidates, vec![peer]);
    assert_eq!(report.successful_queries, 2);
    assert_eq!(report.rejected_candidates, 2);
    assert_eq!(session.usage().received_bytes, received as u64);
    assert_eq!(session.usage().dht_query_attempts, 2);
    assert_eq!(session.usage().connection_attempts, 0);
    assert_eq!(session.usage().completed_fetches, 0);
    assert_silent(&unlisted_socket);
    assert_silent(&peer_udp);
    assert_eq!(
        listener.accept().unwrap_err().kind(),
        io::ErrorKind::WouldBlock
    );
}

#[test]
fn storage_v2_and_legacy_v1_keep_distinct_targets_but_share_transaction_replay_state() {
    let binding = storage_binding();
    let context = binding.manifest().context().clone();
    let bytes = b"original legacy DHT profile";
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
    let legacy =
        CellBep52BindingV1::from_pinned_manifest(&manifest, manifest.id(), &context).unwrap();
    assert_ne!(legacy.info_hash(), binding.info_hash());
    let (first, first_socket) = socket();
    let (second, second_socket) = socket();
    let first_worker = serve(
        first_socket,
        legacy.info_hash(),
        [7; 8],
        reply([7; 8], [1; 20], &[], &[]),
    );
    let second_worker = serve(
        second_socket,
        binding.info_hash(),
        [8; 8],
        reply([8; 8], [2; 20], &[], &[]),
    );
    let mut session = session();
    let original_deadline = session.deadline();
    let old = query_cell_bep52_dht_peers(&legacy, first, [6; 20], [7; 8], &mut session).unwrap();
    first_worker.join().unwrap();
    let before = session.usage().clone();
    assert!(
        query_cell_bep52_storage_dht_peers(&binding, second, [6; 20], [7; 8], &mut session)
            .is_err()
    );
    assert_eq!(*session.usage(), before);
    let current =
        query_cell_bep52_storage_dht_peers(&binding, second, [6; 20], [8; 8], &mut session)
            .unwrap();
    second_worker.join().unwrap();
    assert_eq!(old.info_hash, legacy.info_hash());
    assert_eq!(current.info_hash, binding.info_hash());
    assert_eq!(session.usage().dht_query_attempts, 2);
    assert_eq!(session.deadline(), original_deadline);
}

#[test]
fn storage_v2_wrong_transaction_and_oversize_responses_keep_full_failure_costs() {
    let binding = storage_binding();
    for response in [reply([9; 8], [1; 20], &[], &[]), vec![b'x'; 16_384]] {
        let count = response.len();
        let (endpoint, listener) = socket();
        let worker = serve(listener, binding.info_hash(), [7; 8], response);
        let mut session = session();
        assert!(query_cell_bep52_storage_dht_peers(
            &binding,
            endpoint,
            [6; 20],
            [7; 8],
            &mut session
        )
        .is_err());
        worker.join().unwrap();
        assert_eq!(session.usage().received_bytes, count as u64);
        assert_eq!(session.usage().dht_query_attempts, 1);
        assert_eq!(session.usage().refused_dht_queries, 1);
        assert_eq!(session.refusals().len(), 1);
        let before = session.usage().clone();
        assert!(query_cell_bep52_storage_dht_peers(
            &binding,
            endpoint,
            [6; 20],
            [7; 8],
            &mut session
        )
        .is_err());
        assert_eq!(*session.usage(), before);
    }
}

#[test]
fn storage_v2_exhausted_original_limits_refuse_before_any_udp_effect() {
    let binding = storage_binding();
    let (endpoint, listener) = socket();
    for case in 0..5 {
        let mut session = session();
        match case {
            0 => session.limits.max_received_bytes = 65_535,
            1 => session.limits.max_messages = 1,
            2 => session.limits.max_sent_bytes = 1,
            3 => session.usage.connection_attempts = session.limits.max_connections,
            _ => session.limits.deadline = Instant::now(),
        }
        let before = session.usage().clone();
        assert!(query_cell_bep52_storage_dht_peers(
            &binding,
            endpoint,
            [6; 20],
            [7; 8],
            &mut session
        )
        .is_err());
        assert_eq!(*session.usage(), before);
        assert_silent(&listener);
    }
}

#[test]
fn storage_v2_lookup_preserves_policy_budget_and_latched_cancellation() {
    let binding = storage_binding();
    let (endpoint, listener) = socket();
    let public = CellBep52DhtEndpointPolicyV1::public_ipv4();
    let explicit = CellBep52DhtEndpointPolicyV1::explicit(&[endpoint]).unwrap();
    let mut session = session();
    assert!(lookup_cell_bep52_storage_dht_peers(
        &binding,
        &[endpoint],
        [6; 20],
        &[[7; 8]],
        &public,
        &mut session
    )
    .is_err());
    assert_eq!(session.usage().dht_query_attempts, 0);
    session.limits.max_received_bytes = 65_535;
    let report = lookup_cell_bep52_storage_dht_peers(
        &binding,
        &[endpoint],
        [6; 20],
        &[[7; 8]],
        &explicit,
        &mut session,
    )
    .unwrap();
    assert_eq!(report.stop, CellBep52DhtLookupStopV1::SessionBudget);
    assert!(report.queried_endpoints.is_empty());
    let cancellation = session.cancellation_handle();
    cancellation.store(true, Ordering::SeqCst);
    assert!(
        query_cell_bep52_storage_dht_peers(&binding, endpoint, [6; 20], [7; 8], &mut session)
            .is_err()
    );
    cancellation.store(false, Ordering::SeqCst);
    assert!(lookup_cell_bep52_storage_dht_peers(
        &binding,
        &[endpoint],
        [6; 20],
        &[[7; 8]],
        &explicit,
        &mut session
    )
    .is_err());
    assert_eq!(session.usage().dht_query_attempts, 0);
    assert_silent(&listener);
}
