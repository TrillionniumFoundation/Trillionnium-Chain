//! Real TCP and cache controls for the explicit single-member TCV2 path.
//! These fixtures claim byte integrity, not a full-model execution result.

use super::*;
use crate::cell::{
    version::tests::owner, CellBep52PeerUsageV1, CellClosureFileV1, CellContentReadSessionV2,
    CellFileRoleV1, CellModelReleaseRootV1, CellReleaseClosureV1, CellVersionContentV2,
    CellVersionLoaderContextV1, CellVersionManifestV1,
};
use std::sync::{atomic::AtomicUsize, Arc};

struct StrongFixture {
    transport: Fixture,
    store: CellStoreV1,
    content: CellVersionContentV2,
}

fn strong_fixture(chunk_bytes: u32, duplicate: bool) -> StrongFixture {
    let directory = tempfile::tempdir().unwrap();
    let cache = directory.path().join("strong-source.sqlite");
    let store = CellStoreV1::open(&cache, config()).unwrap();
    let mut manifests = Vec::new();
    let mut file = |ctx: CellContextV1, path: &str, bytes: &[u8], role: CellFileRoleV1| {
        let input = directory.path().join(path);
        fs::write(&input, bytes).unwrap();
        let manifest = store.pack_file(&input, ctx, chunk_bytes).unwrap();
        let entry = CellClosureFileV1 {
            path: path.into(),
            role,
            manifest: manifest.id(),
            payload_sha256: manifest.payload_sha256(),
            payload_bytes: manifest.size(),
            dependencies: vec![],
        };
        manifests.push(manifest);
        entry
    };
    let environment_context = context();
    let environment_file = file(
        environment_context.clone(),
        "runtime.bin",
        b"declared-test-runtime",
        CellFileRoleV1::Configuration,
    );
    let environment = CellReleaseClosureV1::new(
        environment_context,
        1,
        [6; 32],
        vec![0],
        vec![environment_file],
    )
    .unwrap();
    let model_context = CellContextV1 {
        runtime: environment.id(),
        ..context()
    };
    let original: Vec<u8> = (0..chunk_bytes as usize)
        .map(|i| ((i * 17 + i / 16384) % 251) as u8)
        .collect();
    let bytes = if duplicate {
        [original.as_slice(), original.as_slice()].concat()
    } else {
        [original.as_slice(), &[93; 251]].concat()
    };
    let model_file = file(
        model_context.clone(),
        "base.bin",
        &bytes,
        CellFileRoleV1::Base,
    );
    let member = model_file.manifest;
    let closure =
        CellReleaseClosureV1::new(model_context, 2, [7; 32], vec![0], vec![model_file]).unwrap();
    let model_root = CellModelReleaseRootV1::new(closure, vec![]).unwrap();
    manifests.sort_by_key(CellManifestV1::id);
    let version = CellVersionManifestV1::new(model_root, environment, manifests).unwrap();
    let (mut model, mut environment) = (
        owner(version.model().closure(), CellFileRoleV1::Base),
        owner(version.environment(), CellFileRoleV1::Configuration),
    );
    model.max_payload_bytes = 16 << 20;
    environment.max_payload_bytes = 16 << 20;
    let expected = CellVersionLoaderContextV1 {
        commitment: version.commitment(),
        model: &model,
        environment: &environment,
    };
    let deadline = limits().deadline;
    let mut scan = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            max_payload_bytes: 32 << 20,
            max_chunks: 128,
            deadline,
        },
        1,
    )
    .unwrap();
    let content =
        CellVersionContentV2::capture_cached(&version, &store, &expected, &mut scan).unwrap();
    let manifest = version
        .manifests()
        .iter()
        .find(|m| m.id() == member)
        .unwrap();
    let binding = CellBep52StorageBindingV2::from_pinned_store(
        manifest,
        member,
        manifest.context(),
        &store,
        CellReleaseLimitsV1 {
            max_payload_bytes: manifest.size(),
            max_chunks: manifest.chunks().len() as u64,
            deadline,
        },
    )
    .unwrap();
    StrongFixture {
        transport: Fixture {
            directory,
            cache,
            bytes,
            binding,
        },
        store,
        content,
    }
}

