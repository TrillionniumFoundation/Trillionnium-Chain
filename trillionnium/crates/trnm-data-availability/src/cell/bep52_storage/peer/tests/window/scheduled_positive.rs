//! Real normal TCP/SQLite checks of each explicit scheduling choice.
//! Original quantum tests remain separate and unchanged.
use super::*;

#[test]
fn scheduled_request_timeout_keeps_spent_owner_and_allows_valid_remaining_work() {
    let f = fixture(2 * 16_384, 16_384);
    for (schedule_index, schedule) in SCHEDULES.into_iter().enumerate() {
        let reservation = limits();
        let (waiting, waiting_worker) = scripted_peer(&f, reservation, |stream, server, _, _| {
            let _ = request(stream, server)?;
            thread::sleep(Duration::from_millis(250));
            Ok(()) // A valid source ended without replying to this request.
        });
        let destination = CellStoreV1::open(
            &f.directory
                .path()
                .join(format!("scheduled-timeout-{schedule_index}.sqlite")),
            config(),
        )
        .unwrap();
        let mut client_reservation = reservation;
        client_reservation.request_timeout = Duration::from_millis(100);
        let mut session = CellBep52PeerSessionV1::new([233; 32], client_reservation).unwrap();
        let policy = CellBep52StorageParallelismV1::new(2, window(64)).unwrap();
        let first = fetch_cell_bep52_storage_parallel_ready_scheduled_v1(
            &destination,
            &f.binding,
            &[waiting],
            *b"-CV2001-read-peer001",
            policy,
            schedule,
            &mut session,
        );
        waiting_worker.join().unwrap().unwrap();
        assert!(first.is_err());
        assert_eq!(session.usage().completed_fetches, 0);
        assert_eq!(session.usage().refused_connections, 1);
        assert!(session.usage().sent_bytes > 0);
        assert!(session.usage().received_bytes > 0);
        assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
        let spent = session.usage().clone();
        let (healthy, worker) = start_seed(&f.cache, &f.binding, reservation);
        let result = fetch_cell_bep52_storage_parallel_ready_scheduled_v1(
            &destination,
            &f.binding,
            &[waiting, healthy],
            *b"-CV2001-read-peer001",
            policy,
            schedule,
            &mut session,
        );
        worker.join().unwrap().unwrap();
        let report = result.unwrap();
        assert_counts(&report, schedule.quantum(), 2, 2);
        assert_eq!(session.operation_id(), [233; 32]);
        assert_eq!(session.deadline(), reservation.deadline);
        assert_eq!(
            session.usage().connection_attempts,
            spent.connection_attempts + 1
        );
        assert_eq!(
            session.usage().refused_connections,
            spent.refused_connections
        );
        assert!(session.usage().sent_bytes > spent.sent_bytes);
        assert!(session.usage().received_bytes > spent.received_bytes);
        assert_eq!(session.usage().completed_fetches, 1);
        destination.verify_complete(f.binding.manifest()).unwrap();
    }
}

#[test]
fn scheduled_waiting_peer_stops_empty_sweeps_and_commits_before_next_chunk() {
    let f = fixture(3 * 16_384, 16_384);
    for (schedule_index, schedule) in SCHEDULES.into_iter().enumerate() {
        let reservation = limits();
        let path = f
            .directory
            .path()
            .join(format!("scheduled-barrier-{schedule_index}.sqlite"));
        let destination = CellStoreV1::open(&path, config()).unwrap();
        let probe_path = path.clone();
        let (address, worker) =
            scripted_peer(&f, reservation, move |stream, server, binding, payload| {
                for (index, chunk) in binding.manifest().chunks().iter().enumerate() {
                    let body = request(stream, server)?;
                    let (piece_index, begin, length) = parse_block_request(&body)?;
                    require(
                        piece_index == index as u32 && begin == 0 && length == chunk.size,
                        "scheduled ordinary source chunk order",
                    )?;
                    if index > 0 {
                        let probe = CellStoreV1::open(&probe_path, config())?;
                        let previous = &binding.manifest().chunks()[index - 1];
                        require(
                            probe.chunk(previous.sha256)?.is_some(),
                            "scheduled next chunk requested before original publication",
                        )?;
                    }
                    thread::sleep(Duration::from_millis(10));
                    send(stream, server, &piece(&body, binding, payload))?;
                }
                drain_closed(stream, server);
                Ok(())
            });
        let mut session = CellBep52PeerSessionV1::new([231; 32], reservation).unwrap();
        let report = fetch_cell_bep52_storage_parallel_ready_scheduled_v1(
            &destination,
            &f.binding,
            &[address],
            *b"-CV2001-read-peer001",
            CellBep52StorageParallelismV1::new(1, window(64)).unwrap(),
            schedule,
            &mut session,
        )
        .unwrap();
        worker.join().unwrap().unwrap();
        assert_counts(&report, schedule.quantum(), 1, 3);
        assert!(report.scheduling.rounds_without_network_progress.unwrap() > 0);
        assert_eq!(
            report
                .scheduling
                .largest_round_step_calls_without_network_progress,
            1
        );
        destination.verify_complete(f.binding.manifest()).unwrap();
    }
}

