//! Actual TCP controls for the shared-owner parallel data phase.
use super::*;
use std::sync::{
    atomic::{AtomicBool, AtomicUsize},
    Arc,
};

fn policy(peers: usize, maximum: usize) -> CellBep52StorageParallelismV1 {
    CellBep52StorageParallelismV1::new(peers, window(maximum)).unwrap()
}

#[test]
fn parallel_policy_has_a_fixed_peer_and_original_payload_staging_cap() {
    assert!(CellBep52StorageParallelismV1::new(0, window(1)).is_err());
    assert!(CellBep52StorageParallelismV1::new(9, window(1)).is_err());
    assert_eq!(
        policy(8, 64).maximum_staged_payload_bytes(),
        8 * MAX_CHUNK_BYTES as usize
    );
}

#[test]
fn parallel_uses_admitted_peer_when_no_connection_allowance_remains() {
    let f = fixture(131_072, 65_536);
    let reservation = limits();
    let (good, worker) = start_seed(&f.cache, &f.binding, reservation);
    let unused = TcpListener::bind("127.0.0.1:0").unwrap();
    unused.set_nonblocking(true).unwrap();
    let unused_address = unused.local_addr().unwrap();
    let destination = CellStoreV1::open(
        &f.directory.path().join("connection-budget.sqlite"),
        config(),
    )
    .unwrap();
    let mut client_limits = reservation;
    client_limits.max_connections = 1;
    let mut session = CellBep52PeerSessionV1::new([180; 32], client_limits).unwrap();
    let result = fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &[good, unused_address],
        *b"-CV2001-read-peer001",
        policy(2, 8),
        &mut session,
    );
    worker.join().unwrap().unwrap();
    let report = result.expect("an admitted complete supplier needs no second connection");
    assert_eq!(report.peak_active_peers, 1);
    assert_eq!(report.fetch.supplying_peers, BTreeSet::from([good]));
    assert_eq!(report.fetch.downloaded_bytes, f.bytes.len() as u64);
    assert_eq!(session.usage().connection_attempts, 1);
    assert_eq!(session.usage().completed_fetches, 1);
    assert_eq!(session.usage().refused_connections, 0);
    assert_eq!(
        unused.accept().unwrap_err().kind(),
        std::io::ErrorKind::WouldBlock
    );
    destination.verify_complete(f.binding.manifest()).unwrap();

    // A cold destination cannot turn the same exhausted owner into a fresh
    // reservation. No additional TCP connection or socket byte is consumed.
    let cold = CellStoreV1::open(
        &f.directory.path().join("connection-budget-cold.sqlite"),
        config(),
    )
    .unwrap();
    let before = session.usage().clone();
    assert!(fetch_cell_bep52_storage_parallel_v1(
        &cold,
        &f.binding,
        &[unused_address],
        *b"-CV2001-read-peer001",
        policy(2, 8),
        &mut session,
    )
    .is_err());
    assert_eq!(*session.usage(), before);
    assert_eq!(cold.cache_usage().unwrap().chunk_rows, 0);
    assert_eq!(
        unused.accept().unwrap_err().kind(),
        std::io::ErrorKind::WouldBlock
    );
}