fn content_pin(content: &CellVersionContentV2) -> PinnedCellVersionContentV2<'_> {
    let mut model = owner(content.version().model().closure(), CellFileRoleV1::Base);
    let mut environment = owner(
        content.version().environment(),
        CellFileRoleV1::Configuration,
    );
    model.max_payload_bytes = 16 << 20;
    environment.max_payload_bytes = 16 << 20;
    content
        .pin_for_owner(
            &CellVersionLoaderContextV1 {
                commitment: content.version().commitment(),
                model: &model,
                environment: &environment,
            },
            content.commitment(),
        )
        .unwrap()
}

// Retain every original TCM1 byte and locator while independently pinning a
// different strong digest. This reaches actual byte checks after metadata
// admission; it does not pretend to construct a SHA-256 collision.
fn changed_digest(f: &StrongFixture, chunk: Option<usize>) -> CellVersionContentV2 {
    let mut wire = f.content.encode();
    let metadata = u32::from_be_bytes(wire[4..8].try_into().unwrap()) as usize;
    let mut offset = 8 + metadata + 2;
    for file in f.content.contents() {
        if file.manifest() == f.transport.binding.manifest_id() {
            let at = offset + 32 + chunk.map_or(0, |index| 64 + 4 + index * 64);
            wire[at] ^= 1;
            return CellVersionContentV2::decode(&wire).unwrap();
        }
        offset += 32 + 64 + 4 + file.chunks_sha512().len() * 64;
    }
    panic!("fixture member absent from complete content");
}

fn policy() -> CellBep52StorageParallelismV1 {
    CellBep52StorageParallelismV1::new(2, CellBep52StorageRequestWindowV1::new(8).unwrap()).unwrap()
}