// Gate only actual healthy data replies until the closing peer has parsed
// its original request. All peers complete the ordinary native wire admission,
// and the reader must still reject exactly the deliberately closed data peer.
// This test-only choreography prevents an unneeded redundant peer from being
// dropped before the intended fault is exercised. No owner deadline is renewed.
fn gated_healthy_peer(
    f: &Fixture,
    reservation: CellBep52PeerLimitsV1,
    reached: std::sync::Arc<std::sync::atomic::AtomicBool>,
) -> (SocketAddr, thread::JoinHandle<CellResultV1<()>>) {
    scripted_peer(f, reservation, move |stream, server, binding, payload| {
        while let Some(request) = server.read_frame(stream, server.deadline(), true)? {
            require(
                request.first() == Some(&6),
                "scheduled healthy data request",
            )?;
            let original = server.request_deadline()?;
            while !reached.load(Ordering::Acquire) {
                server.check(original)?;
                thread::sleep(Duration::from_millis(1));
            }
            send(stream, server, &piece(&request, binding, payload))?;
        }
        Ok(())
    })
}

#[test]
fn scheduled_partial_cache_and_normal_peer_close_preserve_ready_identity() {
    let f = fixture(5 * 16_384, 16_384);
    for (schedule_index, schedule) in SCHEDULES.into_iter().enumerate() {
        let reservation = limits();
        let path = f
            .directory
            .path()
            .join(format!("scheduled-close-{schedule_index}.sqlite"));
        let destination = CellStoreV1::open(&path, config()).unwrap();
        destination
            .put_chunk(&f.binding.manifest().chunks()[0], &f.bytes[..16_384])
            .unwrap();
        let reached = std::sync::Arc::new(std::sync::atomic::AtomicBool::new(false));
        let (first, first_worker) = gated_healthy_peer(&f, reservation, reached.clone());
        let closing_reached = reached.clone();
        let (closing, closing_worker) =
            scripted_peer(&f, reservation, move |stream, server, _, _| {
                let _ = request(stream, server)?;
                closing_reached.store(true, Ordering::Release);
                Ok(()) // Ordinary connection closure, no forged response.
            });
        let (last, last_worker) = gated_healthy_peer(&f, reservation, reached.clone());
        let mut session = CellBep52PeerSessionV1::new([232; 32], reservation).unwrap();
        let result = fetch_cell_bep52_storage_parallel_ready_scheduled_v1(
            &destination,
            &f.binding,
            &[first, closing, last],
            *b"-CV2001-read-peer001",
            CellBep52StorageParallelismV1::new(3, window(64)).unwrap(),
            schedule,
            &mut session,
        );
        first_worker.join().unwrap().unwrap();
        closing_worker.join().unwrap().unwrap();
        last_worker.join().unwrap().unwrap();
        assert!(
            reached.load(Ordering::Acquire),
            "closing peer must have parsed an actual request"
        );
        let report = result.unwrap();
        assert_counts(&report, schedule.quantum(), 3, 4);
        assert_eq!(
            report
                .ready_quantum
                .ready_batch
                .parallel
                .fetch
                .cached_chunks,
            1
        );
        assert_eq!(session.usage().completed_fetches, 1);
        assert_eq!(session.usage().refused_connections, 1);
        assert_eq!(session.operation_id(), [232; 32]);
        assert_eq!(session.deadline(), reservation.deadline);
        drop(destination);
        CellStoreV1::open(&path, config())
            .unwrap()
            .verify_complete(f.binding.manifest())
            .unwrap();
    }
}

const SCHEDULES: [CellBep52StorageServiceScheduleV1; 4] = [
    CellBep52StorageServiceScheduleV1::PerPeerBurst(CellBep52StorageServiceQuantumV1::SingleStep),
    CellBep52StorageServiceScheduleV1::PerPeerBurst(CellBep52StorageServiceQuantumV1::UpTo64Steps),
    CellBep52StorageServiceScheduleV1::RoundRobin(CellBep52StorageServiceQuantumV1::SingleStep),
    CellBep52StorageServiceScheduleV1::RoundRobin(CellBep52StorageServiceQuantumV1::UpTo64Steps),
];

