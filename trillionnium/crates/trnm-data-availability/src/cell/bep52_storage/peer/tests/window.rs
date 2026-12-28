//! Real native TCP controls for the explicit bounded request window.
use super::*;

mod composition_positive;
#[cfg(unix)]
mod idle_wait_positive;
mod parallel_controls;
#[cfg(unix)]
mod parallel_setup_controls;
#[cfg(unix)]
mod rarity_positive;
mod scheduled_positive;
mod service_quantum_positive;

fn window(maximum: usize) -> CellBep52StorageRequestWindowV1 {
    CellBep52StorageRequestWindowV1::new(maximum).unwrap()
}

pub(super) fn scripted_peer<F>(
    f: &Fixture,
    reservation: CellBep52PeerLimitsV1,
    script: F,
) -> (SocketAddr, thread::JoinHandle<CellResultV1<()>>)
where
    F: FnOnce(
            &mut TcpStream,
            &mut CellBep52PeerSessionV1,
            &CellBep52StorageBindingV2,
            &[u8],
        ) -> CellResultV1<()>
        + Send
        + 'static,
{
    scripted_peer_with_admission(f, reservation, Admission::Unchoke, script)
}

#[derive(Clone, Copy)]
enum Admission {
    Unchoke,
    Choked,
    WithholdMetadata,
}

fn scripted_peer_with_admission<F>(
    f: &Fixture,
    reservation: CellBep52PeerLimitsV1,
    admission: Admission,
    script: F,
) -> (SocketAddr, thread::JoinHandle<CellResultV1<()>>)
where
    F: FnOnce(
            &mut TcpStream,
            &mut CellBep52PeerSessionV1,
            &CellBep52StorageBindingV2,
            &[u8],
        ) -> CellResultV1<()>
        + Send
        + 'static,
{
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let address = listener.local_addr().unwrap();
    let binding = f.binding.clone();
    let payload = f.bytes.clone();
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
        let mut session = CellBep52PeerSessionV1::new([201; 32], reservation)?;
        session.connection()?;
        let deadline = session.request_deadline()?;
        receive_handshake(&mut stream, &binding, &mut session, deadline)?;
        session.write_all(
            &mut stream,
            &handshake(&binding, *b"-CV2001-seed-peer001"),
            deadline,
        )?;
        session.send_frame(
            &mut stream,
            &extension_handshake(Some(binding.info_bytes().len())),
            deadline,
        )?;
        let count = binding.manifest().chunks().len();
        let mut bitfield = vec![0xff; 1 + count.div_ceil(8)];
        bitfield[0] = 5;
        if !count.is_multiple_of(8) {
            *bitfield.last_mut().unwrap() <<= 8 - count % 8;
        }
        session.send_frame(&mut stream, &bitfield, deadline)?;
        let mut metadata_id = None;
        loop {
            let body = session.read_frame(&mut stream, deadline, false)?.unwrap();
            if body.starts_with(&[20, 0]) {
                metadata_id = parse_extension_handshake(&body[2..])?.0;
            } else if body.starts_with(&[20, OUR_METADATA_ID]) {
                let (kind, piece, size, bytes) = parse_metadata_body(&body[2..])?;
                require(
                    kind == 0 && piece == 0 && size.is_none() && bytes.is_empty(),
                    "window fixture metadata request",
                )?;
                if matches!(admission, Admission::WithholdMetadata) {
                    drain_closed(&mut stream, &mut session);
                    return Ok(());
                }
                let info = binding.info_bytes();
                session.send_frame(
                    &mut stream,
                    &metadata_message(metadata_id.unwrap(), 1, 0, Some(info.len()), &info),
                    deadline,
                )?;
            } else {
                require(body == [2], "window fixture interest")?;
                if matches!(admission, Admission::Unchoke) {
                    session.send_frame(&mut stream, &[1], deadline)?;
                }
                break;
            }
        }
        script(&mut stream, &mut session, &binding, &payload)
    });
    (address, worker)
}

