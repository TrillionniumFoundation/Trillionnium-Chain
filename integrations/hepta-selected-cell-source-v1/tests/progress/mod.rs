//! Deterministic public-protocol interposition. It forwards real BEP52 traffic
//! from the real seed, observes a committed receiver chunk, publishes a real
//! successor CURRENT, then releases the remaining payload. No production hook.
use super::{common::*, fixture};
use std::{
    io::{self, Read, Write},
    net::{Shutdown, TcpListener, TcpStream},
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;
use trnm_hepta_selected_cell_source_v1::*;

fn timed(stream: &TcpStream) {
    stream
        .set_read_timeout(Some(Duration::from_secs(5)))
        .unwrap();
    stream
        .set_write_timeout(Some(Duration::from_secs(5)))
        .unwrap();
}

#[test]
fn real_head_change_after_receiver_chunk_commit_withholds_success_and_keeps_all_charges() {
    let cells = Cells::new(true, 0);
    let (mut hepta, published) = fixture(&cells);
    let mut owner = cells.owner([18; 32], 64, 2);
    hepta.admit(&mut owner, &published).unwrap();
    let index = cells
        .plan
        .transport()
        .bindings()
        .iter()
        .position(|b| b.manifest().size() == 32768)
        .unwrap();
    let manifest = cells.plan.transport().bindings()[index].manifest().clone();
    assert_eq!(manifest.chunks().len(), 2);
    let destination = cells.empty_cache("progress.sqlite");
    let destination_path = cells.directory.path().join("progress.sqlite");
    let source_path = cells.directory.path().join("source.sqlite");
    let seed_listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let seed_address = seed_listener.local_addr().unwrap();
    let proxy_listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let proxy_address = proxy_listener.local_addr().unwrap();
    let transport_plan = cells.plan.transport().clone();
    let model = cells.model.clone();
    let environment = cells.environment.clone();
    let limits = cells.limits(2).release;
    let deadline = cells.deadline;
    let server = thread::spawn(move || -> CellResultV1<CellBep52PeerUsageV1> {
        let store = CellStoreV1::open_read_only(&source_path)?;
        let expected = CellVersionLoaderContextV1 {
            commitment: transport_plan.version().commitment(),
            model: &model,
            environment: &environment,
        };
        let pin = transport_plan.commitment();
        let mut seed =
            CellBep52ReleaseSessionV2::new([201; 32], &transport_plan, pin, &expected, limits)?;
        seed.serve_member(
            &store,
            index,
            pin,
            &expected,
            accept(&seed_listener, deadline)?,
            *b"-HS0001-seed-0000001",
        )?;
        Ok(seed.usage().clone())
    });
    let old_head = published.head.witness.head_digest;
    let selected_id = published.manifest.artifact_id.clone();
    let interposition = thread::spawn(move || {
        let mut client = accept(&proxy_listener, deadline).unwrap();
        timed(&client);
        let mut seed = TcpStream::connect_timeout(&seed_address, Duration::from_secs(5)).unwrap();
        timed(&seed);
        let mut handshake = [0; 68];
        client.read_exact(&mut handshake).unwrap();
        seed.write_all(&handshake).unwrap();
        seed.read_exact(&mut handshake).unwrap();
        client.write_all(&handshake).unwrap();
        let done = Arc::new(AtomicBool::new(false));
        let upstream_done = Arc::clone(&done);
        let mut requests = client.try_clone().unwrap();
        let mut source = seed.try_clone().unwrap();
        requests
            .set_read_timeout(Some(Duration::from_millis(100)))
            .unwrap();
        let upstream = thread::spawn(move || -> io::Result<u64> {
            let mut count = 0;
            let mut bytes = [0; 4096];
            while !upstream_done.load(Ordering::Acquire) {
                match requests.read(&mut bytes) {
                    Ok(0) => break,
                    Ok(n) => {
                        count += n as u64;
                        assert!(count < 1 << 20);
                        source.write_all(&bytes[..n])?;
                    }
                    Err(e)
                        if matches!(
                            e.kind(),
                            io::ErrorKind::WouldBlock | io::ErrorKind::TimedOut
                        ) =>
                    {
                        assert!(Instant::now() < deadline);
                    }
                    Err(e) => return Err(e),
                }
            }
            // TcpStream clones share the connection. Dropping this clone alone
            // would not forward receiver EOF while the response clone is live.
            source.shutdown(Shutdown::Write)?;
            Ok(count)
        });
        let receiver = CellStoreV1::open_read_only(&destination_path).unwrap();
        let mut progress_bytes = 0;
        let mut frames = 0;
        let mut forwarded = 0;
        let mut changed_head = None;
        loop {
            let mut prefix = [0; 4];
            match seed.read_exact(&mut prefix) {
                Ok(()) => (),
                Err(e) if e.kind() == io::ErrorKind::UnexpectedEof => break,
                Err(e) => panic!("real seed response: {e}"),
            }
            frames += 1;
            assert!(frames <= 256);
            assert!(Instant::now() < deadline);
            let length = u32::from_be_bytes(prefix) as usize;
            assert!(length <= 65536);
            let mut body = vec![0; length];
            seed.read_exact(&mut body).unwrap();
            client.write_all(&prefix).unwrap();
            client.write_all(&body).unwrap();
            forwarded += 4 + length;
            assert!(forwarded <= 2 << 20);
            if body.first() == Some(&7) && changed_head.is_none() {
                assert!(body.len() >= 9);
                let piece_index = u32::from_be_bytes(body[1..5].try_into().unwrap()) as usize;
                let chunk = &manifest.chunks()[piece_index];
                let progress_deadline = Instant::now() + Duration::from_secs(3);
                loop {
                    if let Some(actual) = receiver.chunk(chunk.sha256).unwrap() {
                        assert_eq!(actual.len(), 16384);
                        progress_bytes = actual.len() as u64;
                        break;
                    }
                    assert!(
                        Instant::now() < progress_deadline,
                        "receiver must commit a real first chunk before publication"
                    );
                    thread::sleep(Duration::from_millis(1));
                }
                // At least one entire second payload chunk remains withheld in
                // this proxy. No successful member result can have returned.
                assert_eq!(
                    receiver
                        .chunk(manifest.chunks()[1 - piece_index].sha256)
                        .unwrap(),
                    None
                );
                let next = hepta.publish(
                    "head-after-real-receiver-progress",
                    b"real successor artifact",
                );
                let current = hepta.owner.current_registry_view(now()).unwrap();
                assert_eq!(current.receipt().head_digest, next.head.witness.head_digest);
                assert!(current.registry().is_eligible(&selected_id));
                changed_head = Some(next.head.witness.head_digest);
            }
        }
        done.store(true, Ordering::Release);
        let request_bytes = upstream.join().unwrap().unwrap();
        assert!(request_bytes > 0);
        (hepta, progress_bytes, changed_head.unwrap(), forwarded)
    });
    let result = owner.fetch_member_parallel(&destination, index, peers(&[proxy_address]));
    let (_hepta, progress, next_head, forwarded) = interposition.join().unwrap();
    let seed_usage = server.join().unwrap().unwrap();
    let error = result.expect_err("post-CURRENT must withhold the actual completed member");
    assert!(
        matches!(
            error,
            SelectedCellSourceErrorV1::Source {
                stage: "strict original CURRENT",
                ..
            }
        ),
        "{error}"
    );
    assert_eq!(progress, 16384);
    assert_ne!(next_head, old_head);
    assert!(forwarded > 32768);
    assert_eq!(seed_usage.connection_attempts, 1);
    assert!(seed_usage.sent_bytes > 32768);
    let used = owner.transport_usage().unwrap();
    assert_eq!(used.connection_attempts, 1);
    assert_eq!(used.completed_fetches, 1);
    assert!(used.received_bytes > 32768);
    let members = owner.member_usage().unwrap();
    assert_eq!(members.attempts, 1);
    assert_eq!(members.completed, 1);
    assert_eq!(members.reserved_scan_bytes, 2 * 32768);
    assert_eq!(owner.source_usage().returned_members, 0);
    assert_eq!(owner.source_usage().current_queries, 5);
    assert!(owner.is_closed());
    owner
        .cancellation_handle()
        .unwrap()
        .store(false, Ordering::Release);
    let before = owner.source_usage();
    assert!(matches!(
        owner.verify_complete(&destination),
        Err(SelectedCellSourceErrorV1::Closed)
    ));
    assert_eq!(owner.source_usage(), before);
    assert_eq!(owner.member_usage().unwrap(), members);
}