fn assert_counts(
    report: &CellBep52StorageReadyScheduledFetchReportV1,
    quantum: CellBep52StorageServiceQuantumV1,
    peers: usize,
    chunks: usize,
) {
    let batch = &report.ready_quantum.ready_batch;
    let service = &report.ready_quantum.service;
    let scheduling = &report.scheduling;
    assert!(scheduling.complete());
    assert_eq!(scheduling.schedule.quantum(), quantum);
    assert_eq!(scheduling.ready_to_store_start.samples, Some(chunks as u64));
    assert_eq!(
        scheduling.ready_to_store_return.samples,
        Some(chunks as u64)
    );
    assert!(
        scheduling.ready_to_store_start.maximum_ns <= scheduling.ready_to_store_return.maximum_ns
    );
    assert!(scheduling.largest_round_step_calls <= peers * quantum.maximum());
    assert!(scheduling.largest_round_step_calls_without_network_progress <= peers);
    assert!(scheduling.rounds_without_network_progress <= scheduling.outer_rounds);
    assert!(
        scheduling.round_robin_sweeps_without_network_progress <= scheduling.round_robin_sweeps
    );
    for latency in [
        &scheduling.ready_to_store_start,
        &scheduling.ready_to_store_return,
    ] {
        assert_eq!(
            latency.buckets.iter().map(|n| n.unwrap()).sum::<u64>(),
            chunks as u64
        );
    }
    if matches!(
        scheduling.schedule,
        CellBep52StorageServiceScheduleV1::PerPeerBurst(_)
    ) {
        assert_eq!(scheduling.round_robin_sweeps, Some(0));
    }

    assert!(service.complete());
    assert_eq!(service.maximum_steps_per_peer_round, quantum.maximum());
    let calls = service.step_calls.unwrap();
    let rounds = service.peer_service_rounds.unwrap();
    assert!(rounds <= calls);
    assert!(calls <= rounds * quantum.maximum() as u64);
    assert!(service.largest_peer_service_calls <= quantum.maximum());
    assert_eq!(batch.published_chunks, chunks as u64);
    assert_eq!(batch.parallel.fetch.downloaded_chunks, chunks);
    if chunks == 0 {
        assert_eq!(calls, 0);
        assert_eq!(rounds, 0);
        assert_eq!(service.largest_peer_service_calls, 0);
        assert_eq!(batch.successful_publication_batches, 0);
        assert_eq!(batch.largest_publication_batch, 0);
    } else {
        assert!(calls > 0 && rounds > 0);
        assert!(service.largest_peer_service_calls > 0);
        assert!((chunks.div_ceil(peers) as u64..=chunks as u64)
            .contains(&batch.successful_publication_batches));
        assert!((1..=peers).contains(&batch.largest_publication_batch));
    }
    assert!(batch.parallel.peak_active_peers <= peers);
    assert!(batch.parallel.peak_staged_payload_bytes <= peers * MAX_CHUNK_BYTES as usize);
}