#[test]
fn parallel_slow_setup_observation_keeps_original_deadline_and_verified_payload() {
    use std::io::Read;
    use std::sync::Mutex;

    let f = fixture(131_072, 65_536);
    let reservation = limits();
    let started = Instant::now();
    let first_request = Arc::new(Mutex::new(None));
    let observed = Arc::clone(&first_request);
    let (good, good_worker) =
        scripted_peer(&f, reservation, move |stream, session, binding, payload| {
            loop {
                let deadline = session.deadline();
                let Some(body) = session.read_frame(stream, deadline, true)? else {
                    break;
                };
                require(body.first() == Some(&6), "setup observer request")?;
                observed.lock().unwrap().get_or_insert(started.elapsed());
                send(stream, session, &piece(&body, binding, payload))?;
            }
            Ok(())
        });
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let slow = listener.local_addr().unwrap();
    let slow_worker = thread::spawn(move || -> std::io::Result<Duration> {
        let mut stream = loop {
            match listener.accept() {
                Ok((stream, _)) => break stream,
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    if started.elapsed() > Duration::from_secs(2) {
                        return Err(std::io::Error::new(
                            std::io::ErrorKind::TimedOut,
                            "setup observer accept deadline",
                        ));
                    }
                    thread::sleep(Duration::from_millis(1));
                }
                Err(error) => return Err(error),
            }
        };
        stream.set_read_timeout(Some(Duration::from_secs(1)))?;
        stream.read_exact(&mut [0; 68])?;
        let handshake_received = started.elapsed();
        // Withhold the handshake beyond the original 200 ms per-request
        // timeout. This records setup latency; it does not require future
        // implementations to preserve the current head-of-line delay.
        thread::sleep(Duration::from_millis(600));
        Ok(handshake_received)
    });
    let destination =
        CellStoreV1::open(&f.directory.path().join("slow-setup.sqlite"), config()).unwrap();
    let mut client_limits = reservation;
    client_limits.deadline = started + Duration::from_secs(2);
    client_limits.request_timeout = Duration::from_millis(200);
    client_limits.max_connections = 2;
    let mut session = CellBep52PeerSessionV1::new([181; 32], client_limits).unwrap();
    let result = fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &[good, slow],
        *b"-CV2001-read-peer001",
        policy(2, 8),
        &mut session,
    );
    let completion = started.elapsed();
    let good_result = good_worker.join().unwrap();
    let handshake_received = slow_worker.join().unwrap().unwrap();
    let first = *first_request.lock().unwrap();
    println!(
        "{}",
        serde_json::json!({
            "schema":"trnm-bep52-setup-observation-v2",
            "setup_mode":if cfg!(unix) { "nonblocking_interleaved" } else { "serial" },
            "first_good_request_ns":first.map(|at| at.as_nanos()),
            "slow_handshake_received_ns":handshake_received.as_nanos(),
            "completion_ns":completion.as_nanos(),
            "request_timeout_ns":200_000_000_u64,
            "original_deadline_ns":2_000_000_000_u64,
            "verified_completion":result.is_ok(),
            "qualification":"HOLD_NO_GO"
        })
    );
    good_result.unwrap();
    let report = result.unwrap();
    assert!(first.is_some());
    assert!(completion < Duration::from_secs(2));
    assert_eq!(report.fetch.supplying_peers, BTreeSet::from([good]));
    assert_eq!(report.fetch.downloaded_bytes, f.bytes.len() as u64);
    assert_eq!(session.usage().connection_attempts, 2);
    // An unfinished peer is simply closed after another supplier completes.
    // A peer whose own request timer expired first is still recorded as refused.
    assert!(session.usage().refused_connections <= 1);
    assert_eq!(session.usage().completed_fetches, 1);
    assert_eq!(session.deadline(), client_limits.deadline);
    destination.verify_complete(f.binding.manifest()).unwrap();
}

#[cfg(unix)]
#[test]
fn parallel_ready_supplier_finishes_before_stalled_setup_consumes_original_deadline() {
    use std::io::Read;

    let f = fixture(131_072, 65_536);
    let reservation = limits();
    let (good, good_worker) = start_seed(&f.cache, &f.binding, reservation);
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let stalled = listener.local_addr().unwrap();
    let (stop, stopping) = mpsc::channel();
    let started = Instant::now();
    let stalled_worker = thread::spawn(move || -> std::io::Result<()> {
        let mut stream = loop {
            match listener.accept() {
                Ok((stream, _)) => break stream,
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    if started.elapsed() >= Duration::from_secs(2) {
                        return Err(std::io::Error::new(
                            std::io::ErrorKind::TimedOut,
                            "stalled setup accept deadline",
                        ));
                    }
                    thread::sleep(Duration::from_millis(1));
                }
                Err(error) => return Err(error),
            }
        };
        stream.set_read_timeout(Some(Duration::from_secs(1)))?;
        stream.read_exact(&mut [0; 68])?;
        // No handshake response: progress from this peer cannot be required
        // before an already usable supplier can finish the complete member.
        let _ = stopping.recv_timeout(Duration::from_secs(2));
        Ok(())
    });
    let destination =
        CellStoreV1::open(&f.directory.path().join("setup-deadline.sqlite"), config()).unwrap();
    let mut client_limits = reservation;
    client_limits.deadline = started + Duration::from_millis(300);
    client_limits.request_timeout = Duration::from_millis(300);
    client_limits.max_connections = 2;
    let mut session = CellBep52PeerSessionV1::new([182; 32], client_limits).unwrap();
    let result = fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &[good, stalled],
        *b"-CV2001-read-peer001",
        policy(2, 8),
        &mut session,
    );
    let completion = started.elapsed();
    stop.send(()).unwrap();
    good_worker.join().unwrap().unwrap();
    stalled_worker.join().unwrap().unwrap();
    let report = result.expect("ready supplier must complete within the original setup deadline");
    assert!(completion < Duration::from_millis(300));
    assert_eq!(session.deadline(), client_limits.deadline);
    assert_eq!(session.usage().connection_attempts, 2);
    assert_eq!(session.usage().completed_fetches, 1);
    assert_eq!(report.fetch.supplying_peers, BTreeSet::from([good]));
    assert_eq!(report.fetch.downloaded_bytes, f.bytes.len() as u64);
    destination.verify_complete(f.binding.manifest()).unwrap();
}

