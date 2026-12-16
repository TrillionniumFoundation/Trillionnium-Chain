//! Positive local protocol checks for composing setup and data-phase timers.
use super::*;
use crate::cell::CellBep52PeerLimitsV1;
use std::{
    io::{Read, Write},
    net::TcpListener,
    sync::atomic::Ordering,
};

fn connected(request_timeout: Duration) -> (ActivePeer, TcpStream, CellBep52PeerSessionV1) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    let stream = TcpStream::connect_timeout(&address, Duration::from_secs(1)).unwrap();
    listener.set_nonblocking(true).unwrap();
    let (remote, _) = listener.accept().unwrap();
    stream.set_nonblocking(true).unwrap();
    stream.set_nodelay(true).unwrap();
    remote.set_nodelay(true).unwrap();
    remote
        .set_read_timeout(Some(Duration::from_secs(1)))
        .unwrap();
    remote
        .set_write_timeout(Some(Duration::from_secs(1)))
        .unwrap();
    let mut session = CellBep52PeerSessionV1::new(
        [213; 32],
        CellBep52PeerLimitsV1 {
            deadline: Instant::now() + Duration::from_secs(2),
            request_timeout,
            max_connections: 2,
            max_received_bytes: 1 << 20,
            max_sent_bytes: 1 << 20,
            max_messages: 128,
        },
    )
    .unwrap();
    session.connection().unwrap();
    (
        ActivePeer {
            address,
            stream,
            state: PeerState::new(1),
            incoming: IncomingFrame::default(),
            outgoing: VecDeque::new(),
            chunk: None,
            choke_deadline: None,
        },
        remote,
        session,
    )
}

fn deliver(
    peer: &mut ActivePeer,
    remote: &mut TcpStream,
    session: &mut CellBep52PeerSessionV1,
    body: &[u8],
) {
    let expected = session.usage().received_bytes + 4 + body.len() as u64;
    remote
        .write_all(&(body.len() as u32).to_be_bytes())
        .unwrap();
    remote.write_all(body).unwrap();
    let policy = CellBep52StorageRequestWindowV1::new(1).unwrap();
    while session.usage().received_bytes < expected {
        peer.step(policy, session).unwrap();
    }
    assert_eq!(session.usage().received_bytes, expected);
}

#[test]
fn initial_service_and_legal_choke_cycles_keep_one_deadline_per_episode() {
    let (mut peer, mut remote, mut session) = connected(Duration::from_millis(500));
    let policy = CellBep52StorageRequestWindowV1::new(1).unwrap();
    assert!(peer.choke_deadline.is_none());
    peer.step(policy, &mut session).unwrap();
    let first = peer.choke_deadline.unwrap();
    assert!(first <= session.deadline());
    deliver(&mut peer, &mut remote, &mut session, &[0]);
    deliver(&mut peer, &mut remote, &mut session, &[]);
    assert_eq!(peer.choke_deadline, Some(first));
    deliver(&mut peer, &mut remote, &mut session, &[1]);
    assert!(peer.choke_deadline.is_none());
    deliver(&mut peer, &mut remote, &mut session, &[0]);
    let second = peer.choke_deadline.unwrap();
    assert!(second >= first && second <= session.deadline());
    deliver(&mut peer, &mut remote, &mut session, &[0]);
    assert_eq!(peer.choke_deadline, Some(second));
    assert_eq!(session.usage().connection_attempts, 1);
    assert_eq!(session.operation_id(), [213; 32]);
}

#[test]
fn original_pending_timer_and_caller_cancellation_survive_a_choke_episode() {
    let (mut peer, mut remote, mut session) = connected(Duration::from_millis(500));
    let policy = CellBep52StorageRequestWindowV1::new(1).unwrap();
    let payload = vec![17_u8; 32_768];
    peer.state.choked = false;
    peer.chunk =
        Some(ChunkStaging::new(0, Sha256::digest(&payload).into(), 32_768, &mut session).unwrap());
    peer.step(policy, &mut session).unwrap();
    let original = peer.chunk.as_mut().unwrap().deadline(&mut session).unwrap();
    let mut request = [0; 17];
    remote.read_exact(&mut request).unwrap();
    assert_eq!(&request[4..], &block_request(6, 0, 0, 16_384));
    deliver(&mut peer, &mut remote, &mut session, &[0]);
    let episode = peer.choke_deadline.unwrap();
    assert!(original <= episode);
    assert_eq!(
        peer.chunk.as_mut().unwrap().deadline(&mut session).unwrap(),
        original
    );
    let mut body = vec![7];
    body.extend_from_slice(&0_u32.to_be_bytes());
    body.extend_from_slice(&0_u32.to_be_bytes());
    body.extend_from_slice(&payload[..16_384]);
    deliver(&mut peer, &mut remote, &mut session, &body);
    assert!(!peer.chunk.as_ref().unwrap().complete());
    peer.step(policy, &mut session).unwrap();
    deliver(&mut peer, &mut remote, &mut session, &[0]);
    assert_eq!(peer.choke_deadline, Some(episode));
    let cancellation = session.cancellation_handle();
    let before = session.usage().clone();
    cancellation.store(true, Ordering::Release);
    assert!(peer.step(policy, &mut session).is_err());
    assert_eq!(*session.usage(), before);
    cancellation.store(false, Ordering::Release);
    assert!(peer.step(policy, &mut session).is_err());
    assert_eq!(*session.usage(), before);
}

#[test]
fn original_owner_deadline_caps_all_legal_choke_episodes() {
    let (mut peer, mut remote, mut session) = connected(Duration::from_secs(5));
    let policy = CellBep52StorageRequestWindowV1::new(1).unwrap();
    let absolute = session.deadline();
    peer.step(policy, &mut session).unwrap();
    assert_eq!(peer.choke_deadline, Some(absolute));
    deliver(&mut peer, &mut remote, &mut session, &[1]);
    deliver(&mut peer, &mut remote, &mut session, &[0]);
    assert_eq!(peer.choke_deadline, Some(absolute));
    assert_eq!(session.deadline(), absolute);
}