#[test]
fn scheduled_preserves_valid_bytes_reopen_and_unspent_cache_reentry() {
    let f = fixture(2 * MAX_CHUNK_BYTES as usize + 251, MAX_CHUNK_BYTES);
    let chunks = f.binding.manifest().chunks();
    assert_eq!(chunks.len(), 3);
    assert_eq!(
        chunks
            .iter()
            .map(|chunk| chunk.sha256)
            .collect::<BTreeSet<_>>()
            .len(),
        3
    );
    for (schedule_index, schedule) in SCHEDULES.into_iter().enumerate() {
        let quantum = schedule.quantum();
        for peers in [1, 2] {
            let reservation = limits();
            let mut addresses = Vec::new();
            let mut workers = Vec::new();
            for _ in 0..peers {
                let (address, worker) = start_seed(&f.cache, &f.binding, reservation);
                addresses.push(address);
                workers.push(worker);
            }
            let path = f.directory.path().join(format!(
                "scheduled-{schedule_index}-quantum-{}-{peers}.sqlite",
                quantum.maximum()
            ));
            let destination = CellStoreV1::open(&path, config()).unwrap();
            let mut session = CellBep52PeerSessionV1::new([217; 32], reservation).unwrap();
            let policy = CellBep52StorageParallelismV1::new(peers, window(64)).unwrap();
            let result = fetch_cell_bep52_storage_parallel_ready_scheduled_v1(
                &destination,
                &f.binding,
                &addresses,
                *b"-CV2001-read-peer001",
                policy,
                schedule,
                &mut session,
            );
            for worker in workers {
                worker.join().unwrap().unwrap();
            }
            let report = result.unwrap();
            assert_counts(&report, quantum, peers, chunks.len());
            assert_eq!(
                report
                    .ready_quantum
                    .ready_batch
                    .parallel
                    .fetch
                    .downloaded_bytes,
                f.bytes.len() as u64
            );
            assert_eq!(
                destination.cache_usage().unwrap().chunk_rows,
                chunks.len() as u64
            );
            assert_eq!(session.operation_id(), [217; 32]);
            assert_eq!(session.deadline(), reservation.deadline);
            assert_eq!(session.usage().connection_attempts, peers as u64);
            assert_eq!(session.usage().refused_connections, 0);
            assert_eq!(session.usage().completed_fetches, 1);
            destination.verify_complete(f.binding.manifest()).unwrap();
            drop(destination);

            let reopened = CellStoreV1::open(&path, config()).unwrap();
            reopened.verify_complete(f.binding.manifest()).unwrap();
            let mut offset = 0;
            for chunk in chunks {
                let bytes = reopened.chunk(chunk.sha256).unwrap().unwrap();
                let end = offset + chunk.size as usize;
                assert_eq!(bytes, f.bytes[offset..end]);
                offset = end;
            }
            assert_eq!(offset, f.bytes.len());
            let before = session.usage().clone();
            let cached = fetch_cell_bep52_storage_parallel_ready_scheduled_v1(
                &reopened,
                &f.binding,
                &[],
                *b"-CV2001-read-peer001",
                policy,
                schedule,
                &mut session,
            )
            .unwrap();
            assert_counts(&cached, quantum, peers, 0);
            assert_eq!(
                cached
                    .ready_quantum
                    .ready_batch
                    .parallel
                    .fetch
                    .cached_chunks,
                chunks.len()
            );
            assert_eq!(
                cached
                    .ready_quantum
                    .ready_batch
                    .parallel
                    .fetch
                    .downloaded_bytes,
                0
            );
            assert_eq!(session.operation_id(), [217; 32]);
            assert_eq!(session.deadline(), reservation.deadline);
            assert_eq!(
                session.usage().connection_attempts,
                before.connection_attempts
            );
            assert_eq!(session.usage().sent_bytes, before.sent_bytes);
            assert_eq!(session.usage().received_bytes, before.received_bytes);
            assert_eq!(session.usage().sent_messages, before.sent_messages);
            assert_eq!(session.usage().received_messages, before.received_messages);
            assert_eq!(
                session.usage().completed_fetches,
                before.completed_fetches + 1
            );
        }
    }
}