#[test]
fn parallel_native_peers_both_observe_requests_before_either_can_reply() {
    let f = fixture(131_072, 65_536);
    let mut reservation = limits();
    reservation.deadline = Instant::now() + Duration::from_secs(5);
    reservation.request_timeout = Duration::from_secs(3);
    let observed = Arc::new(AtomicUsize::new(0));
    let mut addresses = Vec::new();
    let mut workers = Vec::new();
    for _ in 0..2 {
        let observed = observed.clone();
        let (address, worker) =
            scripted_peer(&f, reservation, move |stream, session, binding, payload| {
                let first = request(stream, session)?;
                observed.fetch_add(1, Ordering::SeqCst);
                while observed.load(Ordering::SeqCst) < 2 {
                    check_deadline(reservation.deadline)?;
                    thread::sleep(Duration::from_millis(1));
                }
                send(stream, session, &piece(&first, binding, payload))?;
                loop {
                    let deadline = session.deadline();
                    let Some(body) = session.read_frame(stream, deadline, true)? else {
                        break;
                    };
                    if body == [3] {
                        break;
                    }
                    require(
                        body.first() == Some(&6),
                        "parallel fixture expected request",
                    )?;
                    send(stream, session, &piece(&body, binding, payload))?;
                }
                Ok(())
            });
        addresses.push(address);
        workers.push(worker);
    }
    let destination =
        CellStoreV1::open(&f.directory.path().join("parallel.sqlite"), config()).unwrap();
    let mut session = CellBep52PeerSessionV1::new([171; 32], reservation).unwrap();
    let result = fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &addresses,
        *b"-CV2001-read-peer001",
        policy(2, 8),
        &mut session,
    );
    for worker in workers {
        worker.join().unwrap().unwrap();
    }
    let report = result.unwrap();
    assert_eq!(observed.load(Ordering::SeqCst), 2);
    assert_eq!(report.peak_active_peers, 2);
    assert_eq!(report.peak_staged_payload_bytes, 131_072);
    assert_eq!(report.fetch.supplying_peers.len(), 2);
    assert_eq!(report.fetch.downloaded_chunks, 2);
    assert_eq!(report.fetch.downloaded_bytes, 131_072);
    assert_eq!(session.usage().connection_attempts, 2);
    destination.verify_complete(f.binding.manifest()).unwrap();
    let before = session.usage().clone();
    let cached = fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &[],
        *b"-CV2001-read-peer001",
        policy(2, 8),
        &mut session,
    )
    .unwrap();
    assert_eq!(cached.fetch.cached_chunks, 2);
    assert_eq!(cached.fetch.downloaded_chunks, 0);
    assert_eq!(cached.peak_staged_payload_bytes, 0);
    assert_eq!(
        session.usage().connection_attempts,
        before.connection_attempts
    );
    assert_eq!(session.usage().received_bytes, before.received_bytes);
    assert_eq!(session.usage().sent_bytes, before.sent_bytes);
}

#[test]
fn parallel_partial_body_peer_times_out_without_losing_other_verified_chunks() {
    let f = fixture(131_072, 65_536);
    let reservation = limits();
    // Both peers must observe the data phase before the healthy supplier can
    // finish either chunk; otherwise it can finish the whole file while the
    // scripted peer is still negotiating, testing setup closure instead.
    let partial_sent = Arc::new(AtomicBool::new(false));
    let bad_sent = partial_sent.clone();
    let (bad, bad_worker) =
        scripted_peer(&f, reservation, move |stream, session, binding, payload| {
            let first = request(stream, session)?;
            let reply = piece(&first, binding, payload);
            let deadline = session.deadline();
            session.write_all(stream, &(reply.len() as u32).to_be_bytes(), deadline)?;
            session.write_all(stream, &reply[..10], deadline)?;
            bad_sent.store(true, Ordering::Release);
            // Withhold the rest through the actual consumer request deadline,
            // rather than relying on a shorter wall-clock sleep.
            drain_closed(stream, session);
            Ok(())
        });
    let (good, good_worker) =
        scripted_peer(&f, reservation, move |stream, session, binding, payload| {
            let first = request(stream, session)?;
            while !partial_sent.load(Ordering::Acquire) {
                check_deadline(reservation.deadline)?;
                thread::sleep(Duration::from_millis(1));
            }
            send(stream, session, &piece(&first, binding, payload))?;
            loop {
                let Some(body) = session.read_frame(stream, session.deadline(), true)? else {
                    break;
                };
                if body == [3] {
                    break;
                }
                require(
                    body.first() == Some(&6),
                    "partial timeout healthy fixture request",
                )?;
                send(stream, session, &piece(&body, binding, payload))?;
            }
            Ok(())
        });
    let destination =
        CellStoreV1::open(&f.directory.path().join("partial-peer.sqlite"), config()).unwrap();
    let mut client_limits = reservation;
    // Leave headroom for real socket setup on busy builders. The bad peer
    // never sends its remaining frame, so the original request deadline is
    // still enforced and must be the recorded refusal.
    client_limits.request_timeout = Duration::from_secs(1);
    let mut session = CellBep52PeerSessionV1::new([172; 32], client_limits).unwrap();
    let result = fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &[bad, good],
        *b"-CV2001-read-peer001",
        policy(2, 8),
        &mut session,
    );
    bad_worker.join().unwrap().unwrap();
    good_worker.join().unwrap().unwrap();
    let report = result.unwrap();
    assert_eq!(report.fetch.supplying_peers, BTreeSet::from([good]));
    assert_eq!(report.fetch.downloaded_chunks, 2);
    assert_eq!(session.usage().refused_connections, 1);
    assert_eq!(session.refusals().len(), 1);
    assert_eq!(session.refusals()[0].0, bad);
    assert!(session.refusals()[0].1.contains("original deadline"));
    assert_eq!(session.usage().connection_attempts, 2);
    assert!(session.usage().received_bytes > f.bytes.len() as u64);
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 2);
    destination.verify_complete(f.binding.manifest()).unwrap();
}

