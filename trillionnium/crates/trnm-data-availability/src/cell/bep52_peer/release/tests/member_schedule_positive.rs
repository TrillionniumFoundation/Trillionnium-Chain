//! Normal boundary checks: explicit loopback sources and valid committed data.

use super::*;
use crate::cell::{
    CellBep52ReleaseMemberScheduleV1, CellBep52ReleaseScheduledMemberV1,
    CellBep52ReleaseSourceSessionV1, CellBep52SourceWorkLimitsV1, CellBep52SourceWorkUsageV1,
    CellBep52StorageParallelismV1, CellBep52StorageRequestWindowV1, MAX_CHUNK_BYTES,
};
use std::path::PathBuf;

fn shared_chunk_fixture() -> (
    tempfile::TempDir,
    CellStoreV1,
    CellReleaseSnapshotV1,
    [CellDigestV1; 2],
) {
    let (directory, store, snapshot) = fixture();
    let original = snapshot.version().model().closure();
    let mut files = original.files().to_vec();
    let mut manifests = snapshot.version().manifests().to_vec();
    let mut ids = [[0; 32]; 2];
    let common = vec![7u8; 16384];
    for (index, tail) in [vec![61u8; 17], vec![62u8; 19]].iter().enumerate() {
        let mut bytes = common.clone();
        bytes.extend_from_slice(tail);
        let chunks = vec![
            CellChunkV1 {
                size: common.len() as u32,
                sha256: Sha256::digest(&common).into(),
            },
            CellChunkV1 {
                size: tail.len() as u32,
                sha256: Sha256::digest(tail).into(),
            },
        ];
        let manifest = CellManifestV1::new(
            original.release().context().clone(),
            bytes.len() as u64,
            Sha256::digest(&bytes).into(),
            16384,
            chunks,
        )
        .unwrap();
        store.put_chunk(&manifest.chunks()[0], &common).unwrap();
        store.put_chunk(&manifest.chunks()[1], tail).unwrap();
        store
            .put_manifest(manifest.id(), &manifest.encode())
            .unwrap();
        ids[index] = manifest.id();
        let file_index = files.len() as u16;
        files[0].dependencies.push(file_index);
        files.push(CellClosureFileV1 {
            path: format!("z-shared-{index}.cfg"),
            role: CellFileRoleV1::Configuration,
            manifest: manifest.id(),
            payload_sha256: manifest.payload_sha256(),
            payload_bytes: manifest.size(),
            dependencies: vec![],
        });
        manifests.push(manifest);
    }
    let closure = CellReleaseClosureV1::new(
        original.release().context().clone(),
        original.selected_generation(),
        original.loader_profile(),
        original.roots().to_vec(),
        files,
    )
    .unwrap();
    let root = CellModelReleaseRootV1::new(closure, snapshot.version().model().lineage().to_vec())
        .unwrap();
    let contract =
        CellTensorContractV1::new(root.id(), snapshot.tensors().contract().files().to_vec())
            .unwrap();
    let tensors = CellTensorModelManifestV1::new(root.clone(), contract).unwrap();
    manifests.sort_by_key(CellManifestV1::id);
    let version =
        CellVersionManifestV1::new(root, snapshot.version().environment().clone(), manifests)
            .unwrap();
    let extended = CellReleaseSnapshotV1::new(
        version,
        tensors,
        snapshot.composition_file(),
        snapshot.composition_profile(),
    )
    .unwrap();
    (directory, store, extended, ids)
}

fn member_policy() -> CellBep52StorageParallelismV1 {
    CellBep52StorageParallelismV1::new(1, CellBep52StorageRequestWindowV1::new(8).unwrap()).unwrap()
}

fn schedule() -> CellBep52ReleaseMemberScheduleV1 {
    CellBep52ReleaseMemberScheduleV1::new(2, 2, 4 << 20).unwrap()
}

