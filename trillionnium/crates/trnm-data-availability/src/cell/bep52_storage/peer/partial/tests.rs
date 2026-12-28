use super::*;
use crate::cell::{
    CellBep52PeerLimitsV1, CellCacheConfigV4, CellChunkV1, CellContextV1, CellManifestV1,
    MAX_CHUNK_BYTES,
};

fn fixture() -> (tempfile::TempDir, CellStoreV1, CellBep52StorageBindingV2) {
    let directory = tempfile::tempdir().unwrap();
    let store = CellStoreV1::open(
        &directory.path().join("partial.sqlite"),
        CellCacheConfigV4 {
            max_database_bytes: 16 << 20,
            max_logical_bytes: 8 << 20,
            max_chunk_rows: 16,
            max_manifest_rows: 8,
        },
    )
    .unwrap();
    let bytes: Vec<_> = (0..4 * 32768 + 251)
        .map(|index| ((index * 17 + index / 32768) % 251) as u8)
        .collect();
    let chunks = bytes
        .chunks(32768)
        .map(|bytes| CellChunkV1 {
            size: bytes.len() as u32,
            sha256: Sha256::digest(bytes).into(),
        })
        .collect();
    let manifest = CellManifestV1::new(
        CellContextV1 {
            family: "bep52-partial-source-v1-tests".into(),
            base: [1; 32],
            parent: [2; 32],
            tokenizer: [3; 32],
            layout: [4; 32],
            runtime: [5; 32],
        },
        bytes.len() as u64,
        Sha256::digest(&bytes).into(),
        32768,
        chunks,
    )
    .unwrap();
    let binding = CellBep52StorageBindingV2::from_pinned_reader(
        &manifest,
        manifest.id(),
        manifest.context(),
        &mut std::io::Cursor::new(&bytes),
        CellReleaseLimitsV1 {
            max_payload_bytes: manifest.size(),
            max_chunks: manifest.chunks().len() as u64,
            deadline: Instant::now() + Duration::from_secs(30),
        },
    )
    .unwrap();
    for index in [0, 2, 4] {
        store
            .put_chunk(
                &manifest.chunks()[index],
                &bytes[index * 32768..((index + 1) * 32768).min(bytes.len())],
            )
            .unwrap();
    }
    (directory, store, binding)
}

fn owners() -> (CellBep52PeerSessionV1, SourceWorkBudget) {
    let session = CellBep52PeerSessionV1::new(
        [71; 32],
        CellBep52PeerLimitsV1 {
            deadline: Instant::now() + Duration::from_secs(30),
            request_timeout: Duration::from_secs(5),
            max_connections: 2,
            max_received_bytes: 1 << 20,
            max_sent_bytes: 1 << 20,
            max_messages: 1024,
        },
    )
    .unwrap();
    let mut work = SourceWorkBudget::new(CellBep52SourceWorkLimitsV1 {
        max_chunk_loads: 16,
        max_reserved_read_bytes: 32 * u64::from(MAX_CHUNK_BYTES),
        max_reserved_chunk_hash_bytes: 128 * u64::from(MAX_CHUNK_BYTES),
        max_cpu_time: Duration::from_secs(5),
    })
    .unwrap();
    work.begin_cpu_scope().unwrap();
    (session, work)
}

#[test]
fn partial_source_checks_selected_complete_pieces_without_loading_absent_neighbors() {
    let (_directory, store, binding) = fixture();
    let (mut session, mut work) = owners();
    let limits = CellReleaseLimitsV1 {
        max_payload_bytes: binding.manifest().size(),
        max_chunks: binding.manifest().chunks().len() as u64,
        deadline: session.deadline(),
    };
    let seed = CellBep52StoragePartialSeedV1::prepare_metered(
        &store,
        &binding,
        &[0, 2, 4],
        limits,
        &mut session,
        &mut work,
    )
    .unwrap();
    assert_eq!(seed.pieces, [0, 2, 4]);
    assert_eq!(work.usage().chunk_loads, 3);
    assert_eq!(store.cache_usage().unwrap().chunk_rows, 3);
    for index in [1, 3] {
        assert!(store
            .chunk(binding.manifest().chunks()[index].sha256)
            .unwrap()
            .is_none());
    }
    let view = StorageSourceView {
        store: &store,
        binding: &binding,
        pieces: Some(&seed.pieces),
    };
    assert!((0..5).all(|index| view.has_piece(index) == index.is_multiple_of(2)));
    work.finish_cpu_scope().unwrap();
}