fn fetch(
    store: &CellStoreV1,
    binding: &CellBep52StorageBindingV2,
    content: &PinnedCellVersionContentV2<'_>,
    peers: &[SocketAddr],
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<CellBep52StorageParallelFetchReportV1> {
    fetch_cell_bep52_storage_parallel_with_content_v2(
        store,
        binding,
        content,
        peers,
        *b"-CV2001-read-peer001",
        policy(),
        session,
    )
}

fn copy_chunks(f: &StrongFixture, store: &CellStoreV1) {
    for chunk in f.transport.binding.manifest().chunks() {
        store
            .put_chunk(chunk, &f.store.chunk(chunk.sha256).unwrap().unwrap())
            .unwrap();
    }
}

#[test]
fn checked_storage_witness_preserves_strong_digest_and_exact_manifest_checks() {
    let f = strong_fixture(65_536, false);
    let pinned = content_pin(&f.content);
    let bytes = &f.transport.bytes[..65_536];
    let checked = f
        .transport
        .binding
        .checked_storage_bytes_until(0, bytes, limits().deadline)
        .unwrap();
    pinned.verify_checked_storage_chunk(&checked).unwrap();
    let changed = changed_digest(&f, Some(0));
    let changed_pin = content_pin(&changed);
    changed_pin.verify_manifest(checked.manifest()).unwrap();
    assert!(matches!(
        changed_pin.verify_checked_storage_chunk(&checked),
        Err(CellErrorV1::Invalid("content SHA512 chunk"))
    ));
    let foreign = fixture(65_787, 65_536);
    let foreign_checked = foreign
        .binding
        .checked_storage_bytes_until(0, &foreign.bytes[..65_536], limits().deadline)
        .unwrap();
    assert!(matches!(
        pinned.verify_checked_storage_chunk(&foreign_checked),
        Err(CellErrorV1::Invalid("content undeclared file"))
    ));
}

#[test]
fn checked_storage_witness_cannot_replace_final_actual_cache_readback() {
    let f = strong_fixture(65_536, false);
    let pinned = content_pin(&f.content);
    let path = f.transport.directory.path().join("final-readback.sqlite");
    let destination = CellStoreV1::open(&path, config()).unwrap();
    copy_chunks(&f, &destination);
    let mut session = CellBep52PeerSessionV1::new([204; 32], limits()).unwrap();
    let original_deadline = session.deadline();
    let (missing, report) = prepare_fetch_pinned(
        &destination,
        &f.transport.binding,
        Some(&pinned),
        &[],
        &mut session,
    )
    .unwrap();
    assert!(missing.is_empty());
    assert_eq!(report.cached_chunks, 2);
    verify_complete_pinned(
        &destination,
        &f.transport.binding,
        Some(&pinned),
        &mut session,
    )
    .unwrap();
    let chunk = &f.transport.binding.manifest().chunks()[0];
    let earlier_bytes = destination.chunk(chunk.sha256).unwrap().unwrap();
    let checked = f
        .transport
        .binding
        .checked_storage_bytes_until(0, &earlier_bytes, original_deadline)
        .unwrap();
    pinned.verify_checked_storage_chunk(&checked).unwrap();
    let mut corrupt = earlier_bytes.clone();
    corrupt[0] ^= 1;
    let connection = rusqlite::Connection::open(&path).unwrap();
    assert_eq!(
        connection
            .execute(
                "UPDATE cell_chunks_v1 SET bytes=?1 WHERE hash=?2",
                rusqlite::params![corrupt, chunk.sha256.as_slice()],
            )
            .unwrap(),
        1
    );
    // The earlier immutable borrow is still valid. It must never authorize a
    // later SQL read; the production final scan must observe the corrupt row.
    pinned.verify_checked_storage_chunk(&checked).unwrap();
    let before = session.usage().clone();
    assert!(matches!(
        verify_complete_pinned(
            &destination,
            &f.transport.binding,
            Some(&pinned),
            &mut session,
        ),
        Err(CellErrorV1::Unavailable)
    ));
    assert_eq!(session.usage(), &before);
    assert_eq!(session.usage().completed_fetches, 0);
    assert_eq!(session.deadline(), original_deadline);
    destination.put_chunk(chunk, &earlier_bytes).unwrap();
    verify_complete_pinned(
        &destination,
        &f.transport.binding,
        Some(&pinned),
        &mut session,
    )
    .unwrap();
}

#[test]
fn parallel_strong_content_cold_and_cached_4mib_member_retains_the_original_owner() {
    let f = strong_fixture(MAX_CHUNK_BYTES, false);
    let pinned = content_pin(&f.content);
    let destination = CellStoreV1::open(
        &f.transport.directory.path().join("receiver.sqlite"),
        config(),
    )
    .unwrap();
    let observed = Arc::new(AtomicUsize::new(0));
    let mut addresses = Vec::new();
    let mut workers = Vec::new();
    for _ in 0..2 {
        let observed = observed.clone();
        let (address, worker) = window::scripted_peer(
            &f.transport,
            limits(),
            move |stream, server, binding, payload| {
                let first = window::request(stream, server)?;
                let rendezvous_deadline = server.request_deadline()?;
                observed.fetch_add(1, Ordering::SeqCst);
                // No payload is released until both admitted suppliers have
                // received a real request. A broken scheduler fails within the
                // original request/owner deadline, never an unbounded barrier.
                while observed.load(Ordering::SeqCst) < 2 {
                    check_deadline(rendezvous_deadline)?;
                    thread::sleep(Duration::from_millis(1));
                }
                window::send(stream, server, &window::piece(&first, binding, payload))?;
                loop {
                    let deadline = server.request_deadline()?;
                    let Some(body) = server.read_frame(stream, deadline, true)? else {
                        break;
                    };
                    require(body.first() == Some(&6), "strong-content fixture request")?;
                    window::send(stream, server, &window::piece(&body, binding, payload))?;
                }
                Ok(())
            },
        );
        addresses.push(address);
        workers.push(worker);
    }
    let mut session = CellBep52PeerSessionV1::new([191; 32], limits()).unwrap();
    let original_deadline = session.deadline();
    let result = fetch(
        &destination,
        &f.transport.binding,
        &pinned,
        &addresses,
        &mut session,
    );
    for worker in workers {
        worker.join().unwrap().unwrap();
    }
    assert_eq!(observed.load(Ordering::SeqCst), 2);
    let report = result.unwrap();
    assert_eq!(report.fetch.downloaded_chunks, 2);
    assert_eq!(report.fetch.downloaded_bytes, MAX_CHUNK_BYTES as u64 + 251);
    assert_eq!(report.peak_active_peers, 2);
    assert_eq!(
        report.fetch.supplying_peers,
        addresses.into_iter().collect()
    );
    assert_eq!(session.usage().completed_fetches, 1);
    assert_eq!(session.usage().connection_attempts, 2);
    let mut complete = Sha512::new();
    complete.update(b"TRNM/Cell/PayloadContent/v2\0");
    complete.update(f.transport.binding.manifest().size().to_be_bytes());
    for (index, chunk) in f.transport.binding.manifest().chunks().iter().enumerate() {
        let bytes = destination.chunk(chunk.sha256).unwrap().unwrap();
        assert_eq!(bytes, f.store.chunk(chunk.sha256).unwrap().unwrap());
        pinned
            .verify_chunk(f.transport.binding.manifest_id(), index, &bytes)
            .unwrap();
        complete.update(bytes);
    }
    assert_eq!(
        <[u8; 64]>::from(complete.finalize()),
        pinned
            .payload_sha512(f.transport.binding.manifest_id())
            .unwrap()
    );
    let before = session.usage().clone();
    let cached = fetch(
        &destination,
        &f.transport.binding,
        &pinned,
        &[],
        &mut session,
    )
    .unwrap();
    assert_eq!(cached.fetch.cached_chunks, 2);
    assert_eq!(cached.fetch.downloaded_bytes, 0);
    assert_eq!(session.usage().sent_bytes, before.sent_bytes);
    assert_eq!(session.usage().received_bytes, before.received_bytes);
    assert_eq!(
        session.usage().connection_attempts,
        before.connection_attempts
    );
    assert_eq!(session.usage().completed_fetches, 2);
    assert_eq!(session.deadline(), original_deadline);
}

#[test]
fn parallel_strong_foreign_manifest_refuses_before_socket_or_cas() {
    let f = strong_fixture(65_536, false);
    let foreign = fixture(65_787, 65_536);
    let pinned = content_pin(&f.content);
    let destination = CellStoreV1::open(
        &f.transport.directory.path().join("foreign.sqlite"),
        config(),
    )
    .unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let before = destination.cache_usage().unwrap();
    let mut session = CellBep52PeerSessionV1::new([192; 32], limits()).unwrap();
    assert!(fetch(
        &destination,
        &foreign.binding,
        &pinned,
        &[listener.local_addr().unwrap()],
        &mut session
    )
    .is_err());
    assert_eq!(
        listener.accept().unwrap_err().kind(),
        std::io::ErrorKind::WouldBlock
    );
    assert_eq!(session.usage(), &CellBep52PeerUsageV1::default());
    assert_eq!(destination.cache_usage().unwrap(), before);
}

#[test]
fn parallel_strong_wire_chunk_mismatch_never_publishes_or_refunds() {
    let f = strong_fixture(65_536, false);
    let changed = changed_digest(&f, Some(0));
    let pinned = content_pin(&changed);
    let destination = CellStoreV1::open(
        &f.transport.directory.path().join("wire-chunk.sqlite"),
        config(),
    )
    .unwrap();
    let (address, worker) = start_seed(&f.transport.cache, &f.transport.binding, limits());
    let mut session = CellBep52PeerSessionV1::new([193; 32], limits()).unwrap();
    let original_deadline = session.deadline();
    assert!(fetch(
        &destination,
        &f.transport.binding,
        &pinned,
        &[address],
        &mut session
    )
    .is_err());
    worker.join().unwrap().unwrap();
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
    assert_eq!(destination.cache_usage().unwrap().manifest_rows, 1);
    assert_eq!(session.usage().connection_attempts, 1);
    assert_eq!(session.usage().refused_connections, 1);
    assert_eq!(session.usage().completed_fetches, 0);
    assert!(session.usage().received_bytes >= 65_536);
    assert!(session.refusals()[0].1.contains("content SHA512 chunk"));
    let spent = session.usage().clone();
    assert!(fetch(
        &destination,
        &f.transport.binding,
        &pinned,
        &[address],
        &mut session
    )
    .is_err());
    assert_eq!(session.usage(), &spent);
    assert_eq!(session.deadline(), original_deadline);
}

#[test]
fn parallel_strong_cached_chunk_mismatch_is_not_a_cache_hit_bypass() {
    let f = strong_fixture(65_536, false);
    let changed = changed_digest(&f, Some(0));
    let pinned = content_pin(&changed);
    let destination = CellStoreV1::open(
        &f.transport.directory.path().join("cached-chunk.sqlite"),
        config(),
    )
    .unwrap();
    copy_chunks(&f, &destination);
    let before = destination.cache_usage().unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let mut session = CellBep52PeerSessionV1::new([194; 32], limits()).unwrap();
    assert!(matches!(
        fetch(
            &destination,
            &f.transport.binding,
            &pinned,
            &[listener.local_addr().unwrap()],
            &mut session
        ),
        Err(CellErrorV1::Invalid("content SHA512 chunk"))
    ));
    assert_eq!(destination.cache_usage().unwrap(), before);
    assert_eq!(session.usage(), &CellBep52PeerUsageV1::default());
    assert_eq!(
        listener.accept().unwrap_err().kind(),
        std::io::ErrorKind::WouldBlock
    );
}

#[test]
fn parallel_strong_complete_payload_mismatch_never_records_network_completion() {
    let f = strong_fixture(65_536, false);
    let changed = changed_digest(&f, None);
    let pinned = content_pin(&changed);
    let destination = CellStoreV1::open(
        &f.transport.directory.path().join("wire-payload.sqlite"),
        config(),
    )
    .unwrap();
    let (address, worker) = start_seed(&f.transport.cache, &f.transport.binding, limits());
    let mut session = CellBep52PeerSessionV1::new([195; 32], limits()).unwrap();
    assert!(matches!(
        fetch(
            &destination,
            &f.transport.binding,
            &pinned,
            &[address],
            &mut session
        ),
        Err(CellErrorV1::Invalid(
            "BEP52 storage complete strong payload digest"
        ))
    ));
    worker.join().unwrap().unwrap();
    // Each chunk is valid under its strong pin and may remain for a retry.
    // It is the complete ordered-payload assertion that must never succeed.
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 2);
    assert_eq!(session.usage().completed_fetches, 0);
    assert_eq!(session.usage().connection_attempts, 1);
    assert!(session.usage().received_bytes > f.transport.binding.manifest().size());
    let spent = session.usage().clone();
    assert!(fetch(
        &destination,
        &f.transport.binding,
        &pinned,
        &[],
        &mut session
    )
    .is_err());
    assert_eq!(session.usage(), &spent);
}

