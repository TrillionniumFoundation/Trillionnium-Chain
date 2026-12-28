//! Actual TCP controls for Unix setup/data interleaving under one owner.
use super::*;
use std::io::{Read, Write};

fn parallelism() -> CellBep52StorageParallelismV1 {
    CellBep52StorageParallelismV1::new(2, window(8)).unwrap()
}

fn raw_peer<F>(f: &Fixture, script: F) -> (SocketAddr, thread::JoinHandle<CellResultV1<()>>)
where
    F: FnOnce(
            &mut TcpStream,
            &mut CellBep52PeerSessionV1,
            &CellBep52StorageBindingV2,
        ) -> CellResultV1<()>
        + Send
        + 'static,
{
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let address = listener.local_addr().unwrap();
    let binding = f.binding.clone();
    let mut reservation = limits();
    reservation.deadline = Instant::now() + Duration::from_secs(2);
    let worker = thread::spawn(move || {
        let mut stream = loop {
            match listener.accept() {
                Ok((stream, _)) => break stream,
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    check_deadline(reservation.deadline)?;
                    thread::sleep(Duration::from_millis(1));
                }
                Err(error) => return Err(error.into()),
            }
        };
        stream.set_nodelay(true)?;
        stream.set_read_timeout(Some(Duration::from_secs(1)))?;
        stream.set_write_timeout(Some(Duration::from_secs(1)))?;
        let mut session = CellBep52PeerSessionV1::new([183; 32], reservation)?;
        script(&mut stream, &mut session, &binding)
    });
    (address, worker)
}

fn send_handshake(
    stream: &mut TcpStream,
    session: &mut CellBep52PeerSessionV1,
    binding: &CellBep52StorageBindingV2,
) -> CellResultV1<()> {
    let deadline = session.deadline();
    receive_handshake(stream, binding, session, deadline)?;
    session.write_all(
        stream,
        &handshake(binding, *b"-CV2001-seed-peer001"),
        deadline,
    )
}

fn receive_metadata_request(
    stream: &mut TcpStream,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<()> {
    let deadline = session.deadline();
    let extension = session.read_frame(stream, deadline, false)?.unwrap();
    require(extension.starts_with(&[20, 0]), "setup control extension")?;
    let request = session.read_frame(stream, deadline, false)?.unwrap();
    require(
        request.starts_with(&[20, OUR_METADATA_ID]),
        "setup control metadata request",
    )?;
    let (kind, piece, size, bytes) = parse_metadata_body(&request[2..])?;
    require(
        kind == 0 && piece == 0 && size.is_none() && bytes.is_empty(),
        "setup control request",
    )
}

#[test]
fn parallel_stalled_first_handshake_does_not_hide_the_ready_second_supplier() {
    let f = fixture(131_072, 65_536);
    let (stop, stopping) = mpsc::channel();
    let (slow, slow_worker) = raw_peer(&f, move |stream, _, _| {
        stream.read_exact(&mut [0; 68])?;
        let _ = stopping.recv_timeout(Duration::from_secs(1));
        Ok(())
    });
    let (good, good_worker) = start_seed(&f.cache, &f.binding, limits());
    let destination =
        CellStoreV1::open(&f.directory.path().join("first-stalled.sqlite"), config()).unwrap();
    let mut reservation = limits();
    let started = Instant::now();
    reservation.deadline = started + Duration::from_millis(300);
    reservation.request_timeout = Duration::from_millis(300);
    reservation.max_connections = 2;
    let mut session = CellBep52PeerSessionV1::new([184; 32], reservation).unwrap();
    let result = fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &[slow, good],
        *b"-CV2001-read-peer001",
        parallelism(),
        &mut session,
    );
    let elapsed = started.elapsed();
    stop.send(()).unwrap();
    slow_worker.join().unwrap().unwrap();
    good_worker.join().unwrap().unwrap();
    let report = result.unwrap();
    assert!(elapsed < Duration::from_millis(300));
    assert_eq!(session.deadline(), reservation.deadline);
    assert_eq!(session.usage().connection_attempts, 2);
    assert_eq!(session.usage().completed_fetches, 1);
    assert_eq!(report.fetch.supplying_peers, BTreeSet::from([good]));
    destination.verify_complete(f.binding.manifest()).unwrap();
}

