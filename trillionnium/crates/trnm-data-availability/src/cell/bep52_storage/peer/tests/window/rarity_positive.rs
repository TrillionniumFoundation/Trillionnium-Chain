//! Ordinary partial-provider scheduling over complete valid native TCP frames.
use super::*;
use std::sync::mpsc::{Receiver, SyncSender};

enum ReadyOrder {
    Complete {
        interested: SyncSender<()>,
        partial_ready: Receiver<()>,
        started: SyncSender<()>,
        common_requested: Receiver<()>,
    },
    CommonOnly {
        complete_interested: Receiver<()>,
        ready: SyncSender<()>,
        complete_started: Receiver<()>,
        common_requested: SyncSender<()>,
    },
}

fn scheduled_source(
    fixture: &Fixture,
    reservation: CellBep52PeerLimitsV1,
    order: ReadyOrder,
) -> (SocketAddr, thread::JoinHandle<CellResultV1<BTreeSet<u32>>>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let address = listener.local_addr().unwrap();
    let binding = fixture.binding.clone();
    let payload = fixture.bytes.clone();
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
        let mut owner = CellBep52PeerSessionV1::new([219; 32], reservation)?;
        owner.connection()?;
        let deadline = owner.request_deadline()?;
        receive_handshake(&mut stream, &binding, &mut owner, deadline)?;
        owner.write_all(
            &mut stream,
            &handshake(&binding, *b"-CV2001-seed-peer001"),
            deadline,
        )?;
        owner.send_frame(
            &mut stream,
            &extension_handshake(Some(binding.info_bytes().len())),
            deadline,
        )?;
        let common_only = matches!(&order, ReadyOrder::CommonOnly { .. });
        owner.send_frame(
            &mut stream,
            &[5, if common_only { 0x80 } else { 0xc0 }],
            deadline,
        )?;
        let mut metadata_id = None;
        loop {
            let body = owner.read_frame(&mut stream, deadline, false)?.unwrap();
            if body.starts_with(&[20, 0]) {
                metadata_id = parse_extension_handshake(&body[2..])?.0;
            } else if body.starts_with(&[20, OUR_METADATA_ID]) {
                let (kind, piece, size, bytes) = parse_metadata_body(&body[2..])?;
                require(
                    kind == 0 && piece == 0 && size.is_none() && bytes.is_empty(),
                    "rarity fixture metadata request",
                )?;
                if let ReadyOrder::CommonOnly {
                    complete_interested,
                    ..
                } = &order
                {
                    complete_interested
                        .recv_timeout(reservation.request_timeout)
                        .map_err(|_| CellErrorV1::Invalid("rarity fixture complete ready"))?;
                }
                let info = binding.info_bytes();
                owner.send_frame(
                    &mut stream,
                    &metadata_message(metadata_id.unwrap(), 1, 0, Some(info.len()), &info),
                    deadline,
                )?;
            } else {
                require(body == [2], "rarity fixture interest")?;
                match &order {
                    ReadyOrder::Complete {
                        interested,
                        partial_ready,
                        ..
                    } => {
                        interested
                            .send(())
                            .map_err(|_| CellErrorV1::Invalid("rarity fixture ready receiver"))?;
                        partial_ready
                            .recv_timeout(reservation.request_timeout)
                            .map_err(|_| CellErrorV1::Invalid("rarity fixture partial ready"))?;
                    }
                    ReadyOrder::CommonOnly {
                        ready,
                        complete_started,
                        ..
                    } => {
                        ready
                            .send(())
                            .map_err(|_| CellErrorV1::Invalid("rarity fixture ready receiver"))?;
                        complete_started
                            .recv_timeout(reservation.request_timeout)
                            .map_err(|_| CellErrorV1::Invalid("rarity fixture first request"))?;
                    }
                }
                owner.send_frame(&mut stream, &[1], deadline)?;
                break;
            }
        }
        // The common-only source unchokes after the complete source receives
        // its first actual unique-piece request. The complete source withholds
        // that first data reply until the common source parses a real request
        // for piece zero. Otherwise a fast complete source can legally finish
        // piece one and take piece zero before the other socket is serviced.
        // The original owner is not changed or told to wait; only the test
        // suppliers coordinate actual frames under their original allowances.
        // This is a deterministic scheduling check, not a latency benchmark.
        let mut requested = BTreeSet::new();
        while let Some(body) = owner.read_frame(&mut stream, reservation.deadline, true)? {
            if body == [3] {
                break;
            }
            require(
                body.first() == Some(&6),
                "rarity fixture actual request frame",
            )?;
            let (index, begin, length) = parse_block_request(&body)?;
            require(
                index < 2 && (!common_only || index == 0),
                "rarity fixture offered piece",
            )?;
            require(
                length > 0
                    && length <= 16_384
                    && begin
                        .checked_add(length)
                        .is_some_and(|end| end <= binding.manifest().chunks()[index as usize].size),
                "rarity fixture valid original block bounds",
            )?;
            if requested.is_empty() {
                match &order {
                    ReadyOrder::Complete {
                        started,
                        common_requested,
                        ..
                    } => {
                        require(
                            index == 1,
                            "rarity fixture first complete request must be unique",
                        )?;
                        started.send(()).map_err(|_| {
                            CellErrorV1::Invalid("rarity fixture first request receiver")
                        })?;
                        let remaining = reservation
                            .deadline
                            .saturating_duration_since(Instant::now());
                        common_requested
                            .recv_timeout(reservation.request_timeout.min(remaining))
                            .map_err(|_| {
                                CellErrorV1::Invalid("rarity fixture actual common request missing")
                            })?;
                        owner.check(reservation.deadline)?;
                    }
                    ReadyOrder::CommonOnly {
                        common_requested, ..
                    } => {
                        // This signal follows parsing an actual valid piece-zero
                        // request, not merely sending an unchoke or a bitfield.
                        common_requested.send(()).map_err(|_| {
                            CellErrorV1::Invalid("rarity fixture actual common request receiver")
                        })?;
                    }
                }
            }
            requested.insert(index);
            send(&mut stream, &mut owner, &piece(&body, &binding, &payload))?;
        }
        Ok(requested)
    });
    (address, worker)
}