#[test]
fn parallel_strong_complete_payload_mismatch_never_records_cached_completion() {
    let f = strong_fixture(65_536, false);
    let changed = changed_digest(&f, None);
    let pinned = content_pin(&changed);
    let destination = CellStoreV1::open(
        &f.transport.directory.path().join("cached-payload.sqlite"),
        config(),
    )
    .unwrap();
    copy_chunks(&f, &destination);
    let mut session = CellBep52PeerSessionV1::new([196; 32], limits()).unwrap();
    assert!(matches!(
        fetch(
            &destination,
            &f.transport.binding,
            &pinned,
            &[],
            &mut session
        ),
        Err(CellErrorV1::Invalid(
            "BEP52 storage complete strong payload digest"
        ))
    ));
    assert_eq!(session.usage(), &CellBep52PeerUsageV1::default());
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 2);
}

#[test]
fn parallel_strong_duplicate_locator_still_checks_each_ordered_chunk_reference() {
    let f = strong_fixture(65_536, true);
    assert_eq!(
        f.transport.binding.manifest().chunks()[0],
        f.transport.binding.manifest().chunks()[1]
    );
    let changed = changed_digest(&f, Some(1));
    let pinned = content_pin(&changed);
    let destination = CellStoreV1::open(
        &f.transport.directory.path().join("repeated-locator.sqlite"),
        config(),
    )
    .unwrap();
    let (address, worker) = start_seed(&f.transport.cache, &f.transport.binding, limits());
    let mut session = CellBep52PeerSessionV1::new([197; 32], limits()).unwrap();
    assert!(matches!(
        fetch(
            &destination,
            &f.transport.binding,
            &pinned,
            &[address],
            &mut session
        ),
        Err(CellErrorV1::Invalid("content SHA512 chunk"))
    ));
    worker.join().unwrap().unwrap();
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 1);
    assert_eq!(session.usage().completed_fetches, 0);
    assert_eq!(session.usage().connection_attempts, 1);
    assert!(session.usage().received_bytes >= 65_536);
    assert!(session.usage().received_bytes < f.transport.binding.manifest().size());
}