#[test]
fn partial_source_serves_pinned_piece_layer_but_refuses_unheld_leaf_hashes() {
    let (_directory, store, binding) = fixture();
    let (mut session, mut work) = owners();
    let limits = CellReleaseLimitsV1 {
        max_payload_bytes: binding.manifest().size(),
        max_chunks: binding.manifest().chunks().len() as u64,
        deadline: session.deadline(),
    };
    let seed = CellBep52StoragePartialSeedV1::prepare_metered(
        &store,
        &binding,
        &[0, 2, 4],
        limits,
        &mut session,
        &mut work,
    )
    .unwrap();
    let view = StorageSourceView {
        store: &store,
        binding: &binding,
        pieces: Some(&seed.pieces),
    };
    let request = |base: u32, index: u32, length: u32| {
        let mut bytes = vec![21];
        bytes.extend_from_slice(&binding.pieces_root());
        bytes.extend_from_slice(&base.to_be_bytes());
        bytes.extend_from_slice(&index.to_be_bytes());
        bytes.extend_from_slice(&length.to_be_bytes());
        bytes.extend_from_slice(&0_u32.to_be_bytes());
        bytes
    };
    let before = work.usage().chunk_loads;
    let mut local = None;
    let layer = view
        .hash_reply(
            &request(1, 0, 8),
            &mut local,
            session.deadline(),
            &mut Some(&mut work),
        )
        .unwrap();
    assert_eq!(layer[0], 22);
    assert_eq!(layer.len(), 49 + 8 * 32);
    let mut expected_layer = request(1, 0, 8);
    expected_layer[0] = 22;
    for root in &binding.levels[0] {
        expected_layer.extend_from_slice(root);
    }
    assert_eq!(layer, expected_layer);
    assert_eq!(work.usage().chunk_loads, before);
    let mut leaf_request = request(0, 0, 2);
    leaf_request[45..49].copy_from_slice(&2_u32.to_be_bytes());
    let leaf_reply = view
        .hash_reply(
            &leaf_request,
            &mut local,
            session.deadline(),
            &mut Some(&mut work),
        )
        .unwrap();
    let chunk = store
        .chunk(binding.manifest().chunks()[0].sha256)
        .unwrap()
        .unwrap();
    let levels = binding.checked_chunk_levels(0, &chunk, None).unwrap();
    let mut expected_leaf = leaf_request;
    expected_leaf[0] = 22;
    for hash in [
        &levels[0][0],
        &levels[0][1],
        &binding.levels[0][1],
        &binding.levels[1][1],
    ] {
        expected_leaf.extend_from_slice(hash);
    }
    assert_eq!(leaf_reply, expected_leaf);
    assert_eq!(work.usage().chunk_loads, before + 1);
    let absent = request(0, 2, 2);
    let refusal = view
        .hash_reply(
            &absent,
            &mut local,
            session.deadline(),
            &mut Some(&mut work),
        )
        .unwrap();
    assert_eq!(refusal[0], 23);
    assert_eq!(&refusal[1..], &absent[1..]);
    assert_eq!(work.usage().chunk_loads, before + 1);
    assert_eq!(local.as_ref().unwrap().index, 0);
    work.finish_cpu_scope().unwrap();
}