#[test]
fn parallel_setup_rejects_wrong_identity_metadata_and_correlation_before_any_chunk() {
    for bad in 0..8 {
        let f = fixture(65_536, 65_536);
        let (address, worker) = raw_peer(&f, move |stream, server, binding| {
            let deadline = server.deadline();
            receive_handshake(stream, binding, server, deadline)?;
            let mut greeting = handshake(binding, *b"-CV2001-seed-peer001");
            if bad == 0 {
                greeting[28] ^= 1;
            }
            if bad == 1 {
                greeting[25] = 0;
            }
            server.write_all(stream, &greeting, deadline)?;
            if bad < 2 {
                drain_closed(stream, server);
                return Ok(());
            }
            let extension = if bad == 3 {
                [vec![20, 0], b"d1:md11:ut_metadatai1e1:xi1eee".to_vec()].concat()
            } else {
                extension_handshake(Some(binding.info_bytes().len() + usize::from(bad == 2)))
            };
            server.send_frame(stream, &extension, deadline)?;
            if bad < 4 {
                drain_closed(stream, server);
                return Ok(());
            }
            receive_metadata_request(stream, server)?;
            let mut metadata = binding.info_bytes();
            if bad == 4 {
                metadata[0] ^= 1;
            }
            let body = metadata_message(
                OUR_METADATA_ID,
                if bad == 5 { 2 } else { 1 },
                u64::from(bad == 6),
                Some(metadata.len() + usize::from(bad == 7)),
                &metadata,
            );
            server.send_frame(stream, &body, deadline)?;
            drain_closed(stream, server);
            Ok(())
        });
        let destination =
            CellStoreV1::open(&f.directory.path().join("setup-invalid.sqlite"), config()).unwrap();
        let mut session = CellBep52PeerSessionV1::new([185; 32], limits()).unwrap();
        assert!(
            fetch_cell_bep52_storage_parallel_v1(
                &destination,
                &f.binding,
                &[address],
                *b"-CV2001-read-peer001",
                parallelism(),
                &mut session
            )
            .is_err(),
            "case {bad}"
        );
        worker.join().unwrap().unwrap();
        assert_eq!(
            destination.cache_usage().unwrap().chunk_rows,
            0,
            "case {bad}"
        );
        assert_eq!(session.usage().completed_fetches, 0);
        assert_eq!(session.usage().connection_attempts, 1);
        assert_eq!(session.usage().refused_connections, 1);
        let expected = [
            "handshake infohash prefix",
            "extension required",
            "metadata size pin",
            "extension ID collision",
            "full metadata infohash",
            "metadata correlation/refusal",
            "metadata correlation/refusal",
            "metadata total size",
        ][bad];
        assert!(
            session.refusals()[0].1.contains(expected),
            "case {bad}: {:?}",
            session.refusals()
        );
        let before = session.usage().clone();
        assert!(fetch_cell_bep52_storage_parallel_v1(
            &destination,
            &f.binding,
            &[address],
            *b"-CV2001-read-peer001",
            parallelism(),
            &mut session
        )
        .is_err());
        assert_eq!(*session.usage(), before);
    }
}