#[test]
fn parallel_strong_failure_cannot_replenish_connection_allowance() {
    let f = strong_fixture(65_536, false);
    let changed = changed_digest(&f, Some(0));
    let bad_pin = content_pin(&changed);
    let valid_pin = content_pin(&f.content);
    let destination = CellStoreV1::open(
        &f.transport.directory.path().join("spent-owner.sqlite"),
        config(),
    )
    .unwrap();
    let (address, worker) = start_seed(&f.transport.cache, &f.transport.binding, limits());
    let mut reservation = limits();
    reservation.max_connections = 1;
    let mut session = CellBep52PeerSessionV1::new([198; 32], reservation).unwrap();
    assert!(fetch(
        &destination,
        &f.transport.binding,
        &bad_pin,
        &[address],
        &mut session
    )
    .is_err());
    worker.join().unwrap().unwrap();
    let unused = TcpListener::bind("127.0.0.1:0").unwrap();
    unused.set_nonblocking(true).unwrap();
    let spent = session.usage().clone();
    assert!(fetch(
        &destination,
        &f.transport.binding,
        &valid_pin,
        &[unused.local_addr().unwrap()],
        &mut session
    )
    .is_err());
    assert_eq!(session.usage(), &spent);
    assert_eq!(session.deadline(), reservation.deadline);
    assert_eq!(
        unused.accept().unwrap_err().kind(),
        std::io::ErrorKind::WouldBlock
    );
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
}