#[test]
fn parallel_data_phase_refuses_malformed_and_corrupt_replies_without_publication() {
    for bad in [
        BadReply::Unrequested,
        BadReply::Duplicate,
        BadReply::Length,
        BadReply::Index,
        BadReply::BadReject,
        BadReply::Reject,
        BadReply::Corrupt,
    ] {
        let f = fixture(262_144, 262_144);
        let reservation = limits();
        let (address, worker) =
            scripted_peer(&f, reservation, move |stream, session, binding, payload| {
                let mut requests = Vec::new();
                for _ in 0..8 {
                    requests.push(request(stream, session)?);
                }
                let mut reply = piece(&requests[0], binding, payload);
                match bad {
                    BadReply::Unrequested => {
                        reply[5..9].copy_from_slice(&(8 * CELL_BEP52_LEAF_BYTES_V2).to_be_bytes())
                    }
                    BadReply::Duplicate => send(stream, session, &reply)?,
                    BadReply::Length => {
                        reply.pop();
                    }
                    BadReply::Index => reply[1..5].copy_from_slice(&1_u32.to_be_bytes()),
                    BadReply::BadReject | BadReply::Reject => {
                        reply = requests[0].clone();
                        reply[0] = 16;
                        if matches!(bad, BadReply::BadReject) {
                            reply[5..9].copy_from_slice(&1_u32.to_be_bytes());
                        }
                    }
                    BadReply::Corrupt => reply[9] ^= 1,
                }
                send(stream, session, &reply)?;
                if matches!(bad, BadReply::Corrupt) {
                    for body in &requests[1..] {
                        send(stream, session, &piece(body, binding, payload))?;
                    }
                    for _ in 8..16 {
                        let body = request(stream, session)?;
                        send(stream, session, &piece(&body, binding, payload))?;
                    }
                }
                drain_closed(stream, session);
                Ok(())
            });
        let destination = CellStoreV1::open(
            &f.directory.path().join("invalid-parallel.sqlite"),
            config(),
        )
        .unwrap();
        let mut session = CellBep52PeerSessionV1::new([173; 32], reservation).unwrap();
        let result = fetch_cell_bep52_storage_parallel_v1(
            &destination,
            &f.binding,
            &[address],
            *b"-CV2001-read-peer001",
            policy(1, 8),
            &mut session,
        );
        worker.join().unwrap().unwrap();
        assert!(result.is_err(), "{bad:?}");
        assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0, "{bad:?}");
        assert_eq!(session.usage().completed_fetches, 0);
        assert_eq!(session.usage().refused_connections, 1);
        assert!(session.usage().received_bytes > 0 && session.usage().sent_bytes > 0);
    }
}