#[test]
fn parallel_partial_metadata_and_keepalives_cannot_renew_the_metadata_request_timer() {
    for partial in [false, true] {
        let f = fixture(65_536, 65_536);
        let (address, worker) = raw_peer(&f, move |stream, server, binding| {
            send_handshake(stream, server, binding)?;
            let deadline = server.deadline();
            server.send_frame(
                stream,
                &extension_handshake(Some(binding.info_bytes().len())),
                deadline,
            )?;
            receive_metadata_request(stream, server)?;
            if partial {
                let body = metadata_message(
                    OUR_METADATA_ID,
                    1,
                    0,
                    Some(binding.info_bytes().len()),
                    &binding.info_bytes(),
                );
                stream.write_all(&(body.len() as u32).to_be_bytes())?;
                for byte in body.iter().take(20) {
                    if stream.write_all(&[*byte]).is_err() {
                        break;
                    }
                    thread::sleep(Duration::from_millis(15));
                }
            } else {
                for _ in 0..20 {
                    if server.send_frame(stream, &[], deadline).is_err() {
                        break;
                    }
                    thread::sleep(Duration::from_millis(15));
                }
            }
            Ok(())
        });
        let destination =
            CellStoreV1::open(&f.directory.path().join("setup-partial.sqlite"), config()).unwrap();
        let mut reservation = limits();
        reservation.deadline = Instant::now() + Duration::from_secs(1);
        reservation.request_timeout = Duration::from_millis(80);
        let mut session = CellBep52PeerSessionV1::new([186; 32], reservation).unwrap();
        let started = Instant::now();
        assert!(fetch_cell_bep52_storage_parallel_v1(
            &destination,
            &f.binding,
            &[address],
            *b"-CV2001-read-peer001",
            parallelism(),
            &mut session
        )
        .is_err());
        let elapsed = started.elapsed();
        worker.join().unwrap().unwrap();
        assert!(elapsed < Duration::from_millis(500));
        assert_eq!(session.deadline(), reservation.deadline);
        assert_eq!(session.usage().refused_connections, 1);
        assert!(session.refusals()[0].1.contains("original deadline"));
        assert!(session.usage().received_bytes > 68);
        assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
    }
}

#[test]
fn parallel_partial_handshake_write_retains_exact_original_send_allowance() {
    let f = fixture(65_536, 65_536);
    let (address, worker) = raw_peer(&f, |stream, _, _| {
        let mut bytes = Vec::new();
        stream.read_to_end(&mut bytes)?;
        require(bytes.len() == 17, "partial handshake actual byte count")
    });
    let destination =
        CellStoreV1::open(&f.directory.path().join("setup-write-cap.sqlite"), config()).unwrap();
    let mut reservation = limits();
    reservation.max_sent_bytes = 17;
    let mut session = CellBep52PeerSessionV1::new([187; 32], reservation).unwrap();
    assert!(fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &[address],
        *b"-CV2001-read-peer001",
        parallelism(),
        &mut session
    )
    .is_err());
    worker.join().unwrap().unwrap();
    assert_eq!(session.usage().sent_bytes, 17);
    assert_eq!(session.usage().received_bytes, 0);
    assert_eq!(session.usage().sent_messages, 0);
    assert_eq!(session.usage().connection_attempts, 1);
    assert_eq!(session.usage().refused_connections, 1);
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
}

#[test]
fn parallel_setup_cancellation_latches_before_peer_metadata_and_cannot_resume() {
    let f = fixture(65_536, 65_536);
    let mut session = CellBep52PeerSessionV1::new([188; 32], limits()).unwrap();
    let cancel = session.cancellation_handle();
    let trigger = cancel.clone();
    let (address, worker) = raw_peer(&f, move |stream, _, _| {
        stream.read_exact(&mut [0; 68])?;
        trigger.store(true, Ordering::Release);
        let mut trailing = Vec::new();
        stream.read_to_end(&mut trailing)?;
        require(
            trailing.is_empty(),
            "cancelled setup must not send metadata requests",
        )
    });
    let destination =
        CellStoreV1::open(&f.directory.path().join("setup-cancel.sqlite"), config()).unwrap();
    assert!(fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &[address],
        *b"-CV2001-read-peer001",
        parallelism(),
        &mut session
    )
    .is_err());
    worker.join().unwrap().unwrap();
    assert_eq!(session.usage().connection_attempts, 1);
    assert_eq!(session.usage().sent_bytes, 68);
    assert_eq!(session.usage().received_bytes, 0);
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
    let before = session.usage().clone();
    cancel.store(false, Ordering::Release);
    assert!(fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &[address],
        *b"-CV2001-read-peer001",
        parallelism(),
        &mut session
    )
    .is_err());
    assert_eq!(*session.usage(), before);
}