#[test]
fn parallel_strong_cancellation_is_latched_before_cache_and_cannot_resume() {
    let f = strong_fixture(65_536, false);
    let pinned = content_pin(&f.content);
    let destination = CellStoreV1::open(
        &f.transport.directory.path().join("cancelled.sqlite"),
        config(),
    )
    .unwrap();
    let mut session = CellBep52PeerSessionV1::new([199; 32], limits()).unwrap();
    let cancellation = session.cancellation_handle();
    cancellation.store(true, Ordering::Release);
    let before = destination.cache_usage().unwrap();
    assert!(fetch(
        &destination,
        &f.transport.binding,
        &pinned,
        &[],
        &mut session
    )
    .is_err());
    cancellation.store(false, Ordering::Release);
    assert!(fetch(
        &destination,
        &f.transport.binding,
        &pinned,
        &[],
        &mut session
    )
    .is_err());
    assert_eq!(destination.cache_usage().unwrap(), before);
    assert_eq!(session.usage(), &CellBep52PeerUsageV1::default());
}

#[test]
fn parallel_strong_mid_chunk_cancellation_retains_wire_cost_and_discards_private_bytes() {
    let f = strong_fixture(65_536, false);
    let pinned = content_pin(&f.content);
    let destination = CellStoreV1::open(
        &f.transport
            .directory
            .path()
            .join("mid-chunk-cancelled.sqlite"),
        config(),
    )
    .unwrap();
    let mut session = CellBep52PeerSessionV1::new([203; 32], limits()).unwrap();
    let original_deadline = session.deadline();
    let cancellation = session.cancellation_handle();
    let trigger = cancellation.clone();
    let continued = Arc::new(AtomicUsize::new(0));
    let observed = continued.clone();
    let (address, worker) = window::scripted_peer(
        &f.transport,
        limits(),
        move |stream, server, binding, payload| {
            let first = window::request(stream, server)?;
            require(
                parse_block_request(&first)? == (0, 0, 16_384),
                "first real strong block",
            )?;
            window::send(stream, server, &window::piece(&first, binding, payload))?;
            // A one-request window cannot issue this until the first actual
            // payload response was read and accepted. No sleep races a flag
            // against bytes still waiting unread in the client's socket.
            let second = window::request(stream, server)?;
            require(
                parse_block_request(&second)? == (0, 16_384, 16_384),
                "mid-chunk strong continuation",
            )?;
            observed.fetch_add(1, Ordering::SeqCst);
            trigger.store(true, Ordering::Release);
            window::drain_closed(stream, server);
            Ok(())
        },
    );
    let single =
        CellBep52StorageParallelismV1::new(1, CellBep52StorageRequestWindowV1::new(1).unwrap())
            .unwrap();
    let result = fetch_cell_bep52_storage_parallel_with_content_v2(
        &destination,
        &f.transport.binding,
        &pinned,
        &[address],
        *b"-CV2001-read-peer001",
        single,
        &mut session,
    );
    worker.join().unwrap().unwrap();
    assert!(result.is_err());
    assert_eq!(continued.load(Ordering::SeqCst), 1);
    assert_eq!(session.usage().connection_attempts, 1);
    assert!(session.usage().received_bytes > 16_384);
    assert!(session.usage().sent_bytes > 68);
    assert_eq!(session.usage().completed_fetches, 0);
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
    assert_eq!(session.deadline(), original_deadline);
    let spent = session.usage().clone();
    cancellation.store(false, Ordering::Release);
    assert!(fetch(
        &destination,
        &f.transport.binding,
        &pinned,
        &[],
        &mut session
    )
    .is_err());
    assert_eq!(session.usage(), &spent);
}

