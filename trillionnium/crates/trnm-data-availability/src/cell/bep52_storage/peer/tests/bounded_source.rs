use super::*;
use crate::cell::{CellBep52SourceWorkLimitsV1, CellBep52StorageRosterSourceSessionV1};
use std::io::Write;

fn work_limits(loads: u64) -> CellBep52SourceWorkLimitsV1 {
    CellBep52SourceWorkLimitsV1 {
        max_chunk_loads: loads,
        max_reserved_read_bytes: loads * 2 * u64::from(MAX_CHUNK_BYTES),
        max_reserved_chunk_hash_bytes: loads * 8 * u64::from(MAX_CHUNK_BYTES),
        max_cpu_time: Duration::from_secs(5),
    }
}

fn accept_source(listener: &TcpListener, deadline: Instant) -> TcpStream {
    loop {
        match listener.accept() {
            Ok((stream, _)) => return stream,
            Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                check_deadline(deadline).unwrap();
                thread::sleep(Duration::from_millis(1));
            }
            Err(error) => panic!("{error}"),
        }
    }
}

fn malformed_pair(deadline: Instant) -> (TcpStream, TcpStream) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let mut client = TcpStream::connect_timeout(
        &listener.local_addr().unwrap(),
        deadline
            .saturating_duration_since(Instant::now())
            .min(Duration::from_secs(5)),
    )
    .unwrap();
    client.write_all(&[0; 68]).unwrap();
    client.shutdown(Shutdown::Write).unwrap();
    (client, accept_source(&listener, deadline))
}

#[test]
fn bounded_source_keeps_cross_member_work_and_wire_charges_after_exhaustion() {
    let f = fixture(32_768, 32_768);
    let source = CellStoreV1::open(&f.cache, config()).unwrap();
    let input = f.directory.path().join("second-member.bin");
    fs::write(&input, vec![93; 32_768]).unwrap();
    let manifest = source.pack_file(&input, context(), 32_768).unwrap();
    fs::remove_file(input).unwrap();
    let reservation = limits();
    let second = CellBep52StorageBindingV2::from_pinned_store(
        &manifest,
        manifest.id(),
        &context(),
        &source,
        read_limits(&f.binding, reservation.deadline),
    )
    .unwrap();
    let bindings = vec![f.binding.clone(), second];
    assert_ne!(bindings[0].manifest_id(), bindings[1].manifest_id());
    let listeners: Vec<_> = (0..3)
        .map(|_| {
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            listener.set_nonblocking(true).unwrap();
            listener
        })
        .collect();
    let addresses: Vec<_> = listeners.iter().map(|l| l.local_addr().unwrap()).collect();
    let path = f.cache.clone();
    let server_bindings = bindings.clone();
    let worker = thread::spawn(move || {
        let source = CellStoreV1::open_read_only(&path).unwrap();
        let mut owner = CellBep52StorageRosterSourceSessionV1::new(
            [141; 32],
            &server_bindings,
            reservation,
            work_limits(3),
        )
        .unwrap();
        let mut observations = Vec::new();
        for (listener, index) in listeners.iter().zip([0, 1, 0]) {
            let result = owner.serve_member(
                &source,
                index,
                server_bindings[index].manifest_id(),
                accept_source(listener, reservation.deadline),
                *b"-CV2001-seed-peer001",
            );
            assert_eq!(owner.operation_id(), [141; 32]);
            assert_eq!(owner.deadline(), reservation.deadline);
            observations.push((
                result.err().map(|error| error.to_string()),
                owner.source_usage().clone(),
                owner.usage().clone(),
            ));
        }
        observations
    });
    let mut receiver = CellBep52PeerSessionV1::new([142; 32], reservation).unwrap();
    for (attempt, index) in [0, 1, 0].into_iter().enumerate() {
        // Each actual empty CAS requires a new TCP attempt, even on retry.
        let destination = CellStoreV1::open(
            &f.directory
                .path()
                .join(format!("bounded-receiver-{attempt}.sqlite")),
            config(),
        )
        .unwrap();
        let result = fetch_cell_bep52_storage_v2(
            &destination,
            &bindings[index],
            &[addresses[attempt]],
            *b"-CV2001-read-peer001",
            &mut receiver,
        );
        if attempt == 0 {
            assert_eq!(result.unwrap().downloaded_chunks, 1);
            destination
                .verify_complete(bindings[index].manifest())
                .unwrap();
            assert_eq!(
                destination
                    .chunk(bindings[index].manifest().chunks()[0].sha256)
                    .unwrap()
                    .unwrap(),
                f.bytes,
            );
        } else {
            assert!(result.is_err());
            assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
        }
    }
    let observed = worker.join().unwrap();
    assert!(observed[0].0.is_none());
    assert_eq!(observed[0].1.chunk_loads, 2);
    assert_eq!(observed[0].2.connection_attempts, 1);
    assert!(observed[1]
        .0
        .as_ref()
        .unwrap()
        .contains("source chunk-load budget"));
    assert_eq!(observed[1].1.chunk_loads, 3);
    assert_eq!(
        observed[1].1.reserved_read_bytes,
        6 * u64::from(MAX_CHUNK_BYTES)
    );
    assert!(observed[1].1.reserved_chunk_hash_bytes > observed[1].1.reserved_read_bytes);
    assert_eq!(observed[1].1.cpu_scopes, 2);
    assert!(observed[1].1.cpu_time_ns > 0);
    assert!(observed[1].1.refusal_latched);
    assert_eq!(observed[1].2.connection_attempts, 2);
    assert_eq!(observed[1].2.refused_connections, 1);
    assert!(observed[1].2.sent_bytes > observed[0].2.sent_bytes);
    assert!(observed[2]
        .0
        .as_ref()
        .unwrap()
        .contains("source work already refused"));
    assert_eq!(observed[2].1, observed[1].1);
    assert_eq!(observed[2].2, observed[1].2);
    assert_eq!(receiver.usage().connection_attempts, 3);
}

