//! Use only the existing TCX1 recipe, CAS and release loader. The source
//! model fits in one chunk. A changed weight chunk must cross the wire in
//! full, even if some individual tensor elements happen to be unchanged.
use super::*;

fn member(snapshot: &CellReleaseSnapshotV1, index: usize) -> &CellManifestV1 {
    let v = snapshot.version();
    let id = v.model().closure().files()[index].manifest;
    v.manifests().iter().find(|m| m.id() == id).unwrap()
}

fn transfer(
    store: &CellStoreV1,
    base: &CellManifestV1,
    target: &CellManifestV1,
    peers: &[SocketAddr],
    path: &Path,
) -> (usize, CellFetchReportV1) {
    let original = CellChunkDeltaV1::between(base, target).unwrap();
    let recipe = original.encode();
    let delta = CellChunkDeltaV1::decode(&recipe).unwrap();
    let expected = (original.id(), base.id(), target.id());
    let mut peer = limits();
    peer.parallelism = 1;
    peer.max_connections = 1;
    peer.max_response_bytes = target.size() + 9;
    let limits = CellReleaseFetchLimitsV1 {
        peer,
        release: CellReleaseLimitsV1 {
            max_payload_bytes: base.size() + target.size(),
            max_chunks: 2,
            deadline: deadline(),
        },
    };
    let (plan, got) = fetch_delta_to_file(store, &delta, expected, peers, limits, path).unwrap();
    let shared = base.payload_sha256() == target.payload_sha256();
    assert_eq!(plan.reused_chunks, u64::from(shared));
    assert_eq!(plan.new_chunks, u64::from(!shared));
    assert_eq!(plan.reused_bytes + plan.new_bytes, target.size());
    assert_eq!(got.manifest_id, target.id());
    assert_eq!(got.payload_sha256, target.payload_sha256());
    assert_eq!(got.rejected_responses, 0);
    assert_eq!(
        got.supplying_peers,
        peers.iter().copied().collect::<BTreeSet<_>>()
    );
    let miss = usize::from(!peers.is_empty());
    assert_eq!(got.cached_chunks, 1 - miss);
    assert_eq!(got.downloaded_chunks, miss);
    assert_eq!(got.downloaded_bytes, target.size() * miss as u64);
    assert_eq!(
        got.received_response_bytes,
        (target.size() + 9) * miss as u64
    );
    store.verify_complete(base).unwrap();
    store.verify_complete(target).unwrap();
    let data = fs::read(path).unwrap();
    assert_eq!(data.len() as u64, target.size());
    assert_eq!(digest(&data), hex::encode(target.payload_sha256()));
    fs::remove_file(path).unwrap();
    (recipe.len(), got)
}

pub(super) fn stage(
    root: &Path,
    store: &CellStoreV1,
    first: &CellReleaseSnapshotV1,
) -> CellReleaseSnapshotV1 {
    let producer = tempfile::tempdir().unwrap();
    let origin = producer.path().join("source.sqlite");
    let encoded = {
        let source = cache(&origin);
        make_release(producer.path(), &source, Some(first)).encode()
    };
    let next = CellReleaseSnapshotV1::decode_pinned(
        &encoded,
        hex::decode(TYPED[1]).unwrap().try_into().unwrap(),
    )
    .unwrap();
    assert_eq!(hex::encode(first.commitment()), TYPED[0]);
    let environment = first.version().environment().id();
    assert_eq!(next.version().environment().id(), environment);
    for i in 0..2 {
        let old = member(first, i);
        let new = member(&next, i);
        assert_ne!(old.id(), new.id());
        assert_eq!(old.chunks().len(), 1);
        assert_eq!(new.chunks().len(), 1);
        assert!(store.manifest(new.id()).unwrap().is_none());
        assert_eq!(
            store.chunk(new.chunks()[0].sha256).unwrap().is_some(),
            i == 1
        );
    }
    let output = root.join("materialized");
    let (rules, hit) = transfer(store, member(first, 1), member(&next, 1), &[], &output);
    assert_eq!(hit.connection_attempts, 0);
    assert_eq!(member(&next, 1).size(), RULES.len() as u64);
    let listener = listen();
    let addr = address(&listener);
    let weights = member(&next, 0);
    let stop = AtomicBool::new(false);
    let (recipe, got) = thread::scope(|scope| {
        let cap = CellServeLimitsV1 {
            request_timeout: Duration::from_secs(2),
            overall_timeout: Duration::from_secs(10),
            max_workers: 1,
            max_connections: 1,
            max_response_bytes: weights.size() + 9,
        };
        let stopped = &stop;
        let server = scope.spawn(move || serve_cells_bounded(&listener, &origin, stopped, cap));
        let guard = Stop(&stop);
        let result = transfer(store, member(first, 0), weights, &[addr], &output);
        drop(guard);
        let served = server.join().unwrap().unwrap();
        assert_eq!(served.accepted_connections, 1);
        assert_eq!(served.completed_requests, 1);
        assert_eq!(served.sent_response_bytes, result.1.received_response_bytes);
        result
    });
    assert_eq!(got.connection_attempts, 1);
    producer.close().unwrap();
    // TCX1 still describes one changed chunk. Actual download is zero on
    // this pass because the consumer now has that exact CAS chunk.
    let mut cached = 0;
    for i in 0..2 {
        let (_, again) = transfer(store, member(first, i), member(&next, i), &[], &output);
        assert_eq!(again.connection_attempts, 0);
        cached += again.cached_chunks;
    }
    assert_eq!(cached, 2);
    let usage = store.cache_usage().unwrap();
    assert_eq!((usage.chunk_rows, usage.manifest_rows), (4, 5));
    println!(
        "TCX1_BYTES {}",
        json!({"connections": got.connection_attempts, "downloaded":got.downloaded_bytes,
            "response_bytes":got.received_response_bytes, "recipe_bytes":rules+recipe,
            "reused_rules":RULES.len(), "cached_after_shutdown":cached,
            "preprovided_snapshot_bytes":encoded.len(), "wan":false, "production_activation":false})
    );
    next
}