#[test]
fn parallel_native_known_partial_sources_keep_the_unique_piece_supplier_available() {
    let fixture = fixture(131_072, 65_536);
    assert_eq!(fixture.binding.manifest().chunks().len(), 2);
    let mut reservation = limits();
    reservation.max_connections = 2;
    let (first_interested, after_first_interested) = mpsc::sync_channel(1);
    let (second_ready, after_second_ready) = mpsc::sync_channel(1);
    let (complete_started, after_complete_started) = mpsc::sync_channel(1);
    let (common_requested, after_common_requested) = mpsc::sync_channel(1);
    let (complete, complete_worker) = scheduled_source(
        &fixture,
        reservation,
        ReadyOrder::Complete {
            interested: first_interested,
            partial_ready: after_second_ready,
            started: complete_started,
            common_requested: after_common_requested,
        },
    );
    let (common, common_worker) = scheduled_source(
        &fixture,
        reservation,
        ReadyOrder::CommonOnly {
            complete_interested: after_first_interested,
            ready: second_ready,
            complete_started: after_complete_started,
            common_requested,
        },
    );
    let destination = CellStoreV1::open(
        &fixture.directory.path().join("partial-rarity.sqlite"),
        config(),
    )
    .unwrap();
    let mut owner = CellBep52PeerSessionV1::new([220; 32], reservation).unwrap();
    let result = fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &fixture.binding,
        &[complete, common],
        *b"-CV2001-read-peer001",
        CellBep52StorageParallelismV1::new(2, window(8)).unwrap(),
        &mut owner,
    );
    let complete_requests = complete_worker.join().unwrap().unwrap();
    let common_requests = common_worker.join().unwrap().unwrap();
    let report = result.unwrap();
    destination
        .verify_complete(fixture.binding.manifest())
        .unwrap();
    assert_eq!(complete_requests, BTreeSet::from([1]));
    assert_eq!(common_requests, BTreeSet::from([0]));
    assert_eq!(
        report.fetch.supplying_peers,
        BTreeSet::from([complete, common])
    );
    assert_eq!(report.fetch.downloaded_chunks, 2);
    assert_eq!(report.fetch.downloaded_bytes, fixture.bytes.len() as u64);
    assert_eq!(owner.deadline(), reservation.deadline);
    assert_eq!(owner.operation_id(), [220; 32]);
    assert_eq!(owner.usage().connection_attempts, 2);
    assert_eq!(owner.usage().refused_connections, 0);
    assert_eq!(owner.usage().completed_fetches, 1);
}