#[test]
fn partial_source_wire_advertises_only_verified_pieces_and_refuses_omissions() {
    let (directory, store, binding) = fixture();
    let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    let server_binding = binding.clone();
    let path = directory.path().join("partial.sqlite");
    let server = std::thread::spawn(move || {
        let store = CellStoreV1::open_read_only(&path).unwrap();
        let (mut session, mut work) = owners();
        let (stream, _) = listener.accept().unwrap();
        session.connection().unwrap();
        let seed = CellBep52StoragePartialSeedV1::prepare_metered(
            &store,
            &server_binding,
            &[0, 2, 4],
            CellReleaseLimitsV1 {
                max_payload_bytes: server_binding.manifest().size(),
                max_chunks: server_binding.manifest().chunks().len() as u64,
                deadline: session.deadline(),
            },
            &mut session,
            &mut work,
        )
        .unwrap();
        seed.serve_admitted_connection(stream, *b"-CV2001-seed-peer001", &mut session, &mut work)
            .unwrap();
        work.finish_cpu_scope().unwrap();
        (work.usage().clone(), session.usage().clone())
    });
    let (mut client, mut work) = owners();
    work.finish_cpu_scope().unwrap();
    client.connection().unwrap();
    let mut stream = TcpStream::connect(address).unwrap();
    let deadline = client.request_deadline().unwrap();
    client
        .write_all(
            &mut stream,
            &handshake(&binding, *b"-CV2001-read-peer001"),
            deadline,
        )
        .unwrap();
    receive_handshake(&mut stream, &binding, &mut client, deadline).unwrap();
    assert!(client
        .read_frame(&mut stream, deadline, false)
        .unwrap()
        .unwrap()
        .starts_with(&[20, 0]));
    assert_eq!(
        client
            .read_frame(&mut stream, deadline, false)
            .unwrap()
            .unwrap(),
        [5, 0xa8]
    );
    client.send_frame(&mut stream, &[2], deadline).unwrap();
    assert_eq!(
        client
            .read_frame(&mut stream, deadline, false)
            .unwrap()
            .unwrap(),
        [1]
    );
    let request = block_request(6, 1, 0, 16_384);
    client.send_frame(&mut stream, &request, deadline).unwrap();
    let mut rejected = request;
    rejected[0] = 16;
    assert_eq!(
        client
            .read_frame(&mut stream, deadline, false)
            .unwrap()
            .unwrap(),
        rejected
    );
    client
        .send_frame(&mut stream, &block_request(6, 0, 0, 16_384), deadline)
        .unwrap();
    let response = client
        .read_frame(&mut stream, deadline, false)
        .unwrap()
        .unwrap();
    assert_eq!(response[0], 7);
    assert_eq!(&response[1..9], &[0; 8]);
    let expected = store
        .chunk(binding.manifest().chunks()[0].sha256)
        .unwrap()
        .unwrap();
    assert_eq!(&response[9..], &expected[..16_384]);
    stream.shutdown(Shutdown::Write).unwrap();
    let (metered, network) = server.join().unwrap();
    assert_eq!(metered.chunk_loads, 4); // three prepare loads + one requested held piece
    assert_eq!(network.connection_attempts, 1);
    assert!(metered.cpu_time_ns > 0);
}

#[test]
fn partial_source_rejects_invalid_selection_and_charges_missing_selected_piece() {
    let (_directory, store, binding) = fixture();
    let (mut session, mut work) = owners();
    let limits = CellReleaseLimitsV1 {
        max_payload_bytes: binding.manifest().size(),
        max_chunks: binding.manifest().chunks().len() as u64,
        deadline: session.deadline(),
    };
    for pieces in [&[][..], &[0, 0], &[2, 0], &[5]] {
        assert!(CellBep52StoragePartialSeedV1::prepare_metered(
            &store,
            &binding,
            pieces,
            limits,
            &mut session,
            &mut work
        )
        .is_err());
        assert_eq!(work.usage().chunk_loads, 0);
    }
    assert!(CellBep52StoragePartialSeedV1::prepare_metered(
        &store,
        &binding,
        &[1],
        limits,
        &mut session,
        &mut work
    )
    .is_err());
    assert_eq!(work.usage().chunk_loads, 1);
    assert!(work.usage().reserved_read_bytes >= 32768);
    assert_eq!(store.cache_usage().unwrap().chunk_rows, 3);
    work.finish_cpu_scope().unwrap();
}