#[test]
fn parallel_peers_share_the_actual_receive_allowance_and_refusals_on_retry() {
    let f = fixture(131_072, 65_536);
    let reservation = limits();
    let (first, one) = start_seed(&f.cache, &f.binding, reservation);
    let (second, two) = start_seed(&f.cache, &f.binding, reservation);
    let peers = [first, second];
    let destination = CellStoreV1::open(
        &f.directory.path().join("joint-byte-budget.sqlite"),
        config(),
    )
    .unwrap();
    let mut client_limits = reservation;
    client_limits.max_received_bytes = 80_000;
    let mut session = CellBep52PeerSessionV1::new([174; 32], client_limits).unwrap();
    assert!(fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &peers,
        *b"-CV2001-read-peer001",
        policy(2, 8),
        &mut session,
    )
    .is_err());
    let _ = one.join().unwrap();
    let _ = two.join().unwrap();
    assert_eq!(session.usage().completed_fetches, 0);
    assert_eq!(session.usage().connection_attempts, 2);
    assert!(session.usage().received_bytes > 0 && session.usage().received_bytes <= 80_000);
    for (index, expected) in f.binding.manifest().chunks().iter().enumerate() {
        if let Some(bytes) = destination.chunk(expected.sha256).unwrap() {
            f.binding
                .verify_storage_chunk(index as u32, &bytes)
                .unwrap();
        }
    }
    let before = session.usage().clone();
    assert!(fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &peers,
        *b"-CV2001-read-peer001",
        policy(2, 8),
        &mut session,
    )
    .is_err());
    assert_eq!(*session.usage(), before);
}

#[test]
fn parallel_midflight_cancellation_stays_latched_after_the_flag_is_cleared() {
    let f = fixture(131_072, 65_536);
    let reservation = limits();
    let destination =
        CellStoreV1::open(&f.directory.path().join("cancel-parallel.sqlite"), config()).unwrap();
    let mut session = CellBep52PeerSessionV1::new([175; 32], reservation).unwrap();
    let cancel = session.cancellation_handle();
    let triggered = Arc::new(AtomicUsize::new(0));
    let ready = Arc::new(AtomicUsize::new(0));
    let mut peers = Vec::new();
    let mut workers = Vec::new();
    for _ in 0..2 {
        let cancel = cancel.clone();
        let triggered = triggered.clone();
        let ready = ready.clone();
        let (peer, worker) = scripted_peer(&f, reservation, move |stream, server, _, _| {
            // Scope this control to two admitted data peers. Without a bounded
            // rendezvous, the first data request could cancel while the other
            // fixture was still writing its handshake, producing a legitimate
            // TCP reset before its script started rather than a latch failure.
            ready.fetch_add(1, Ordering::SeqCst);
            while ready.load(Ordering::SeqCst) != 2 {
                check_deadline(server.deadline())?;
                std::thread::sleep(Duration::from_millis(1));
            }
            // Both real requests must arrive before either peer triggers the
            // shared cancellation. Setup readiness alone is insufficient.
            request(stream, server)?;
            triggered.fetch_add(1, Ordering::SeqCst);
            while triggered.load(Ordering::SeqCst) != 2 {
                check_deadline(server.deadline())?;
                std::thread::sleep(Duration::from_millis(1));
            }
            cancel.store(true, Ordering::Release);
            drain_closed(stream, server);
            Ok(())
        });
        peers.push(peer);
        workers.push(worker);
    }
    assert!(fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &peers,
        *b"-CV2001-read-peer001",
        policy(2, 8),
        &mut session,
    )
    .is_err());
    for worker in workers {
        worker.join().unwrap().unwrap();
    }
    assert_eq!(ready.load(Ordering::SeqCst), 2);
    assert_eq!(triggered.load(Ordering::SeqCst), 2);
    assert!(cancel.load(Ordering::Acquire));
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
    assert_eq!(session.usage().completed_fetches, 0);
    let before = session.usage().clone();
    cancel.store(false, Ordering::Release);
    assert!(matches!(
        fetch_cell_bep52_storage_parallel_v1(
            &destination,
            &f.binding,
            &peers,
            *b"-CV2001-read-peer001",
            policy(2, 8),
            &mut session,
        ),
        Err(CellErrorV1::Invalid("BEP52 operation cancelled"))
    ));
    assert_eq!(*session.usage(), before);
}

#[test]
fn parallel_cached_chunks_still_require_the_ordered_complete_payload_digest() {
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
    let store = CellStoreV1::open(&f.cache, config()).unwrap();
    let mut session = CellBep52PeerSessionV1::new([176; 32], limits()).unwrap();
    let result = fetch_cell_bep52_storage_parallel_v1(
        &store,
        &binding,
        &[],
        *b"-CV2001-read-peer001",
        policy(2, 8),
        &mut session,
    );
    assert!(result
        .unwrap_err()
        .to_string()
        .contains("complete payload digest"));
    assert_eq!(session.usage().connection_attempts, 0);
    assert_eq!(session.usage().completed_fetches, 0);
    assert_eq!(store.cache_usage().unwrap().chunk_rows, 2);
}