#[test]
fn shared_chunk_members_reuse_verified_bytes_after_prior_completion() {
    let (directory, source, snapshot, ids) = shared_chunk_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let pin = plan.commitment();
    let indices: Vec<_> = plan
        .bindings()
        .iter()
        .enumerate()
        .filter(|(_, binding)| ids.contains(&binding.manifest_id()))
        .map(|(index, _)| index)
        .collect();
    assert_eq!(indices.len(), 2);
    let destination =
        CellStoreV1::open(&directory.path().join("shared-chunk.sqlite"), config()).unwrap();
    // Only the unrelated original members are already cached. Both selected
    // configuration members and their shared chunk are initially absent.
    for binding in plan
        .bindings()
        .iter()
        .filter(|b| !ids.contains(&b.manifest_id()))
    {
        for chunk in binding.manifest().chunks() {
            let bytes = source.chunk(chunk.sha256).unwrap().unwrap();
            destination.put_chunk(chunk, &bytes).unwrap();
        }
        destination
            .put_manifest(binding.manifest_id(), &binding.manifest().encode())
            .unwrap();
    }
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 4);
    let listeners: Vec<_> = (0..2)
        .map(|_| {
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            listener.set_nonblocking(true).unwrap();
            listener
        })
        .collect();
    let endpoints: Vec<_> = listeners
        .iter()
        .map(|l| [l.local_addr().unwrap()])
        .collect();
    assert_ne!(endpoints[0], endpoints[1]);
    let workers: Vec<_> = listeners
        .into_iter()
        .enumerate()
        .map(|(position, listener)| {
            spawn_source(SourceInput {
                path: directory.path().join("cache.sqlite"),
                snapshot: snapshot.clone(),
                plan: plan.clone(),
                indices: vec![indices[position]],
                listener,
                deadline,
                startup_delay: Duration::ZERO,
            })
        })
        .collect();
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let mut receiver = CellBep52ReleaseSessionV2::new(
        [195; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 2, 1),
    )
    .unwrap();
    let selections: Vec<_> = indices
        .iter()
        .enumerate()
        .map(|(position, index)| CellBep52ReleaseScheduledMemberV1 {
            index: *index,
            peers: CellBep52ReleaseParallelPeersV1 {
                endpoints: &endpoints[position],
                local_peer_id: [b'R'; 20],
                policy: member_policy(),
            },
        })
        .collect();
    let acquired = receiver.fetch_members_scheduled(
        &destination,
        pin,
        &expected.version,
        &selections,
        schedule(),
    );
    let joined: Vec<_> = workers.into_iter().map(|worker| worker.join()).collect();
    let sources: Vec<_> = joined
        .into_iter()
        .map(|value| value.unwrap().unwrap())
        .collect();
    let report = acquired.unwrap();
    assert_eq!(report.completion_order, indices);
    assert_eq!(report.peak_active_members, 1);
    assert_eq!(report.peak_reserved_peers, 1);
    assert_eq!(report.peak_active_peers, 1);
    assert_eq!(report.members[0].report.fetch.cached_chunks, 0);
    assert_eq!(report.members[0].report.fetch.downloaded_chunks, 2);
    assert_eq!(report.members[1].report.fetch.cached_chunks, 1);
    assert_eq!(report.members[1].report.fetch.downloaded_chunks, 1);
    let selected_bytes: u64 = indices
        .iter()
        .map(|i| plan.bindings()[*i].manifest().size())
        .sum();
    let downloaded: u64 = report
        .members
        .iter()
        .map(|m| m.report.fetch.downloaded_bytes)
        .sum();
    assert_eq!(downloaded, selected_bytes - 16384);
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 7);
    assert_eq!(receiver.usage().completed_fetches, 2);
    assert_eq!(receiver.usage().connection_attempts, 2);
    assert_eq!(
        receiver.usage().received_bytes,
        sources
            .iter()
            .map(|source| source.0.sent_bytes)
            .sum::<u64>()
    );
    assert_eq!(
        receiver.usage().sent_bytes,
        sources
            .iter()
            .map(|source| source.0.received_bytes)
            .sum::<u64>()
    );
    assert!(sources.iter().all(|source| !source.1.cpu_clock_fault
        && !source.1.refusal_latched
        && source.1.cpu_time_ns < 10_000_000_000));
    let complete = receiver
        .verify_complete(&destination, pin, &expected.version)
        .unwrap();
    assert_eq!(complete.commitment, snapshot.version().commitment());
    assert_eq!(complete.manifests, 6);
    assert_eq!(complete.chunks, 8);
    println!(
        "TRNM_MEMBER_SCHEDULE_NORMAL={}",
        serde_json::json!({
            "case":"shared_chunk", "status":"PASS_NORMAL_COMPONENT_ONLY",
            "different_endpoints":true, "peak_active_members":1,
            "cached_shared_chunks":1, "downloaded_bytes":downloaded,
            "complete_version_readback":true, "production":false,
        })
    );
}