#[test]
fn bounded_source_keeps_failed_cas_and_bad_handshake_costs_before_latching() {
    let f = fixture(32_768, 32_768);
    let source = CellStoreV1::open_read_only(&f.cache).unwrap();
    let missing = CellStoreV1::open(&f.directory.path().join("missing.sqlite"), config()).unwrap();
    let bindings = [f.binding.clone()];
    let reservation = limits();
    let mut owner = CellBep52StorageRosterSourceSessionV1::new(
        [143; 32],
        &bindings,
        reservation,
        work_limits(2),
    )
    .unwrap();
    for attempt in 0..3 {
        let (_client, stream) = malformed_pair(reservation.deadline);
        let result = owner.serve_member(
            if attempt == 0 { &missing } else { &source },
            0,
            f.binding.manifest_id(),
            stream,
            *b"-CV2001-seed-peer001",
        );
        if attempt == 0 {
            assert!(matches!(result, Err(CellErrorV1::Unavailable)));
        } else {
            assert!(result.unwrap_err().to_string().contains(if attempt == 1 {
                "protocol handshake"
            } else {
                "source chunk-load budget"
            }));
        }
        assert_eq!(owner.usage().connection_attempts, attempt + 1);
        assert_eq!(owner.usage().refused_connections, attempt + 1);
        assert_eq!(owner.source_usage().chunk_loads, (attempt + 1).min(2));
        assert_eq!(owner.source_usage().refusal_latched, attempt == 2);
    }
    assert_eq!(
        owner.source_usage().reserved_read_bytes,
        4 * u64::from(MAX_CHUNK_BYTES)
    );
    assert_eq!(owner.source_usage().cpu_scopes, 3);
    assert_eq!(owner.usage().received_bytes, 68);
    assert_eq!(owner.usage().sent_bytes, 0);
    assert_eq!(owner.refusals().len(), 3);
    let work = owner.source_usage().clone();
    let wire = owner.usage().clone();
    let (_client, stream) = malformed_pair(reservation.deadline);
    assert!(owner
        .serve_member(
            &source,
            0,
            f.binding.manifest_id(),
            stream,
            *b"-CV2001-seed-peer001"
        )
        .unwrap_err()
        .to_string()
        .contains("source work already refused"));
    assert_eq!(owner.source_usage(), &work);
    assert_eq!(owner.usage(), &wire);
}

