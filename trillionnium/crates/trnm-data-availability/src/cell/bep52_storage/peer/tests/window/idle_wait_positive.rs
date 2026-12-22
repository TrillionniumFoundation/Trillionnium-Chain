//! Ordinary TCP/SQLite checks for the separately selected idle-wait API.
use super::*;

const MODES: [CellBep52StorageWaitKindV1; 2] = [
    CellBep52StorageWaitKindV1::BoundedSleep1ms,
    CellBep52StorageWaitKindV1::SocketReadiness1ms,
];

fn controller(kind: CellBep52StorageWaitKindV1) -> CellBep52StorageWaitV1 {
    CellBep52StorageWaitV1::new(
        CellBep52StorageServiceScheduleV1::RoundRobin(
            CellBep52StorageServiceQuantumV1::UpTo64Steps,
        ),
        kind,
    )
}

#[test]
fn idle_wait_valid_bytes_reopen_and_cache_reentry_preserve_all_schedules() {
    let f = fixture(2 * 32_768 + 251, 32_768);
    let schedules = [
        CellBep52StorageServiceScheduleV1::PerPeerBurst(
            CellBep52StorageServiceQuantumV1::SingleStep,
        ),
        CellBep52StorageServiceScheduleV1::PerPeerBurst(
            CellBep52StorageServiceQuantumV1::UpTo64Steps,
        ),
        CellBep52StorageServiceScheduleV1::RoundRobin(CellBep52StorageServiceQuantumV1::SingleStep),
        CellBep52StorageServiceScheduleV1::RoundRobin(
            CellBep52StorageServiceQuantumV1::UpTo64Steps,
        ),
    ];
    for (schedule_index, schedule) in schedules.into_iter().enumerate() {
        for (mode_index, kind) in MODES.into_iter().enumerate() {
            let reservation = limits();
            let (first, first_worker) = start_seed(&f.cache, &f.binding, reservation);
            let (second, second_worker) = start_seed(&f.cache, &f.binding, reservation);
            let path = f
                .directory
                .path()
                .join(format!("wait-valid-{schedule_index}-{mode_index}.sqlite"));
            let destination = CellStoreV1::open(&path, config()).unwrap();
            let mut session = CellBep52PeerSessionV1::new([236; 32], reservation).unwrap();
            let mut wait = CellBep52StorageWaitV1::new(schedule, kind);
            let policy = CellBep52StorageParallelismV1::new(2, window(64)).unwrap();
            #[cfg(all(feature = "normal-phase-observer", target_os = "linux"))]
            let collector = crate::normal_phase_observer::Collector::begin().unwrap();
            let result = fetch_cell_bep52_storage_parallel_ready_wait_v1(
                &destination,
                &f.binding,
                &[first, second],
                *b"-CV2001-read-peer001",
                policy,
                &mut wait,
                &mut session,
            );
            #[cfg(all(feature = "normal-phase-observer", target_os = "linux"))]
            let snapshot = collector.finish();
            first_worker.join().unwrap().unwrap();
            second_worker.join().unwrap().unwrap();
            let report = result.unwrap();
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
                    .downloaded_chunks,
                3
            );
            assert_eq!(report.scheduling.schedule, schedule);
            assert!(report.scheduling.complete());
            assert!(wait.report().complete());
            let observation = wait.report().json();
            assert_eq!(observation["wait_kind"], kind.name());
            assert_eq!(observation["legacy_no_progress_sleep_applicable"], false);
            assert!(observation["maximum_fds"].as_u64().unwrap() <= 2);
            if kind == CellBep52StorageWaitKindV1::BoundedSleep1ms {
                assert_eq!(observation["counts"]["poll_calls"], 0);
            } else {
                assert_eq!(
                    observation["counts"]["sleep_calls"],
                    observation["counts"]["guard_sleep_calls"]
                );
            }
            #[cfg(all(feature = "normal-phase-observer", target_os = "linux"))]
            {
                assert!(snapshot.complete());
                // The new wait is reported by its explicit new schema.
                assert_eq!(
                    snapshot.json()["phases"]["consumer_no_progress_sleep"]["calls"],
                    0
                );
            }
            destination.verify_complete(f.binding.manifest()).unwrap();
            drop(destination);
            let reopened = CellStoreV1::open(&path, config()).unwrap();
            let mut offset = 0;
            for chunk in f.binding.manifest().chunks() {
                let end = offset + chunk.size as usize;
                assert_eq!(
                    reopened.chunk(chunk.sha256).unwrap().unwrap(),
                    f.bytes[offset..end]
                );
                offset = end;
            }
            assert_eq!(offset, f.bytes.len());
            let before = session.usage().clone();
            let before_wait = wait.report().json();
            let cached = fetch_cell_bep52_storage_parallel_ready_wait_v1(
                &reopened,
                &f.binding,
                &[],
                *b"-CV2001-read-peer001",
                policy,
                &mut wait,
                &mut session,
            )
            .unwrap();
            assert_eq!(
                cached
                    .ready_quantum
                    .ready_batch
                    .parallel
                    .fetch
                    .cached_chunks,
                3
            );
            assert_eq!(wait.report().json(), before_wait);
            assert_eq!(session.deadline(), reservation.deadline);
            assert_eq!(session.operation_id(), [236; 32]);
            assert_eq!(
                session.usage().connection_attempts,
                before.connection_attempts
            );
            assert_eq!(session.usage().sent_bytes, before.sent_bytes);
            assert_eq!(session.usage().received_bytes, before.received_bytes);
            assert_eq!(
                session.usage().completed_fetches,
                before.completed_fetches + 1
            );
        }
    }
}