struct SourceInput {
    path: PathBuf,
    snapshot: CellReleaseSnapshotV1,
    plan: CellBep52ReleasePlanV2,
    indices: Vec<usize>,
    listener: TcpListener,
    deadline: Instant,
    startup_delay: Duration,
}

fn spawn_source(
    input: SourceInput,
) -> thread::JoinHandle<CellResultV1<(CellBep52PeerUsageV1, CellBep52SourceWorkUsageV1)>> {
    thread::spawn(move || {
        let store = CellStoreV1::open_read_only(&input.path)?;
        let (model, environment) = owners(&input.snapshot);
        let expected = owner_expected(&input.snapshot, &model, &environment);
        let pin = input.plan.commitment();
        let owner = CellBep52ReleaseSessionV2::new(
            [192; 32],
            &input.plan,
            pin,
            &expected.version,
            limits(&input.plan, input.deadline, input.indices.len() as u64, 1),
        )?;
        let chunks: u64 = input
            .indices
            .iter()
            .map(|i| input.plan.bindings()[*i].manifest().chunks().len() as u64)
            .sum();
        let loads = 4 * chunks;
        let reads = loads * 2 * u64::from(MAX_CHUNK_BYTES);
        let mut source = CellBep52ReleaseSourceSessionV1::new(
            owner,
            CellBep52SourceWorkLimitsV1 {
                max_chunk_loads: loads,
                max_reserved_read_bytes: reads,
                max_reserved_chunk_hash_bytes: 2 * reads,
                max_cpu_time: Duration::from_secs(10),
            },
        )?;
        // Ordinary finite producer startup; no timeout or malformed traffic.
        thread::sleep(input.startup_delay);
        for index in &input.indices {
            let stream = accept_until(&input.listener, input.deadline)?;
            source.serve_member(&store, *index, pin, &expected.version, stream, [b'S'; 20])?;
        }
        assert_eq!(source.deadline(), input.deadline);
        Ok((source.usage().clone(), source.source_usage().clone()))
    })
}

#[test]
fn cache_complete_and_empty_batches_finish_once_without_new_transport() {
    let (_directory, store, snapshot) = nine_member_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&store, &snapshot, deadline);
    let pin = plan.commitment();
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let mut receiver = CellBep52ReleaseSessionV2::new(
        [193; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 1, 1),
    )
    .unwrap();
    let cancelled = receiver.cancellation_handle();
    let selections: Vec<_> = (0..plan.bindings().len())
        .map(|index| CellBep52ReleaseScheduledMemberV1 {
            index,
            peers: CellBep52ReleaseParallelPeersV1 {
                endpoints: &[],
                local_peer_id: [b'R'; 20],
                policy: member_policy(),
            },
        })
        .collect();
    for repetition in 1..=2 {
        let report = receiver
            .fetch_members_scheduled(&store, pin, &expected.version, &selections, schedule())
            .unwrap();
        assert_eq!(report.members.len(), 9);
        assert_eq!(report.completion_order, (0..9).collect::<Vec<_>>());
        assert_eq!(report.peak_active_members, 0);
        assert_eq!(report.peak_reserved_peers, 0);
        assert_eq!(report.peak_active_peers, 0);
        assert_eq!(report.peak_staged_payload_bytes, 0);
        assert_eq!(report.idle_polls, 0);
        assert!(report
            .members
            .iter()
            .all(|m| m.report.fetch.downloaded_bytes == 0 && m.report.fetch.cached_chunks == 1));
        assert_eq!(receiver.usage().completed_fetches, 9 * repetition);
        assert_eq!(receiver.usage().connection_attempts, 0);
        assert_eq!(receiver.usage().received_bytes, 0);
        assert_eq!(receiver.usage().sent_bytes, 0);
        let before = receiver.usage().clone();
        let empty = receiver
            .fetch_members_scheduled(&store, pin, &expected.version, &[], schedule())
            .unwrap();
        assert!(empty.members.is_empty() && empty.completion_order.is_empty());
        assert_eq!(receiver.usage(), &before);
    }
    assert_eq!(receiver.deadline(), deadline);
    assert_eq!(receiver.operation_id(), [193; 32]);
    assert!(Arc::ptr_eq(&cancelled, &receiver.cancellation_handle()));
    let complete = receiver
        .verify_complete(&store, pin, &expected.version)
        .unwrap();
    assert_eq!(complete.commitment, snapshot.version().commitment());
    assert_eq!(complete.manifests, 9);
    println!(
        "TRNM_MEMBER_SCHEDULE_NORMAL={}",
        serde_json::json!({
            "case":"cache_and_empty", "status":"PASS_NORMAL_COMPONENT_ONLY",
            "completed_fetches":18, "connections":0, "same_owner":true,
            "complete_version_readback":true, "production":false,
        })
    );
}