#[test]
fn parallel_data_cancellation_closes_pending_handshake_and_keeps_owner_latched() {
    use std::sync::atomic::AtomicBool;

    let f = fixture(131_072, 65_536);
    let mut session = CellBep52PeerSessionV1::new([189; 32], limits()).unwrap();
    let cancel = session.cancellation_handle();
    let observed = std::sync::Arc::new(AtomicBool::new(false));
    let pending_observed = observed.clone();
    let pending_cancel = cancel.clone();
    let (pending, pending_worker) = raw_peer(&f, move |stream, _, _| {
        // Never answer the handshake: this socket must remain setup-pending
        // when an admitted peer triggers mid-data cancellation.
        stream.read_exact(&mut [0; 68])?;
        pending_observed.store(true, Ordering::Release);
        let mut trailing = Vec::new();
        match stream.read_to_end(&mut trailing) {
            Ok(_) => {}
            Err(error)
                if error.kind() == std::io::ErrorKind::ConnectionReset
                    && pending_cancel.load(Ordering::Acquire) => {}
            Err(error) => return Err(error.into()),
        }
        require(
            trailing.is_empty() && pending_cancel.load(Ordering::Acquire),
            "pending setup closed only after actual data cancellation, with no further writes",
        )
    });
    let trigger = cancel.clone();
    let ready = observed.clone();
    let (active, active_worker) = scripted_peer(&f, limits(), move |stream, server, _, _| {
        while !ready.load(Ordering::Acquire) {
            check_deadline(server.deadline())?;
            std::thread::sleep(Duration::from_millis(1));
        }
        request(stream, server)?;
        trigger.store(true, Ordering::Release);
        drain_closed(stream, server);
        Ok(())
    });
    let destination = CellStoreV1::open(
        &f.directory.path().join("mixed-phase-cancel.sqlite"),
        config(),
    )
    .unwrap();
    let peers = [pending, active];
    assert!(fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &peers,
        *b"-CV2001-read-peer001",
        parallelism(),
        &mut session,
    )
    .is_err());
    active_worker.join().unwrap().unwrap();
    pending_worker.join().unwrap().unwrap();
    assert!(observed.load(Ordering::Acquire) && cancel.load(Ordering::Acquire));
    assert_eq!(session.usage().connection_attempts, 2);
    assert_eq!(session.usage().completed_fetches, 0);
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
    let before = session.usage().clone();
    cancel.store(false, Ordering::Release);
    assert!(matches!(
        fetch_cell_bep52_storage_parallel_v1(
            &destination,
            &f.binding,
            &peers,
            *b"-CV2001-read-peer001",
            parallelism(),
            &mut session,
        ),
        Err(CellErrorV1::Invalid("BEP52 operation cancelled"))
    ));
    assert_eq!(*session.usage(), before);
}

#[test]
fn parallel_connect_readiness_does_not_treat_refused_socket_as_authenticated_peer() {
    let f = fixture(65_536, 65_536);
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    drop(listener);
    let destination =
        CellStoreV1::open(&f.directory.path().join("connect-error.sqlite"), config()).unwrap();
    let mut session = CellBep52PeerSessionV1::new([189; 32], limits()).unwrap();
    assert!(fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.binding,
        &[address],
        *b"-CV2001-read-peer001",
        parallelism(),
        &mut session
    )
    .is_err());
    assert_eq!(session.usage().connection_attempts, 1);
    assert_eq!(session.usage().refused_connections, 1);
    assert_eq!(session.usage().sent_bytes, 0);
    assert_eq!(session.usage().received_bytes, 0);
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
}