#[test]
fn idle_wait_peer_local_expiry_keeps_a_healthy_peer_and_original_global_owner() {
    let f = fixture(2 * 16_384, 16_384);
    for (index, kind) in MODES.into_iter().enumerate() {
        let reservation = limits();
        let (started, received) = mpsc::channel();
        let (waiting, waiting_worker) =
            scripted_peer(&f, reservation, move |stream, server, _, _| {
                let _ = request(stream, server)?;
                started.send(()).unwrap();
                // Valid keepalives never renew the first unanswered request.
                for _ in 0..12 {
                    if send(stream, server, &[]).is_err() {
                        return Ok(());
                    }
                    thread::sleep(Duration::from_millis(20));
                }
                Ok(())
            });
        let (healthy, healthy_worker) =
            scripted_peer(&f, reservation, move |stream, server, binding, payload| {
                let first = request(stream, server)?;
                received.recv_timeout(Duration::from_secs(1)).unwrap();
                send(stream, server, &piece(&first, binding, payload))?;
                let reassigned = request(stream, server)?;
                send(stream, server, &piece(&reassigned, binding, payload))?;
                drain_closed(stream, server);
                Ok(())
            });
        let path = f
            .directory
            .path()
            .join(format!("wait-peer-expiry-{index}.sqlite"));
        let destination = CellStoreV1::open(&path, config()).unwrap();
        let mut client = reservation;
        client.request_timeout = Duration::from_millis(100);
        let mut session = CellBep52PeerSessionV1::new([237; 32], client).unwrap();
        let mut wait = controller(kind);
        let result = fetch_cell_bep52_storage_parallel_ready_wait_v1(
            &destination,
            &f.binding,
            &[waiting, healthy],
            *b"-CV2001-read-peer001",
            CellBep52StorageParallelismV1::new(2, window(1)).unwrap(),
            &mut wait,
            &mut session,
        );
        waiting_worker.join().unwrap().unwrap();
        healthy_worker.join().unwrap().unwrap();
        let report = result.unwrap();
        assert_eq!(
            report
                .ready_quantum
                .ready_batch
                .parallel
                .fetch
                .downloaded_chunks,
            2
        );
        assert_eq!(session.usage().connection_attempts, 2);
        assert_eq!(session.usage().refused_connections, 1);
        assert_eq!(session.usage().completed_fetches, 1);
        assert!(session.refusals()[0].1.contains("BEP52 original deadline"));
        assert_eq!(session.operation_id(), [237; 32]);
        assert_eq!(session.deadline(), reservation.deadline);
        assert!(wait.report().complete());
        destination.verify_complete(f.binding.manifest()).unwrap();
    }
}

#[test]
fn idle_wait_cancelled_partial_transfer_remains_latched_and_unpublished() {
    let f = fixture(65_536, 65_536);
    for (index, kind) in MODES.into_iter().enumerate() {
        let reservation = limits();
        let mut session = CellBep52PeerSessionV1::new([238; 32], reservation).unwrap();
        let flag = session.cancellation_handle();
        let worker_flag = std::sync::Arc::clone(&flag);
        let (address, worker) =
            scripted_peer(&f, reservation, move |stream, server, binding, payload| {
                let mut requests = Vec::new();
                for _ in 0..4 {
                    requests.push(request(stream, server)?);
                }
                send(stream, server, &piece(&requests[0], binding, payload))?;
                worker_flag.store(true, Ordering::Release);
                drain_closed(stream, server);
                Ok(())
            });
        let destination = CellStoreV1::open(
            &f.directory
                .path()
                .join(format!("wait-cancel-{index}.sqlite")),
            config(),
        )
        .unwrap();
        let mut wait = controller(kind);
        let policy = CellBep52StorageParallelismV1::new(1, window(4)).unwrap();
        assert!(fetch_cell_bep52_storage_parallel_ready_wait_v1(
            &destination,
            &f.binding,
            &[address],
            *b"-CV2001-read-peer001",
            policy,
            &mut wait,
            &mut session,
        )
        .is_err());
        worker.join().unwrap().unwrap();
        assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
        assert_eq!(session.usage().completed_fetches, 0);
        assert!(session.usage().received_bytes > 0);
        let before = session.usage().clone();
        flag.store(false, Ordering::Release);
        assert!(fetch_cell_bep52_storage_parallel_ready_wait_v1(
            &destination,
            &f.binding,
            &[],
            *b"-CV2001-read-peer001",
            policy,
            &mut wait,
            &mut session,
        )
        .is_err());
        assert_eq!(session.usage(), &before);
        assert_eq!(session.deadline(), reservation.deadline);
    }
}

