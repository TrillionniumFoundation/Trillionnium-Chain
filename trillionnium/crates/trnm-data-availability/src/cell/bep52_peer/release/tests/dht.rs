use super::*;
use std::net::{SocketAddrV4, UdpSocket};

fn udp() -> (SocketAddrV4, UdpSocket) {
    let socket = UdpSocket::bind("127.0.0.1:0").unwrap();
    socket
        .set_read_timeout(Some(Duration::from_secs(2)))
        .unwrap();
    let SocketAddr::V4(endpoint) = socket.local_addr().unwrap() else {
        unreachable!()
    };
    (endpoint, socket)
}

fn response(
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

fn serve(socket: UdpSocket, hash: CellDigestV1, response: Vec<u8>) -> thread::JoinHandle<usize> {
    thread::spawn(move || {
        let mut bytes = [0; 1200];
        let (count, caller) = socket.recv_from(&mut bytes).unwrap();
        let (query, used) = decode(&bytes[..count]).unwrap();
        assert_eq!(used, count);
        assert_eq!(query.field(b"q").unwrap().bytes().unwrap(), b"get_peers");
        assert_eq!(query.number(b"ro").unwrap(), 1);
        assert_eq!(
            query
                .field(b"a")
                .unwrap()
                .field(b"info_hash")
                .unwrap()
                .bytes()
                .unwrap(),
            &hash[..20]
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
fn release_member_dht_and_real_tcp_share_the_original_connection_reservation() {
    let (directory, source, snapshot) = fixture();
    let deadline = Instant::now() + Duration::from_secs(10);
    let plan = plan(&source, &snapshot, deadline);
    let pin = plan.commitment();
    let reservation = limits(&plan, deadline, 2, 1);
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let mut session =
        CellBep52ReleaseSessionV2::new([61; 32], &plan, pin, &expected.version, reservation)
            .unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let SocketAddr::V4(peer) = listener.local_addr().unwrap() else {
        unreachable!()
    };
    let (endpoint, socket) = udp();
    let binding = plan.bindings()[0].clone();
    let dht = serve(
        socket,
        binding.info_hash(),
        response([7; 8], [1; 20], &[], &[peer]),
    );
    let source_path = directory.path().join("cache.sqlite");
    let source_binding = binding.clone();
    let worker = thread::spawn(move || -> CellResultV1<()> {
        let store = CellStoreV1::open_read_only(&source_path)?;
        let seed = CellBep52StorageSeedV2::prepare(
            &store,
            &source_binding,
            CellReleaseLimitsV1 {
                max_payload_bytes: source_binding.manifest().size(),
                max_chunks: source_binding.manifest().chunks().len() as u64,
                deadline,
            },
        )?;
        let stream = accept_until(&listener, deadline)?;
        let mut owner = CellBep52PeerSessionV1::new(
            [62; 32],
            CellBep52PeerLimitsV1 {
                deadline,
                request_timeout: Duration::from_secs(5),
                max_connections: 1,
                max_received_bytes: 1 << 20,
                max_sent_bytes: 1 << 20,
                max_messages: 4000,
            },
        )?;
        seed.serve_connection(stream, *b"-CV2001-seed-peer001", &mut owner)
    });
    let hints = session
        .query_member_dht(0, pin, &expected.version, endpoint, [6; 20], [7; 8])
        .unwrap();
    let dht_bytes = dht.join().unwrap();
    assert_eq!(hints.info_hash, binding.info_hash());
    assert_eq!(hints.peer_candidates, vec![peer]);
    let destination =
        CellStoreV1::open(&directory.path().join("dht-received.sqlite"), config()).unwrap();
    let acquired = session.fetch_member(
        &destination,
        0,
        pin,
        &expected.version,
        &[peer.into()],
        *b"-CV2001-read-peer001",
    );
    worker.join().unwrap().unwrap();
    assert_eq!(
        acquired.unwrap().payload_sha256,
        binding.manifest().payload_sha256()
    );
    assert_eq!(session.usage().dht_query_attempts, 1);
    assert_eq!(session.usage().connection_attempts, 1);
    assert_eq!(session.usage().completed_fetches, 1);
    assert!(session.usage().received_bytes > dht_bytes as u64);
    assert_eq!(session.deadline(), deadline);
    let before = session.usage().clone();
    assert!(session
        .query_member_dht(1, pin, &expected.version, endpoint, [6; 20], [8; 8])
        .is_err());
    assert!(session
        .fetch_member(
            &destination,
            1,
            pin,
            &expected.version,
            &[peer.into()],
            *b"-CV2001-read-peer001"
        )
        .is_err());
    assert_eq!(*session.usage(), before);
    assert_eq!(session.readback_usage().completed, 0);
}

#[test]
fn release_member_dht_rechecks_plan_loader_and_member_before_network_effects() {
    let (_directory, source, snapshot) = fixture();
    let deadline = Instant::now() + Duration::from_secs(5);
    let plan = plan(&source, &snapshot, deadline);
    let pin = plan.commitment();
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let mut session = CellBep52ReleaseSessionV2::new(
        [63; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 2, 1),
    )
    .unwrap();
    let (endpoint, listener) = udp();
    let policy = CellBep52DhtEndpointPolicyV1::explicit(&[endpoint]).unwrap();
    let bootstraps = [endpoint];
    let transactions = [[7; 8]];
    let request = || CellBep52DhtLookupRequestV1 {
        bootstraps: &bootstraps,
        node_id: [6; 20],
        transaction_ids: &transactions,
        policy: &policy,
    };
    let wrong = CellVersionLoaderContextV1 {
        commitment: [99; 64],
        model: expected.version.model,
        environment: expected.version.environment,
    };
    let before = session.usage().clone();
    for (index, candidate_pin, loader) in [
        (0, [99; 64], &expected.version),
        (0, pin, &wrong),
        (plan.bindings().len(), pin, &expected.version),
    ] {
        assert!(session
            .query_member_dht(index, candidate_pin, loader, endpoint, [6; 20], [7; 8])
            .is_err());
        assert!(session
            .lookup_member_dht(index, candidate_pin, loader, request())
            .is_err());
        assert_eq!(*session.usage(), before);
    }
    assert_silent(&listener);
}

#[test]
fn release_member_dht_lookup_keeps_the_shared_budget_and_does_not_follow_an_excess_hop() {
    let (_directory, source, snapshot) = fixture();
    let deadline = Instant::now() + Duration::from_secs(5);
    let plan = plan(&source, &snapshot, deadline);
    let pin = plan.commitment();
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let mut session = CellBep52ReleaseSessionV2::new(
        [64; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 1, 1),
    )
    .unwrap();
    let (first, first_socket) = udp();
    let (second, second_socket) = udp();
    let worker = serve(
        first_socket,
        plan.bindings()[0].info_hash(),
        response([7; 8], [1; 20], &[([2; 20], second)], &[]),
    );
    let policy = CellBep52DhtEndpointPolicyV1::explicit(&[first, second]).unwrap();
    let report = session
        .lookup_member_dht(
            0,
            pin,
            &expected.version,
            CellBep52DhtLookupRequestV1 {
                bootstraps: &[first],
                node_id: [6; 20],
                transaction_ids: &[[7; 8], [8; 8]],
                policy: &policy,
            },
        )
        .unwrap();
    let received = worker.join().unwrap();
    assert_eq!(report.info_hash, plan.bindings()[0].info_hash());
    assert_eq!(report.queried_endpoints, vec![first]);
    assert_eq!(report.stop, CellBep52DhtLookupStopV1::SessionBudget);
    assert_eq!(session.usage().received_bytes, received as u64);
    assert_eq!(session.usage().dht_query_attempts, 1);
    assert_eq!(session.usage().connection_attempts, 0);
    assert_eq!(session.deadline(), deadline);
    assert_silent(&second_socket);
}

#[test]
fn release_member_dht_failure_and_cancellation_survive_later_member_calls() {
    let (_directory, source, snapshot) = fixture();
    let deadline = Instant::now() + Duration::from_secs(5);
    let plan = plan(&source, &snapshot, deadline);
    let pin = plan.commitment();
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let mut session = CellBep52ReleaseSessionV2::new(
        [65; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 2, 1),
    )
    .unwrap();
    let (endpoint, listener) = udp();
    let worker = serve(
        listener,
        plan.bindings()[0].info_hash(),
        response([8; 8], [1; 20], &[], &[]),
    );
    assert!(session
        .query_member_dht(0, pin, &expected.version, endpoint, [6; 20], [7; 8])
        .is_err());
    let received = worker.join().unwrap();
    assert_eq!(session.usage().received_bytes, received as u64);
    assert_eq!(session.usage().refused_dht_queries, 1);
    assert_eq!(session.refusals().len(), 1);
    let before = session.usage().clone();
    assert!(session
        .query_member_dht(1, pin, &expected.version, endpoint, [6; 20], [7; 8])
        .is_err());
    assert_eq!(*session.usage(), before);
    let cancellation = session.cancellation_handle();
    cancellation.store(true, Ordering::SeqCst);
    assert!(session
        .query_member_dht(1, pin, &expected.version, endpoint, [6; 20], [9; 8])
        .is_err());
    cancellation.store(false, Ordering::SeqCst);
    assert!(session
        .query_member_dht(1, pin, &expected.version, endpoint, [6; 20], [9; 8])
        .is_err());
    assert_eq!(*session.usage(), before);
}

#[test]
fn release_dht_uses_declared_release_bound_without_widening_public_v1() {
    let (_directory, source, snapshot) = fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let pin = plan.commitment();
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let reservation = limits(&plan, deadline, 9, 1);
    assert!(CellBep52PeerSessionV1::new(
        [67; 32],
        CellBep52PeerLimitsV1 {
            deadline,
            request_timeout: Duration::from_secs(2),
            max_connections: 9,
            max_received_bytes: 1 << 20,
            max_sent_bytes: 1 << 20,
            max_messages: 128,
        },
    )
    .is_err());
    let mut release =
        CellBep52ReleaseSessionV2::new([68; 32], &plan, pin, &expected.version, reservation)
            .unwrap();
    for n in 1_u8..=9 {
        let index = (n as usize - 1) % plan.bindings().len();
        let binding = &plan.bindings()[index];
        let (endpoint, socket) = udp();
        let transaction = [n; 8];
        let worker = serve(
            socket,
            binding.info_hash(),
            response(transaction, [1; 20], &[], &[]),
        );
        let hints = release
            .query_member_dht(
                index,
                pin,
                &expected.version,
                endpoint,
                [6; 20],
                transaction,
            )
            .unwrap();
        assert_eq!(hints.info_hash, binding.info_hash());
        assert_eq!(hints.operation_id, [68; 32]);
        assert!(worker.join().unwrap() > 0);
        assert_eq!(release.usage().dht_query_attempts, u64::from(n));
        assert_eq!(release.usage().connection_attempts, 0);
        assert_eq!(release.deadline(), deadline);
    }
    let before = release.usage().clone();
    let (endpoint, socket) = udp();
    assert!(release
        .query_member_dht(0, pin, &expected.version, endpoint, [6; 20], [10; 8])
        .is_err());
    assert_silent(&socket);
    assert_eq!(release.usage(), &before);
    assert_eq!(
        release.readback_usage(),
        &CellBep52ReleaseReadUsageV2::default()
    );
}