#[test]
fn parallel_native_window_accepts_reverse_replies_and_the_original_short_tail() {
    let f = fixture(262_144 + 251, 262_144);
    let reservation = limits();
    let (address, worker) = scripted_peer(&f, reservation, |stream, session, binding, payload| {
        for (index, chunk) in binding.manifest().chunks().iter().enumerate() {
            let leaves = chunk.size.div_ceil(CELL_BEP52_LEAF_BYTES_V2) as usize;
            for start in (0..leaves).step_by(8) {
                let count = 8.min(leaves - start);
                let mut pending = Vec::new();
                for offset in start..start + count {
                    let body = request(stream, session)?;
                    let (piece_index, begin, _) = parse_block_request(&body)?;
                    assert_eq!(piece_index, index as u32);
                    assert_eq!(begin, offset as u32 * CELL_BEP52_LEAF_BYTES_V2);
                    pending.push(body);
                }
                for body in pending.iter().rev() {
                    send(stream, session, &piece(body, binding, payload))?;
                }
            }
        }
        drain_closed(stream, session);
        Ok(())
    });
    let destination = CellStoreV1::open(
        &f.directory.path().join("parallel-reverse.sqlite"),
        config(),
    )
    .unwrap();
    let mut session = CellBep52PeerSessionV1::new([177; 32], reservation).unwrap();
    let result = fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &[address],
        *b"-CV2001-read-peer001",
        policy(1, 8),
        &mut session,
    );
    worker.join().unwrap().unwrap();
    let report = result.unwrap();
    assert_eq!(report.fetch.downloaded_bytes, f.bytes.len() as u64);
    assert_eq!(report.fetch.downloaded_chunks, 2);
    assert_eq!(report.peak_staged_payload_bytes, 262_144);
    assert_eq!(session.usage().refused_connections, 0);
    destination.verify_complete(f.binding.manifest()).unwrap();
}

#[test]
fn parallel_keepalives_and_other_replies_cannot_renew_the_oldest_request() {
    let f = fixture(65_536, 65_536);
    let mut reservation = limits();
    reservation.request_timeout = Duration::from_millis(250);
    let (address, worker) = scripted_peer(&f, reservation, |stream, session, binding, payload| {
        let mut requests = Vec::new();
        for _ in 0..4 {
            requests.push(request(stream, session)?);
        }
        for body in requests[1..].iter().rev() {
            send(stream, session, &piece(body, binding, payload))?;
        }
        for _ in 0..24 {
            if send(stream, session, &[]).is_err() {
                return Ok(());
            }
            thread::sleep(Duration::from_millis(25));
        }
        drain_closed(stream, session);
        Ok(())
    });
    let destination =
        CellStoreV1::open(&f.directory.path().join("parallel-oldest.sqlite"), config()).unwrap();
    let mut session = CellBep52PeerSessionV1::new([178; 32], reservation).unwrap();
    assert!(fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &[address],
        *b"-CV2001-read-peer001",
        policy(1, 4),
        &mut session,
    )
    .is_err());
    worker.join().unwrap().unwrap();
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
    assert_eq!(session.usage().completed_fetches, 0);
    assert_eq!(session.usage().refused_connections, 1);
    assert!(session.refusals()[0].1.contains("BEP52 original deadline"));
}

#[test]
fn parallel_initial_choke_cannot_block_another_admitted_peer() {
    for good_first in [true, false] {
        initial_choke_does_not_block(good_first);
    }
}