#[test]
fn bounded_source_cancellation_stays_latched_after_flag_clear_and_keeps_costs() {
    let f = fixture(32_768, 32_768);
    let source = CellStoreV1::open_read_only(&f.cache).unwrap();
    let bindings = [f.binding.clone()];
    let reservation = limits();
    let mut owner = CellBep52StorageRosterSourceSessionV1::new(
        [144; 32],
        &bindings,
        reservation,
        work_limits(4),
    )
    .unwrap();
    let (_client, stream) = malformed_pair(reservation.deadline);
    assert!(owner
        .serve_member(
            &source,
            0,
            f.binding.manifest_id(),
            stream,
            *b"-CV2001-seed-peer001"
        )
        .unwrap_err()
        .to_string()
        .contains("protocol handshake"));
    let wire = owner.usage().clone();
    let work = owner.source_usage().clone();
    assert_eq!(wire.connection_attempts, 1);
    assert_eq!(work.chunk_loads, 1);
    let cancel = owner.cancellation_handle();
    for flag in [true, false] {
        cancel.store(flag, Ordering::Release);
        let (_client, stream) = malformed_pair(reservation.deadline);
        assert!(owner
            .serve_member(
                &source,
                0,
                f.binding.manifest_id(),
                stream,
                *b"-CV2001-seed-peer001"
            )
            .unwrap_err()
            .to_string()
            .contains("operation cancelled"));
        assert_eq!(owner.usage(), &wire);
        assert_eq!(owner.source_usage().chunk_loads, work.chunk_loads);
        assert_eq!(
            owner.source_usage().reserved_read_bytes,
            work.reserved_read_bytes
        );
        assert_eq!(
            owner.source_usage().reserved_chunk_hash_bytes,
            work.reserved_chunk_hash_bytes
        );
        assert!(owner.source_usage().cpu_time_ns >= work.cpu_time_ns);
        assert!(!owner.source_usage().refusal_latched);
        assert_eq!(owner.deadline(), reservation.deadline);
    }
    assert_eq!(owner.source_usage().cpu_scopes, 3);
}

#[test]
fn bounded_source_roster_and_expected_member_refuse_before_cas_admission() {
    let f = fixture(32_768, 32_768);
    for (bindings, reason) in [
        (Vec::new(), "member roster"),
        (vec![f.binding.clone(); 9], "member roster"),
        (vec![f.binding.clone(); 2], "duplicate member"),
    ] {
        assert!(CellBep52StorageRosterSourceSessionV1::new(
            [145; 32],
            &bindings,
            limits(),
            work_limits(1)
        )
        .err()
        .unwrap()
        .to_string()
        .contains(reason));
    }
    let missing = CellStoreV1::open(&f.directory.path().join("empty.sqlite"), config()).unwrap();
    let bindings = [f.binding.clone()];
    let reservation = limits();
    let mut owner = CellBep52StorageRosterSourceSessionV1::new(
        [146; 32],
        &bindings,
        reservation,
        work_limits(1),
    )
    .unwrap();
    let mut wrong = f.binding.manifest_id();
    wrong[0] ^= 1;
    for (index, expected, reason) in [
        (1, f.binding.manifest_id(), "member index"),
        (0, wrong, "expected member"),
    ] {
        let (_client, stream) = malformed_pair(reservation.deadline);
        assert!(owner
            .serve_member(&missing, index, expected, stream, *b"-CV2001-seed-peer001")
            .unwrap_err()
            .to_string()
            .contains(reason));
        assert_eq!(owner.usage().connection_attempts, 0);
        assert_eq!(owner.usage().received_bytes, 0);
        assert_eq!(owner.source_usage().chunk_loads, 0);
        assert!(!owner.source_usage().refusal_latched);
    }
    // Correct selection reaches the real missing CAS and retains that load.
    let (_client, stream) = malformed_pair(reservation.deadline);
    assert!(matches!(
        owner.serve_member(
            &missing,
            0,
            f.binding.manifest_id(),
            stream,
            *b"-CV2001-seed-peer001"
        ),
        Err(CellErrorV1::Unavailable)
    ));
    assert_eq!(owner.usage().connection_attempts, 1);
    assert_eq!(owner.usage().refused_connections, 1);
    assert_eq!(owner.source_usage().chunk_loads, 1);
    assert_eq!(owner.source_usage().cpu_scopes, 3);
}