#[test]
fn idle_wait_capacity_error_keeps_prior_committed_bytes_and_observation() {
    let f = fixture(3 * 16_384, 16_384);
    for (index, kind) in MODES.into_iter().enumerate() {
        let reservation = limits();
        let (address, worker) = start_seed(&f.cache, &f.binding, reservation);
        let mut cache = config();
        cache.max_chunk_rows = 1;
        let path = f
            .directory
            .path()
            .join(format!("wait-capacity-{index}.sqlite"));
        let destination = CellStoreV1::open(&path, cache).unwrap();
        let mut session = CellBep52PeerSessionV1::new([239; 32], reservation).unwrap();
        let mut wait = controller(kind);
        let result = fetch_cell_bep52_storage_parallel_ready_wait_v1(
            &destination,
            &f.binding,
            &[address],
            *b"-CV2001-read-peer001",
            CellBep52StorageParallelismV1::new(1, window(64)).unwrap(),
            &mut wait,
            &mut session,
        );
        let source_result = worker.join().unwrap();
        eprintln!(
            "ordinary_capacity_source={:?}",
            source_result.err().map(|e| e.to_string())
        );
        assert!(result.is_err());
        assert_eq!(session.usage().completed_fetches, 0);
        assert!(session.usage().received_bytes > 16_384);
        assert!(wait.report().complete());
        assert_eq!(destination.cache_usage().unwrap().chunk_rows, 1);
        drop(destination);
        let reopened = CellStoreV1::open(&path, cache).unwrap();
        assert_eq!(
            reopened
                .chunk(f.binding.manifest().chunks()[0].sha256)
                .unwrap()
                .unwrap(),
            f.bytes[..16_384]
        );
        assert!(reopened.verify_complete(f.binding.manifest()).is_err());
    }
}

#[test]
fn idle_wait_setup_expiry_preserves_spent_owner_for_new_valid_work() {
    use std::io::Read;
    let f = fixture(16_384, 16_384);
    for (index, kind) in MODES.into_iter().enumerate() {
        let reservation = limits();
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        listener.set_nonblocking(true).unwrap();
        let delayed = listener.local_addr().unwrap();
        let waiting_worker = thread::spawn(move || {
            let mut stream = loop {
                match listener.accept() {
                    Ok((stream, _)) => break stream,
                    Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                        check_deadline(reservation.deadline).unwrap();
                        thread::sleep(Duration::from_millis(1));
                    }
                    Err(error) => panic!("ordinary setup source accept: {error}"),
                }
            };
            stream
                .set_read_timeout(Some(Duration::from_secs(1)))
                .unwrap();
            let mut handshake = [0; 68];
            stream.read_exact(&mut handshake).unwrap();
            thread::sleep(Duration::from_millis(200));
        });
        let destination = CellStoreV1::open(
            &f.directory
                .path()
                .join(format!("wait-setup-{index}.sqlite")),
            config(),
        )
        .unwrap();
        let mut client = reservation;
        client.request_timeout = Duration::from_millis(100);
        let mut session = CellBep52PeerSessionV1::new([240; 32], client).unwrap();
        let mut wait = controller(kind);
        let policy = CellBep52StorageParallelismV1::new(2, window(1)).unwrap();
        assert!(fetch_cell_bep52_storage_parallel_ready_wait_v1(
            &destination,
            &f.binding,
            &[delayed],
            *b"-CV2001-read-peer001",
            policy,
            &mut wait,
            &mut session,
        )
        .is_err());
        waiting_worker.join().unwrap();
        let before = session.usage().clone();
        assert_eq!(before.connection_attempts, 1);
        assert_eq!(before.refused_connections, 1);
        assert!(before.sent_bytes >= 68);
        assert_eq!(before.completed_fetches, 0);
        if kind == CellBep52StorageWaitKindV1::SocketReadiness1ms {
            assert!(
                wait.report().json()["counts"]["poll_timeout_returns"]
                    .as_u64()
                    .unwrap()
                    > 0
            );
        }
        let (healthy, worker) = start_seed(&f.cache, &f.binding, reservation);
        let result = fetch_cell_bep52_storage_parallel_ready_wait_v1(
            &destination,
            &f.binding,
            &[delayed, healthy],
            *b"-CV2001-read-peer001",
            policy,
            &mut wait,
            &mut session,
        );
        worker.join().unwrap().unwrap();
        assert!(result.is_ok());
        assert_eq!(
            session.usage().connection_attempts,
            before.connection_attempts + 1
        );
        assert_eq!(
            session.usage().refused_connections,
            before.refused_connections
        );
        assert!(session.usage().sent_bytes > before.sent_bytes);
        assert_eq!(session.usage().completed_fetches, 1);
        assert_eq!(session.deadline(), reservation.deadline);
        destination.verify_complete(f.binding.manifest()).unwrap();
    }
}