fn initial_choke_does_not_block(good_first: bool) {
    let f = fixture(65_536, 65_536);
    let mut reservation = limits();
    reservation.deadline = Instant::now() + Duration::from_secs(8);
    reservation.request_timeout = Duration::from_secs(5);
    let requested = Arc::new(AtomicUsize::new(0));
    let good_requested = requested.clone();
    let choked_ready = Arc::new(AtomicUsize::new(0));
    let good_choked_ready = choked_ready.clone();
    let (good, good_worker) =
        scripted_peer(&f, reservation, move |stream, session, binding, payload| {
            loop {
                let deadline = session.deadline();
                let Some(body) = session.read_frame(stream, deadline, true)? else {
                    break;
                };
                require(body.first() == Some(&6), "choke fairness expected request")?;
                // The assertion below is about two admitted peers. Do not let
                // a fast supplier finish before the choked peer has completed
                // metadata/interest and sent a real keepalive. Keep this wait
                // inside the existing request/owner deadline.
                let ready_deadline = session.request_deadline()?;
                while good_choked_ready.load(Ordering::SeqCst) == 0 {
                    check_deadline(ready_deadline)?;
                    thread::sleep(Duration::from_millis(1));
                }
                good_requested.fetch_add(1, Ordering::SeqCst);
                send(stream, session, &piece(&body, binding, payload))?;
            }
            Ok(())
        });
    let bad_requested = requested.clone();
    let bad_choked_ready = choked_ready.clone();
    let (choked, choked_worker) = scripted_peer_with_admission(
        &f,
        reservation,
        Admission::Choked,
        move |stream, session, _, _| {
            let ready_deadline = session.request_deadline()?;
            session.send_frame(stream, &[], ready_deadline)?;
            bad_choked_ready.store(1, Ordering::SeqCst);
            // Metadata has completed, but this peer never unchokes. Actual
            // keepalives demonstrate that traffic is not data availability.
            while bad_requested.load(Ordering::SeqCst) == 0 {
                let deadline = session.deadline();
                if session.send_frame(stream, &[], deadline).is_err() {
                    return Ok(());
                }
                thread::sleep(Duration::from_millis(5));
            }
            drain_closed(stream, session);
            Ok(())
        },
    );
    let destination =
        CellStoreV1::open(&f.directory.path().join("initial-choke.sqlite"), config()).unwrap();
    let mut client_limits = reservation;
    client_limits.deadline = Instant::now() + Duration::from_secs(3);
    client_limits.request_timeout = Duration::from_secs(3);
    let original_deadline = client_limits.deadline;
    let mut session = CellBep52PeerSessionV1::new([179; 32], client_limits).unwrap();
    let peers = if good_first {
        [good, choked]
    } else {
        [choked, good]
    };
    let result = fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &peers,
        *b"-CV2001-read-peer001",
        policy(2, 4),
        &mut session,
    );
    let good_result = good_worker.join().unwrap();
    let choked_result = choked_worker.join().unwrap();
    assert!(
        result.is_ok(),
        "ready peer made {} requests; result={result:?}; good={good_result:?}; choked={choked_result:?}",
        requested.load(Ordering::SeqCst)
    );
    good_result.unwrap();
    choked_result.unwrap();
    let report = result.unwrap();
    assert_eq!(requested.load(Ordering::SeqCst), 4);
    assert_eq!(report.fetch.supplying_peers, BTreeSet::from([good]));
    assert_eq!(report.fetch.downloaded_bytes, 65_536);
    assert_eq!(report.peak_active_peers, 2);
    assert_eq!(report.peak_staged_payload_bytes, 65_536);
    assert_eq!(session.usage().connection_attempts, 2);
    assert_eq!(session.usage().completed_fetches, 1);
    assert!(session.usage().received_bytes > 65_536);
    assert_eq!(session.deadline(), original_deadline);
    destination.verify_complete(f.binding.manifest()).unwrap();
}

#[test]
fn parallel_only_choked_peer_keeps_original_deadline_and_spent_budget() {
    let f = fixture(65_536, 65_536);
    let mut reservation = limits();
    reservation.deadline = Instant::now() + Duration::from_secs(5);
    let (choked, worker) = scripted_peer_with_admission(
        &f,
        reservation,
        Admission::Choked,
        |stream, session, _, _| {
            for _ in 0..1000 {
                let deadline = session.deadline();
                if session.send_frame(stream, &[], deadline).is_err() {
                    return Ok(());
                }
                thread::sleep(Duration::from_millis(2));
            }
            drain_closed(stream, session);
            Ok(())
        },
    );
    let destination =
        CellStoreV1::open(&f.directory.path().join("only-choked.sqlite"), config()).unwrap();
    let mut client_limits = reservation;
    client_limits.deadline = Instant::now() + Duration::from_millis(400);
    client_limits.request_timeout = Duration::from_millis(400);
    let original_deadline = client_limits.deadline;
    let mut session = CellBep52PeerSessionV1::new([180; 32], client_limits).unwrap();
    let result = fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &[choked],
        *b"-CV2001-read-peer001",
        policy(1, 4),
        &mut session,
    );
    worker.join().unwrap().unwrap();
    assert!(result.is_err());
    assert_eq!(session.deadline(), original_deadline);
    assert_eq!(session.usage().connection_attempts, 1);
    assert_eq!(session.usage().completed_fetches, 0);
    assert!(session.usage().received_bytes > 0);
    assert!(session.usage().sent_bytes > 0);
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
    let spent = session.usage().clone();
    assert!(fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &[choked],
        *b"-CV2001-read-peer001",
        policy(1, 4),
        &mut session,
    )
    .is_err());
    assert_eq!(*session.usage(), spent);
}