#[test]
fn shared_endpoint_serializes_and_idle_work_reaches_permanent_completion() {
    let (directory, store, snapshot) = nine_member_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&store, &snapshot, deadline);
    let pin = plan.commitment();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let endpoints = [listener.local_addr().unwrap()];
    let worker = spawn_source(SourceInput {
        path: directory.path().join("cache.sqlite"),
        snapshot: snapshot.clone(),
        plan: plan.clone(),
        indices: (0..9).collect(),
        listener,
        deadline,
        startup_delay: Duration::from_millis(250),
    });
    let destination =
        CellStoreV1::open(&directory.path().join("shared-endpoint.sqlite"), config()).unwrap();
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let mut receiver = CellBep52ReleaseSessionV2::new(
        [194; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 9, 1),
    )
    .unwrap();
    let selections: Vec<_> = (0..9)
        .map(|index| CellBep52ReleaseScheduledMemberV1 {
            index,
            peers: CellBep52ReleaseParallelPeersV1 {
                endpoints: &endpoints,
                local_peer_id: [b'R'; 20],
                policy: member_policy(),
            },
        })
        .collect();
    let acquired = receiver.fetch_members_scheduled(
        &destination,
        pin,
        &expected.version,
        &selections,
        schedule(),
    );
    // Join the finite producer before asserting the consumer result.
    let (source_usage, source_work) = worker.join().unwrap().unwrap();
    let report = acquired.unwrap();
    assert_eq!(report.completion_order, (0..9).collect::<Vec<_>>());
    assert_eq!(report.peak_active_members, 1);
    assert_eq!(report.peak_reserved_peers, 1);
    assert_eq!(report.peak_active_peers, 1);
    assert!(report.peak_staged_payload_bytes <= 4 << 20);
    assert!(
        report.idle_polls > 0,
        "normal startup did not exercise idle polling"
    );
    assert_eq!(
        report
            .members
            .iter()
            .map(|m| m.report.fetch.downloaded_bytes)
            .sum::<u64>(),
        plan.payload_bytes()
    );
    assert_eq!(receiver.usage().completed_fetches, 9);
    assert_eq!(receiver.usage().connection_attempts, 9);
    assert_eq!(receiver.usage().received_bytes, source_usage.sent_bytes);
    assert_eq!(receiver.usage().sent_bytes, source_usage.received_bytes);
    assert_eq!(receiver.deadline(), deadline);
    assert!(!source_work.refusal_latched && !source_work.cpu_clock_fault);
    assert!(source_work.cpu_time_ns < 10_000_000_000);
    let complete = receiver
        .verify_complete(&destination, pin, &expected.version)
        .unwrap();
    assert_eq!(complete.commitment, snapshot.version().commitment());
    println!(
        "TRNM_MEMBER_SCHEDULE_NORMAL={}",
        serde_json::json!({
            "case":"shared_endpoint_and_idle", "status":"PASS_NORMAL_COMPONENT_ONLY",
            "idle_polls":report.idle_polls, "completed_fetches":9,
            "peak_active_members":1, "connections":9, "wire_bytes_match":true,
            "complete_version_readback":true, "production":false,
        })
    );
}