#[test]
fn scheduled_preserves_legal_choke_cycles_and_reversed_valid_responses() {
    let f = fixture(3 * 32_768 + 251, 32_768);
    assert_eq!(f.binding.manifest().chunks().len(), 4);
    for (schedule_index, schedule) in SCHEDULES.into_iter().enumerate() {
        let quantum = schedule.quantum();
        for maximum in [1_usize, 16, 64] {
            let reservation = limits();
            let (address, worker) =
                scripted_peer(&f, reservation, move |stream, server, binding, payload| {
                    for (index, chunk) in binding.manifest().chunks().iter().enumerate() {
                        let mut requested = 0_u32;
                        while requested < chunk.size {
                            let mut batch = Vec::new();
                            for _ in 0..maximum {
                                if requested == chunk.size {
                                    break;
                                }
                                let body = request(stream, server)?;
                                let (piece_index, begin, length) = parse_block_request(&body)?;
                                require(
                                    piece_index == index as u32 && begin == requested,
                                    "quantum normal fixture requested coordinate",
                                )?;
                                requested += length;
                                batch.push(body);
                            }
                            // Original legitimate episode: requests admitted while
                            // unchoked are fulfilled correctly while now choked.
                            send(stream, server, &[0])?;
                            for body in batch.into_iter().rev() {
                                send(stream, server, &piece(&body, binding, payload))?;
                            }
                            let final_batch = index + 1 == binding.manifest().chunks().len()
                                && requested == chunk.size;
                            if !final_batch {
                                send(stream, server, &[1])?;
                            }
                        }
                    }
                    let deadline = server.deadline();
                    while let Some(body) = server.read_frame(stream, deadline, true)? {
                        require(body == [3], "quantum normal fixture final control")?;
                    }
                    Ok(())
                });
            let destination = CellStoreV1::open(
                &f.directory.path().join(format!(
                    "scheduled-{schedule_index}-quantum-compose-{}-{maximum}.sqlite",
                    quantum.maximum()
                )),
                config(),
            )
            .unwrap();
            let mut session = CellBep52PeerSessionV1::new([218; 32], reservation).unwrap();
            let policy = CellBep52StorageParallelismV1::new(1, window(maximum)).unwrap();
            let result = fetch_cell_bep52_storage_parallel_ready_scheduled_v1(
                &destination,
                &f.binding,
                &[address],
                *b"-CV2001-read-peer001",
                policy,
                schedule,
                &mut session,
            );
            worker.join().unwrap().unwrap();
            let report = result.unwrap();
            assert_counts(&report, quantum, 1, 4);
            assert_eq!(
                report
                    .ready_quantum
                    .ready_batch
                    .parallel
                    .fetch
                    .downloaded_bytes,
                f.bytes.len() as u64
            );
            assert_eq!(
                report
                    .ready_quantum
                    .ready_batch
                    .parallel
                    .fetch
                    .supplying_peers
                    .len(),
                1
            );
            assert_eq!(destination.cache_usage().unwrap().chunk_rows, 4);
            destination.verify_complete(f.binding.manifest()).unwrap();
            assert_eq!(session.operation_id(), [218; 32]);
            assert_eq!(session.deadline(), reservation.deadline);
            assert_eq!(session.usage().connection_attempts, 1);
            assert_eq!(session.usage().refused_connections, 0);
            assert_eq!(session.usage().completed_fetches, 1);
        }
    }
}

#[test]
fn scheduled_normal_capacity_refusal_keeps_prior_commit_and_spent_owner() {
    let f = fixture(3 * 16_384, 16_384);
    for (schedule_index, schedule) in SCHEDULES.into_iter().enumerate() {
        let quantum = schedule.quantum();
        for peers in [1, 2] {
            let reservation = limits();
            let mut addresses = Vec::new();
            let mut workers = Vec::new();
            for _ in 0..peers {
                let (address, worker) = start_seed(&f.cache, &f.binding, reservation);
                addresses.push(address);
                workers.push(worker);
            }
            let path = f.directory.path().join(format!(
                "scheduled-{schedule_index}-quantum-capacity-{}-{peers}.sqlite",
                quantum.maximum()
            ));
            let mut cache_config = config();
            cache_config.max_chunk_rows = 1;
            let destination = CellStoreV1::open(&path, cache_config).unwrap();
            let mut session = CellBep52PeerSessionV1::new([219; 32], reservation).unwrap();
            let policy = CellBep52StorageParallelismV1::new(peers, window(64)).unwrap();
            let result = fetch_cell_bep52_storage_parallel_ready_scheduled_v1(
                &destination,
                &f.binding,
                &addresses,
                *b"-CV2001-read-peer001",
                policy,
                schedule,
                &mut session,
            );
            let endings: Vec<_> = workers
                .into_iter()
                .map(|worker| worker.join().unwrap().err().map(|error| error.to_string()))
                .collect();
            eprintln!(
                "service_quantum_capacity_endings Q={} peers={peers}: {endings:?}",
                quantum.maximum()
            );
            assert!(result.is_err());
            assert_eq!(session.operation_id(), [219; 32]);
            assert_eq!(session.deadline(), reservation.deadline);
            assert_eq!(session.usage().connection_attempts, peers as u64);
            assert!(session.usage().received_bytes > 16_384);
            assert!(session.usage().sent_bytes > 0);
            assert_eq!(session.usage().completed_fetches, 0);
            assert!(destination.cache_usage().unwrap().chunk_rows <= 1);
            drop(destination);
            let reopened = CellStoreV1::open(&path, cache_config).unwrap();
            let mut offset = 0;
            let mut retained = 0;
            for chunk in f.binding.manifest().chunks() {
                let end = offset + chunk.size as usize;
                if let Some(bytes) = reopened.chunk(chunk.sha256).unwrap() {
                    assert_eq!(bytes, f.bytes[offset..end]);
                    retained += 1;
                }
                offset = end;
            }
            assert!(retained <= 1);
            if peers == 1 {
                assert_eq!(retained, 1);
            }
            assert!(reopened.verify_complete(f.binding.manifest()).is_err());
        }
    }
}