#[test]
fn parallel_metadata_refusal_cannot_expire_an_unserviced_healthy_unchoke() {
    let f = fixture(65_536, 65_536);
    let mut reservation = limits();
    reservation.deadline = Instant::now() + Duration::from_secs(5);
    reservation.request_timeout = Duration::from_secs(2);
    let requested = Arc::new(AtomicUsize::new(0));
    let observed = requested.clone();
    let (good, good_worker) =
        scripted_peer(&f, reservation, move |stream, session, binding, payload| {
            loop {
                let deadline = session.deadline();
                let Some(body) = session.read_frame(stream, deadline, true)? else {
                    break;
                };
                require(
                    body.first() == Some(&6),
                    "metadata fairness expected request",
                )?;
                observed.fetch_add(1, Ordering::SeqCst);
                send(stream, session, &piece(&body, binding, payload))?;
            }
            Ok(())
        });
    let (withheld, withheld_worker) = scripted_peer_with_admission(
        &f,
        reservation,
        Admission::WithholdMetadata,
        |_, _, _, _| unreachable!("metadata is deliberately unavailable"),
    );
    let destination = CellStoreV1::open(
        &f.directory.path().join("metadata-fairness.sqlite"),
        config(),
    )
    .unwrap();
    let mut client_limits = reservation;
    client_limits.deadline = Instant::now() + Duration::from_secs(3);
    client_limits.request_timeout = Duration::from_millis(400);
    let original_deadline = client_limits.deadline;
    let mut session = CellBep52PeerSessionV1::new([181; 32], client_limits).unwrap();
    let started = Instant::now();
    let result = fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &[good, withheld],
        *b"-CV2001-read-peer001",
        policy(2, 4),
        &mut session,
    );
    let elapsed = started.elapsed();
    let good_result = good_worker.join().unwrap();
    let withheld_result = withheld_worker.join().unwrap();
    assert!(
        result.is_ok(),
        "ready peer made {} requests; result={result:?}; good={good_result:?}; withheld={withheld_result:?}",
        requested.load(Ordering::SeqCst)
    );
    good_result.unwrap();
    withheld_result.unwrap();
    assert_eq!(requested.load(Ordering::SeqCst), 4);
    assert_eq!(
        result.unwrap().fetch.supplying_peers,
        BTreeSet::from([good])
    );
    assert_eq!(session.usage().connection_attempts, 2);
    #[cfg(unix)]
    {
        // Interleaved setup lets the valid supplier finish before the stalled
        // metadata request times out. Dropping its socket is not a refusal
        // or a connection refund; both attempts remain charged below.
        assert!(elapsed < client_limits.request_timeout);
        assert_eq!(session.usage().refused_connections, 0);
        assert!(session.refusals().is_empty());
    }
    #[cfg(not(unix))]
    {
        assert!(elapsed >= client_limits.request_timeout);
        assert_eq!(session.usage().refused_connections, 1);
        assert_eq!(session.refusals()[0].0, withheld);
        assert!(session.refusals()[0].1.contains("BEP52 original deadline"));
    }
    assert_eq!(session.usage().completed_fetches, 1);
    assert_eq!(session.deadline(), original_deadline);
    destination.verify_complete(f.binding.manifest()).unwrap();
}

#[test]
fn parallel_choke_during_last_piece_keeps_its_own_wait_deadline() {
    let f = fixture(65_536 + 251, 65_536);
    let mut reservation = limits();
    reservation.deadline = Instant::now() + Duration::from_secs(5);
    reservation.request_timeout = Duration::from_secs(2);
    let (address, worker) = scripted_peer(&f, reservation, |stream, session, binding, payload| {
        for index in 0..4 {
            let body = request(stream, session)?;
            if index == 3 {
                // Choke is observed while an already-issued request is
                // outstanding. That request retains its original deadline.
                send(stream, session, &[0])?;
            }
            thread::sleep(Duration::from_millis(100));
            send(stream, session, &piece(&body, binding, payload))?;
        }
        // Total first-chunk service exceeds the first unchoke timeout.
        // This is a distinct, recent choke episode, not a clock renewal.
        thread::sleep(Duration::from_millis(50));
        send(stream, session, &[1])?;
        let tail = request(stream, session)?;
        assert_eq!(parse_block_request(&tail)?.0, 1);
        send(stream, session, &piece(&tail, binding, payload))?;
        drain_closed(stream, session);
        Ok(())
    });
    let destination = CellStoreV1::open(
        &f.directory.path().join("choked-chunk-boundary.sqlite"),
        config(),
    )
    .unwrap();
    let mut client_limits = reservation;
    client_limits.request_timeout = Duration::from_millis(300);
    let original_deadline = client_limits.deadline;
    let mut session = CellBep52PeerSessionV1::new([182; 32], client_limits).unwrap();
    let result = fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &[address],
        *b"-CV2001-read-peer001",
        policy(1, 1),
        &mut session,
    );
    let peer_result = worker.join().unwrap();
    assert!(result.is_ok(), "result={result:?}; peer={peer_result:?}");
    peer_result.unwrap();
    assert_eq!(result.unwrap().fetch.downloaded_chunks, 2);
    assert_eq!(session.usage().completed_fetches, 1);
    assert_eq!(session.usage().refused_connections, 0);
    assert_eq!(session.deadline(), original_deadline);
    destination.verify_complete(f.binding.manifest()).unwrap();
}