pub(super) fn request(
    stream: &mut TcpStream,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<Vec<u8>> {
    let deadline = session.request_deadline()?;
    let body = session.read_frame(stream, deadline, false)?.unwrap();
    require(body.first() == Some(&6), "window fixture expected request")?;
    parse_block_request(&body)?;
    Ok(body)
}

pub(super) fn piece(
    request: &[u8],
    binding: &CellBep52StorageBindingV2,
    payload: &[u8],
) -> Vec<u8> {
    let (index, begin, length) = parse_block_request(request).unwrap();
    let start = index as usize * binding.manifest().chunk_bytes() as usize + begin as usize;
    let mut body = vec![7];
    body.extend_from_slice(&index.to_be_bytes());
    body.extend_from_slice(&begin.to_be_bytes());
    body.extend_from_slice(&payload[start..start + length as usize]);
    body
}

pub(super) fn send(
    stream: &mut TcpStream,
    session: &mut CellBep52PeerSessionV1,
    body: &[u8],
) -> CellResultV1<()> {
    let deadline = session.request_deadline()?;
    session.send_frame(stream, body, deadline)
}

fn finish(stream: &mut TcpStream, session: &mut CellBep52PeerSessionV1) -> CellResultV1<()> {
    let deadline = session.request_deadline()?;
    require(
        session.read_frame(stream, deadline, false)?.as_deref() == Some(&[3][..]),
        "window fixture final not-interested",
    )
}

pub(super) fn drain_closed(stream: &mut TcpStream, session: &mut CellBep52PeerSessionV1) {
    let deadline = session.deadline();
    while let Ok(Some(_)) = session.read_frame(stream, deadline, true) {}
}

#[test]
fn window_policy_accepts_only_one_through_sixty_four() {
    assert!(CellBep52StorageRequestWindowV1::new(0).is_err());
    assert!(CellBep52StorageRequestWindowV1::new(65).is_err());
    assert!(CellBep52StorageRequestWindowV1::new(usize::MAX).is_err());
    assert_eq!(window(1).maximum(), 1);
    assert_eq!(window(64).maximum(), 64);
}

#[test]
fn native_windows_preserve_original_four_mib_rows_and_complete_readback() {
    let f = fixture(MAX_CHUNK_BYTES as usize + 251, MAX_CHUNK_BYTES);
    for maximum in [1, 8, 32, 64] {
        let reservation = limits();
        let (address, worker) = start_seed(&f.cache, &f.binding, reservation);
        let destination = CellStoreV1::open(
            &f.directory.path().join(format!("window-{maximum}.sqlite")),
            config(),
        )
        .unwrap();
        let mut session = CellBep52PeerSessionV1::new([202; 32], reservation).unwrap();
        let report = fetch_cell_bep52_storage_windowed_v2(
            &destination,
            &f.binding,
            &[address],
            *b"-CV2001-read-peer001",
            window(maximum),
            &mut session,
        );
        worker.join().unwrap().unwrap();
        let report = report.unwrap();
        assert_eq!(report.downloaded_bytes, f.bytes.len() as u64);
        assert_eq!(report.downloaded_chunks, 2);
        assert_eq!(destination.cache_usage().unwrap().chunk_rows, 2);
        assert_eq!(session.usage().sent_messages, 257 + 4);
        assert_eq!(session.usage().completed_fetches, 1);
        destination.verify_complete(f.binding.manifest()).unwrap();
        let before = session.usage().clone();
        let cached = fetch_cell_bep52_storage_windowed_v2(
            &destination,
            &f.binding,
            &[],
            *b"-CV2001-read-peer001",
            window(maximum),
            &mut session,
        )
        .unwrap();
        assert_eq!(cached.cached_chunks, 2);
        assert_eq!(cached.downloaded_bytes, 0);
        assert_eq!(session.usage().received_bytes, before.received_bytes);
        assert_eq!(session.usage().sent_bytes, before.sent_bytes);
    }
}

#[test]
fn native_peer_requires_a_full_window_before_reversing_responses() {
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
                // No response exists before this entire batch was observed.
                for body in pending.iter().rev() {
                    send(stream, session, &piece(body, binding, payload))?;
                }
            }
        }
        finish(stream, session)
    });
    let destination =
        CellStoreV1::open(&f.directory.path().join("reverse.sqlite"), config()).unwrap();
    let mut session = CellBep52PeerSessionV1::new([203; 32], reservation).unwrap();
    let result = fetch_cell_bep52_storage_windowed_v2(
        &destination,
        &f.binding,
        &[address],
        *b"-CV2001-read-peer001",
        window(8),
        &mut session,
    );
    worker.join().unwrap().unwrap();
    assert_eq!(result.unwrap().downloaded_bytes, f.bytes.len() as u64);
    destination.verify_complete(f.binding.manifest()).unwrap();
}