#[test]
fn parallel_strong_expired_original_deadline_refuses_even_complete_cached_bytes() {
    let f = strong_fixture(65_536, false);
    let pinned = content_pin(&f.content);
    let destination = CellStoreV1::open(
        &f.transport.directory.path().join("expired.sqlite"),
        config(),
    )
    .unwrap();
    copy_chunks(&f, &destination);
    let mut reservation = limits();
    reservation.deadline = Instant::now() + Duration::from_millis(20);
    let mut session = CellBep52PeerSessionV1::new([200; 32], reservation).unwrap();
    thread::sleep(Duration::from_millis(30));
    let before = destination.cache_usage().unwrap();
    assert!(fetch(
        &destination,
        &f.transport.binding,
        &pinned,
        &[],
        &mut session
    )
    .is_err());
    assert_eq!(session.deadline(), reservation.deadline);
    assert_eq!(session.usage(), &CellBep52PeerUsageV1::default());
    assert_eq!(destination.cache_usage().unwrap(), before);
}

#[test]
fn legacy_parallel_keeps_its_original_contract_after_strong_path_refusal() {
    let f = strong_fixture(65_536, false);
    let changed = changed_digest(&f, None);
    let pinned = content_pin(&changed);
    let destination = CellStoreV1::open(
        &f.transport.directory.path().join("legacy.sqlite"),
        config(),
    )
    .unwrap();
    copy_chunks(&f, &destination);
    let mut strong = CellBep52PeerSessionV1::new([201; 32], limits()).unwrap();
    assert!(fetch(
        &destination,
        &f.transport.binding,
        &pinned,
        &[],
        &mut strong
    )
    .is_err());
    assert_eq!(strong.usage().completed_fetches, 0);
    let mut legacy = CellBep52PeerSessionV1::new([202; 32], limits()).unwrap();
    let report = fetch_cell_bep52_storage_parallel_v1(
        &destination,
        &f.transport.binding,
        &[],
        *b"-CV2001-read-peer001",
        policy(),
        &mut legacy,
    )
    .unwrap();
    assert_eq!(report.fetch.cached_chunks, 2);
    assert_eq!(legacy.usage().completed_fetches, 1);
    assert_eq!(legacy.usage().connection_attempts, 0);
}
