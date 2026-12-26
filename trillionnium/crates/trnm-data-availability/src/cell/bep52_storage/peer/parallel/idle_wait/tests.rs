//! Owned loopback checks and deterministic local syscall-error branches.
use super::*;
use crate::cell::CellBep52PeerLimitsV1;
use std::{io::Write, net::TcpListener, sync::atomic::Ordering};

fn connected() -> (ActivePeer, TcpStream, CellBep52PeerSessionV1) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    let stream = TcpStream::connect_timeout(&address, Duration::from_secs(1)).unwrap();
    let (remote, _) = listener.accept().unwrap();
    stream.set_nonblocking(true).unwrap();
    stream.set_nodelay(true).unwrap();
    remote.set_nodelay(true).unwrap();
    remote
        .set_write_timeout(Some(Duration::from_secs(1)))
        .unwrap();
    let mut session = CellBep52PeerSessionV1::new(
        [235; 32],
        CellBep52PeerLimitsV1 {
            deadline: Instant::now() + Duration::from_secs(2),
            request_timeout: Duration::from_millis(100),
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

fn controller() -> CellBep52StorageWaitV1 {
    CellBep52StorageWaitV1::new(
        CellBep52StorageServiceScheduleV1::RoundRobin(
            CellBep52StorageServiceQuantumV1::UpTo64Steps,
        ),
        CellBep52StorageWaitKindV1::SocketReadiness1ms,
    )
}

#[test]
fn readable_socket_is_only_a_hint_and_empty_writer_does_not_spin() {
    let (mut peer, mut remote, mut session) = connected();
    let mut wait = controller();
    let before = session.usage().clone();
    let absolute = session.deadline();
    loop {
        match wait
            .wait(std::slice::from_ref(&peer), &[], &mut session)
            .unwrap()
        {
            Outcome::TimedOut => break,
            Outcome::Interrupted | Outcome::GuardSlept => {}
            other => panic!("unexpected event on an empty readable-only socket: {other:?}"),
        }
    }
    assert_eq!(session.usage(), &before);
    assert!(wait.observation.counts[Count::Poll as usize].unwrap() >= 1);
    assert_eq!(wait.observation.counts[Count::Ready as usize], Some(0));
    remote.write_all(&[0_u8; 4]).unwrap(); // Ordinary keepalive, not a chunk.
    loop {
        match wait
            .wait(std::slice::from_ref(&peer), &[], &mut session)
            .unwrap()
        {
            Outcome::Ready => break,
            Outcome::TimedOut | Outcome::Interrupted | Outcome::GuardSlept => {}
            other => panic!("unexpected wake: {other:?}"),
        }
    }
    assert_eq!(session.usage(), &before);
    assert!(peer.chunk.is_none());
    assert_eq!(session.deadline(), absolute);
    assert!(peer
        .step(
            CellBep52StorageRequestWindowV1::new(1).unwrap(),
            &mut session
        )
        .unwrap());
    assert_eq!(session.usage().received_bytes, before.received_bytes + 4);
    assert_eq!(session.usage().completed_fetches, 0);
    assert!(wait.report().complete());
}

#[test]
fn expired_peer_deadline_returns_to_original_refusal_without_expiring_owner() {
    let (mut peer, _remote, mut session) = connected();
    let mut wait = controller();
    let absolute = session.deadline();
    peer.choke_deadline = Some(Instant::now() - Duration::from_millis(1));
    let before = session.usage().clone();
    assert_eq!(
        wait.wait_with_poll(
            std::slice::from_ref(&peer),
            &[],
            &mut session,
            |_, _| panic!("expired peer must not poll")
        )
        .unwrap(),
        Outcome::PeerDeadlineDue
    );
    assert_eq!(session.usage(), &before);
    assert!(session.check(absolute).is_ok());
    assert!(peer
        .step(
            CellBep52StorageRequestWindowV1::new(1).unwrap(),
            &mut session
        )
        .is_err());
    assert_eq!(session.deadline(), absolute);
    assert_eq!(wait.observation.counts[Count::Poll as usize], Some(0));
    assert_eq!(
        wait.observation.counts[Count::PeerDeadlineDue as usize],
        Some(1)
    );
}

#[test]
fn interrupted_poll_has_one_attempt_and_only_the_original_guard_remainder() {
    let (peer, _remote, mut session) = connected();
    let mut wait = controller();
    let before = session.usage().clone();
    assert_eq!(
        wait.wait_with_poll(
            std::slice::from_ref(&peer),
            &[],
            &mut session,
            |_, timeout| {
                assert_eq!(timeout.tv_sec, 0);
                assert!(timeout.tv_nsec <= 1_000_000);
                Err(Errno::INTR)
            }
        )
        .unwrap(),
        Outcome::Interrupted
    );
    assert_eq!(session.usage(), &before);
    assert_eq!(wait.observation.counts[Count::Poll as usize], Some(1));
    assert_eq!(
        wait.observation.counts[Count::Interrupted as usize],
        Some(1)
    );
    let original = wait.retry_not_before.unwrap();
    // Deterministic projection of a later empty round, not a timing measurement.
    let later = original - Duration::from_micros(250);
    let (until, guarded) = wait.wait_limit(later, later + MAX_WAIT);
    assert!(guarded);
    assert_eq!(until, original);
    assert_eq!(until.duration_since(later), Duration::from_micros(250));
    assert!(wait.retry_not_before.is_none());
    wait.retry_not_before = Some(original);
    wait.original_progress();
    assert!(wait.retry_not_before.is_none());
}

#[test]
fn cancellation_during_wait_is_checked_and_latched_before_any_new_io() {
    let (peer, _remote, mut session) = connected();
    let mut wait = controller();
    let flag = session.cancellation_handle();
    let before = session.usage().clone();
    assert!(wait
        .wait_with_poll(std::slice::from_ref(&peer), &[], &mut session, |_, _| {
            flag.store(true, Ordering::Release);
            Ok(0)
        })
        .is_err());
    assert_eq!(session.usage(), &before);
    assert_eq!(wait.observation.counts[Count::Timeout as usize], Some(1));
    flag.store(false, Ordering::Release);
    assert!(wait
        .wait_with_poll(
            std::slice::from_ref(&peer),
            &[],
            &mut session,
            |_, _| panic!("latched cancellation must precede another poll")
        )
        .is_err());
    assert_eq!(wait.observation.counts[Count::Poll as usize], Some(1));
    assert_eq!(session.usage(), &before);
}

#[test]
fn local_poll_error_keeps_observation_and_spent_owner_without_sleep_fallback() {
    let (peer, _remote, mut session) = connected();
    let mut wait = controller();
    let before = session.usage().clone();
    assert!(wait
        .wait_with_poll(std::slice::from_ref(&peer), &[], &mut session, |_, _| Err(
            Errno::IO
        ))
        .is_err());
    assert_eq!(session.usage(), &before);
    assert_eq!(wait.observation.counts[Count::Poll as usize], Some(1));
    assert_eq!(wait.observation.counts[Count::Error as usize], Some(1));
    assert_eq!(wait.observation.counts[Count::Sleep as usize], Some(0));
    assert!(wait.report().complete());
    assert_eq!(
        wait.report().json()["wait_kind"],
        "socket-readiness-1ms-with-cooldown-v1"
    );
}

#[test]
fn projection_never_creates_a_new_timer_after_the_original_request_drains() {
    let (_peer, _remote, mut session) = connected();
    let mut chunk = ChunkStaging::new(0, [17; 32], 1, &mut session).unwrap();
    let mut state = PeerState::new(1);
    state.choked = false;
    let (begin, _) = chunk
        .next_request(
            &state,
            CellBep52StorageRequestWindowV1::new(1).unwrap(),
            &mut session,
        )
        .unwrap()
        .unwrap();
    let original = chunk.existing_deadline().unwrap();
    chunk.mark_issued(begin).unwrap();
    let body = [7, 0, 0, 0, 0, 0, 0, 0, 0, 42];
    chunk.accept(&body, &mut state, &mut session).unwrap();
    assert!(chunk.complete());
    assert!(chunk.existing_deadline().is_none());
    let before = session.usage().clone();
    assert!(chunk.existing_deadline().is_none());
    assert_eq!(session.usage(), &before);
    assert!(original <= session.deadline());
}