#[derive(Clone, Copy, Debug)]
enum BadReply {
    Unrequested,
    Duplicate,
    Length,
    Index,
    BadReject,
    Reject,
    Corrupt,
}

#[test]
fn native_window_rejects_malformed_and_corrupt_responses_without_publishing() {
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
                        reply[5..9].copy_from_slice(&(8 * CELL_BEP52_LEAF_BYTES_V2).to_be_bytes());
                    }
                    BadReply::Duplicate => send(stream, session, &reply)?,
                    BadReply::Length => {
                        reply.pop();
                    }
                    BadReply::Index => reply[1..5].copy_from_slice(&1u32.to_be_bytes()),
                    BadReply::BadReject | BadReply::Reject => {
                        reply = requests[0].clone();
                        reply[0] = 16;
                        if matches!(bad, BadReply::BadReject) {
                            reply[5..9].copy_from_slice(&1u32.to_be_bytes());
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
        let destination =
            CellStoreV1::open(&f.directory.path().join("bad.sqlite"), config()).unwrap();
        let mut session = CellBep52PeerSessionV1::new([204; 32], reservation).unwrap();
        assert!(
            fetch_cell_bep52_storage_windowed_v2(
                &destination,
                &f.binding,
                &[address],
                *b"-CV2001-read-peer001",
                window(8),
                &mut session,
            )
            .is_err(),
            "{bad:?}"
        );
        worker.join().unwrap().unwrap();
        assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0, "{bad:?}");
        assert_eq!(session.usage().completed_fetches, 0);
        assert_eq!(session.usage().refused_connections, 1);
        assert!(session.usage().received_bytes > 0);
        assert!(session.usage().sent_bytes > 8 * 17);
        let reason = &session.refusals()[0].1;
        let expected = match bad {
            BadReply::Unrequested | BadReply::Duplicate => "unsolicited/duplicate",
            BadReply::Length => "piece length",
            BadReply::Index => "piece index",
            BadReply::BadReject => "reject correlation",
            BadReply::Reject => "request rejected",
            BadReply::Corrupt => "chunk digest",
        };
        assert!(reason.contains(expected), "{bad:?}: {reason}");
    }
}

#[test]
fn native_window_partial_failure_reuses_original_session_and_verified_cache() {
    let f = fixture(65_537, 32_768);
    let reservation = limits();
    let mut short = reservation;
    short.max_sent_bytes = 50_000;
    let (first, failed_worker) = start_seed(&f.cache, &f.binding, short);
    let destination =
        CellStoreV1::open(&f.directory.path().join("resume-window.sqlite"), config()).unwrap();
    let mut session = CellBep52PeerSessionV1::new([205; 32], reservation).unwrap();
    assert!(fetch_cell_bep52_storage_windowed_v2(
        &destination,
        &f.binding,
        &[first],
        *b"-CV2001-read-peer001",
        window(8),
        &mut session,
    )
    .is_err());
    assert!(failed_worker.join().unwrap().is_err());
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 1);
    let before = session.usage().clone();
    let (second, worker) = start_seed(&f.cache, &f.binding, reservation);
    let result = fetch_cell_bep52_storage_windowed_v2(
        &destination,
        &f.binding,
        &[first, second],
        *b"-CV2001-read-peer001",
        window(8),
        &mut session,
    );
    worker.join().unwrap().unwrap();
    let report = result.unwrap();
    assert_eq!(report.cached_chunks, 1);
    assert_eq!(report.downloaded_bytes, f.bytes.len() as u64 - 32_768);
    assert_eq!(session.usage().connection_attempts, 2);
    assert_eq!(session.usage().refused_connections, 1);
    assert!(session.usage().received_bytes > before.received_bytes + f.bytes.len() as u64 - 32_768);
    assert!(session.usage().sent_bytes > before.sent_bytes);
    assert_eq!(session.refusals().len(), 1);
    destination.verify_complete(f.binding.manifest()).unwrap();
}

#[test]
fn native_window_keepalives_cannot_renew_the_oldest_request_deadline() {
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
        // The first pending request is never answered. Ordinary frames keep
        // arriving for longer than its fixed timeout but cannot renew it.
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
        CellStoreV1::open(&f.directory.path().join("deadline-window.sqlite"), config()).unwrap();
    let mut session = CellBep52PeerSessionV1::new([206; 32], reservation).unwrap();
    assert!(fetch_cell_bep52_storage_windowed_v2(
        &destination,
        &f.binding,
        &[address],
        *b"-CV2001-read-peer001",
        window(4),
        &mut session,
    )
    .is_err());
    worker.join().unwrap().unwrap();
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
    assert!(session.refusals()[0].1.contains("BEP52 original deadline"));
    assert_eq!(session.usage().completed_fetches, 0);
}

#[test]
fn native_window_midflight_cancellation_is_latched_and_never_publishes() {
    let f = fixture(65_536, 65_536);
    let reservation = limits();
    let mut session = CellBep52PeerSessionV1::new([207; 32], reservation).unwrap();
    let cancelled = session.cancellation_handle();
    let worker_flag = std::sync::Arc::clone(&cancelled);
    let (address, worker) = scripted_peer(
        &f,
        reservation,
        move |stream, peer_session, binding, payload| {
            let mut requests = Vec::new();
            for _ in 0..4 {
                requests.push(request(stream, peer_session)?);
            }
            send(stream, peer_session, &piece(&requests[0], binding, payload))?;
            worker_flag.store(true, Ordering::Release);
            drain_closed(stream, peer_session);
            Ok(())
        },
    );
    let destination =
        CellStoreV1::open(&f.directory.path().join("cancel-window.sqlite"), config()).unwrap();
    assert!(fetch_cell_bep52_storage_windowed_v2(
        &destination,
        &f.binding,
        &[address],
        *b"-CV2001-read-peer001",
        window(4),
        &mut session,
    )
    .is_err());
    worker.join().unwrap().unwrap();
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
    assert!(session.usage().received_bytes > 0);
    let before = session.usage().clone();
    cancelled.store(false, Ordering::Release);
    assert!(fetch_cell_bep52_storage_windowed_v2(
        &destination,
        &f.binding,
        &[],
        *b"-CV2001-read-peer001",
        window(4),
        &mut session,
    )
    .is_err());
    assert_eq!(session.usage(), &before);
}

#[test]
fn native_window_cached_chunks_cannot_replace_the_complete_payload_digest() {
    let f = fixture(65_537, 65_536);
    let original = f.binding.manifest();
    let mut wrong = original.payload_sha256();
    wrong[0] ^= 1;
    let declared = CellManifestV1::new(
        original.context().clone(),
        original.size(),
        wrong,
        original.chunk_bytes(),
        original.chunks().to_vec(),
    )
    .unwrap();
    let declaration = CellBep52StorageBindingV2::from_roots(
        &declared,
        declared.id(),
        f.binding.piece_roots().to_vec(),
    );
    let imported = CellBep52StorageBindingV2::from_pinned_mapping(
        &declared,
        declared.id(),
        declared.context(),
        declaration.mapping_id(),
        &declaration.mapping_bytes(),
    )
    .unwrap();
    let store = CellStoreV1::open(&f.cache, config()).unwrap();
    let mut session = CellBep52PeerSessionV1::new([208; 32], limits()).unwrap();
    let result = fetch_cell_bep52_storage_windowed_v2(
        &store,
        &imported,
        &[],
        *b"-CV2001-read-peer001",
        window(64),
        &mut session,
    );
    assert!(result
        .unwrap_err()
        .to_string()
        .contains("complete payload digest"));
    assert_eq!(session.usage().completed_fetches, 0);
    assert_eq!(session.usage().connection_attempts, 0);
}
