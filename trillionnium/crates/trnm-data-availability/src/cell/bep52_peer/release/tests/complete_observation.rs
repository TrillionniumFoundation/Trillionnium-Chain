//! Finite opt-in normal complete-release observations; never WAN qualification.
//! Invoke the exact test with --ignored --nocapture --test-threads=1.
//! SQLite file lengths and stat blocks are snapshots, not physical write counters.
use super::*;
use crate::cell::{
    CellBep52ReleaseParallelPeersV1, CellBep52ReleaseSourceSessionV1, CellBep52SourceWorkLimitsV1,
    CellBep52StorageParallelismV1, CellBep52StorageRequestWindowV1, CellLoaderContextV1,
    MAX_CHUNK_BYTES,
};
use std::collections::BTreeMap;

fn complete_fixture() -> (tempfile::TempDir, CellStoreV1, CellReleaseSnapshotV1) {
    let (directory, store, snapshot) = fixture();
    let original = snapshot.version().model().closure();
    let mut files = original.files().to_vec();
    let mut manifests = snapshot.version().manifests().to_vec();
    for member in 0..5u32 {
        // 64 ordinary transport leaves plus a 251-byte tail, two storage chunks.
        let bytes: Vec<u8> = (0..1_048_827u32)
            .map(|p| ((p.wrapping_mul(31) ^ (p >> 9) ^ (member * 17)) & 255) as u8)
            .collect();
        let chunks: Vec<_> = bytes
            .chunks(1 << 20)
            .map(|bytes| CellChunkV1 {
                size: bytes.len() as u32,
                sha256: Sha256::digest(bytes).into(),
            })
            .collect();
        let manifest = CellManifestV1::new(
            original.release().context().clone(),
            bytes.len() as u64,
            Sha256::digest(&bytes).into(),
            1 << 20,
            chunks,
        )
        .unwrap();
        for (chunk, bytes) in manifest.chunks().iter().zip(bytes.chunks(1 << 20)) {
            store.put_chunk(chunk, bytes).unwrap();
        }
        store
            .put_manifest(manifest.id(), &manifest.encode())
            .unwrap();
        let index = files.len() as u16;
        files[0].dependencies.push(index);
        files.push(CellClosureFileV1 {
            path: format!("z-observation-{member}.bin"),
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
    let snapshot = CellReleaseSnapshotV1::new(
        version,
        tensors,
        snapshot.composition_file(),
        snapshot.composition_profile(),
    )
    .unwrap();
    assert_eq!(snapshot.version().manifests().len(), 9);
    (directory, store, snapshot)
}

fn complete_owners(snapshot: &CellReleaseSnapshotV1) -> (CellLoaderContextV1, CellLoaderContextV1) {
    let (mut model, environment) = owners(snapshot);
    // This new test workload remains inside unchanged public profile ceilings.
    model.max_payload_bytes = 8 << 20;
    model.max_chunks = 64;
    (model, environment)
}

fn complete_plan(
    store: &CellStoreV1,
    snapshot: &CellReleaseSnapshotV1,
    deadline: Instant,
) -> CellBep52ReleasePlanV2 {
    let bindings = snapshot
        .version()
        .manifests()
        .iter()
        .map(|manifest| {
            CellBep52StorageBindingV2::from_pinned_store(
                manifest,
                manifest.id(),
                manifest.context(),
                store,
                CellReleaseLimitsV1 {
                    max_payload_bytes: manifest.size(),
                    max_chunks: manifest.chunks().len() as u64,
                    deadline,
                },
            )
            .unwrap()
        })
        .collect();
    let (model, environment) = complete_owners(snapshot);
    let expected = owner_expected(snapshot, &model, &environment);
    CellBep52ReleasePlanV2::new(snapshot.version().clone(), &expected.version, bindings).unwrap()
}

fn compare_complete_cache(
    source: &CellStoreV1,
    destination: &CellStoreV1,
    plan: &CellBep52ReleasePlanV2,
) -> (u64, u64, u64) {
    let mut unique = BTreeMap::new();
    let mut logical = 0u64;
    let mut manifest_wire = 0u64;
    for manifest in plan.version().manifests() {
        assert_eq!(
            destination.manifest(manifest.id()).unwrap().unwrap(),
            *manifest
        );
        let wire_bytes = manifest.encode().len() as u64;
        manifest_wire += wire_bytes;
        logical += wire_bytes + 32;
        for chunk in manifest.chunks() {
            assert_eq!(
                destination.chunk(chunk.sha256).unwrap().unwrap(),
                source.chunk(chunk.sha256).unwrap().unwrap(),
                "complete actual byte comparison"
            );
            unique.insert(chunk.sha256, chunk.size as u64);
        }
    }
    let unique_bytes: u64 = unique.values().sum();
    logical += unique_bytes + 32 * unique.len() as u64;
    let actual = destination.cache_usage().unwrap();
    assert_eq!(actual.logical_bytes, logical);
    assert_eq!(actual.chunk_rows, unique.len() as u64);
    assert_eq!(
        actual.manifest_rows,
        plan.version().manifests().len() as u64
    );
    (unique_bytes, logical, manifest_wire)
}

fn cache_files_snapshot(path: &std::path::Path) -> (u64, u64, Vec<serde_json::Value>) {
    use std::os::unix::fs::MetadataExt;
    let mut apparent = 0u64;
    let mut allocated = 0u64;
    let mut files = Vec::new();
    for suffix in ["", "-wal", "-shm", "-journal"] {
        let name = format!("{}{suffix}", path.display());
        let metadata = match std::fs::metadata(&name) {
            Ok(value) => value,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => continue,
            Err(error) => panic!("cache file metadata: {error}"),
        };
        assert!(metadata.is_file());
        apparent += metadata.len();
        allocated += metadata.blocks() * 512;
        files.push(serde_json::json!({
            "suffix": suffix, "length_bytes": metadata.len(),
            "allocated_bytes": metadata.blocks() * 512,
        }));
    }
    assert!(!files.is_empty());
    (apparent, allocated, files)
}

/// Bind the manual observation to the actual checked-out source tree rather
/// than inheriting the historical research base from the donor branch. The
/// caller must set this tree id at compile time; a changed checkout or a dirty
/// worktree cannot acquire a current source observation by relabeling output.
fn observation_source_identity() -> (String, String) {
    let repo = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..");
    let git = |args: &[&str]| {
        let output = std::process::Command::new("git")
            .args(args)
            .current_dir(&repo)
            .output()
            .expect("manual observation requires Git");
        assert!(
            output.status.success(),
            "manual observation source identity: {}",
            String::from_utf8_lossy(&output.stderr),
        );
        String::from_utf8(output.stdout).unwrap().trim().to_owned()
    };
    assert!(
        git(&["status", "--porcelain=v1", "--untracked-files=all"]).is_empty(),
        "manual observation requires a clean exact source checkout",
    );
    let commit = git(&["rev-parse", "HEAD"]);
    let tree = git(&["rev-parse", "HEAD^{tree}"]);
    // Normal test builds may omit the manual observation's compile-time
    // tree. Only explicit execution requires it, and absence fails closed.
    let Some(declared) = option_env!("TRNM_BEP52_OBSERVATION_SOURCE_TREE") else {
        panic!("set TRNM_BEP52_OBSERVATION_SOURCE_TREE to the exact tree at compile time");
    };
    assert_eq!(
        tree, declared,
        "manual observation compiled source tree mismatch"
    );
    for identity in [&commit, &tree] {
        assert!(identity.len() == 40 && identity.bytes().all(|b| b.is_ascii_hexdigit()));
    }
    (commit, tree)
}

#[test]
#[ignore = "finite manual observation; no WAN or full-model qualification"]
#[cfg(target_os = "linux")]
fn complete_release_cold_warm_reopen_windows_observation() {
    let (source_commit, source_tree) = observation_source_identity();
    // Fixed finite matrix with rotated order; no significance or WAN claim.
    for repeat in 0..3usize {
        for offset in 0..3usize {
            let window = [1usize, 16, 64][(repeat + offset) % 3];
            let operation = 190 + (repeat * 3 + offset) as u8;
            let case_started = Instant::now();
            let fixture_started = Instant::now();
            let (directory, source, snapshot) = complete_fixture();
            let fixture_ns = fixture_started.elapsed().as_nanos();
            let deadline = Instant::now() + Duration::from_secs(30);
            let plan_started = Instant::now();
            let plan = complete_plan(&source, &snapshot, deadline);
            let plan_ns = plan_started.elapsed().as_nanos();
            let setup_started = Instant::now();
            let pin = plan.commitment();
            let mut reservation = limits(&plan, deadline, 9, 3);
            reservation.max_received_bytes = 16 << 20;
            reservation.max_sent_bytes = 16 << 20;
            let listeners: Vec<_> = (0..9)
                .map(|_| {
                    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
                    listener.set_nonblocking(true).unwrap();
                    listener
                })
                .collect();
            let addresses: Vec<_> = listeners.iter().map(|l| l.local_addr().unwrap()).collect();
            let server_plan = plan.clone();
            let server_snapshot = snapshot.clone();
            let source_path = directory.path().join("cache.sqlite");
            let worker = thread::spawn(move || -> CellResultV1<_> {
                let store = CellStoreV1::open_read_only(&source_path)?;
                let (model, environment) = complete_owners(&server_snapshot);
                let expected = owner_expected(&server_snapshot, &model, &environment);
                let release = CellBep52ReleaseSessionV2::new(
                    [operation; 32],
                    &server_plan,
                    pin,
                    &expected.version,
                    reservation,
                )?;
                let loads = 4 * server_plan.chunks();
                let reads = loads * 2 * u64::from(MAX_CHUNK_BYTES);
                let mut server = CellBep52ReleaseSourceSessionV1::new(
                    release,
                    CellBep52SourceWorkLimitsV1 {
                        max_chunk_loads: loads,
                        max_reserved_read_bytes: reads,
                        max_reserved_chunk_hash_bytes: 4 * reads,
                        max_cpu_time: Duration::from_secs(10),
                    },
                )?;
                for (index, listener) in listeners.iter().enumerate() {
                    let stream = accept_until(listener, deadline)?;
                    server.serve_member(
                        &store,
                        index,
                        pin,
                        &expected.version,
                        stream,
                        *b"-CV2001-seed-peer001",
                    )?;
                    assert_eq!(server.deadline(), deadline);
                    assert_eq!(server.operation_id(), [operation; 32]);
                }
                Ok((server.usage().clone(), server.source_usage().clone()))
            });
            let destination_path = directory.path().join("complete-observation.sqlite");
            let mut destination = CellStoreV1::open(&destination_path, config()).unwrap();
            assert_eq!(destination.cache_usage().unwrap().chunk_rows, 0);
            assert_eq!(destination.cache_usage().unwrap().manifest_rows, 0);
            let (model, environment) = complete_owners(&snapshot);
            let expected = owner_expected(&snapshot, &model, &environment);
            let mut receiver = CellBep52ReleaseSessionV2::new(
                [operation + 32; 32],
                &plan,
                pin,
                &expected.version,
                reservation,
            )
            .unwrap();
            let policy = CellBep52StorageParallelismV1::new(
                1,
                CellBep52StorageRequestWindowV1::new(window).unwrap(),
            )
            .unwrap();
            let setup_ns = setup_started.elapsed().as_nanos();
            let mut server_result = None;
            let mut worker = Some(worker);
            for (mode_index, mode) in ["cold-sqlite", "warm-live", "warm-reopened"]
                .into_iter()
                .enumerate()
            {
                let mode_started = Instant::now();
                let reopen_started = Instant::now();
                if mode_index == 2 {
                    drop(destination);
                    destination = CellStoreV1::open(&destination_path, config()).unwrap();
                }
                let reopen_ns = if mode_index == 2 {
                    reopen_started.elapsed().as_nanos()
                } else {
                    0
                };
                let before = receiver.usage().clone();
                let started = Instant::now();
                let mut downloaded = 0;
                let mut cached_chunks = 0;
                let mut peak_active = 0;
                let mut peak_staged = 0;
                for (index, address) in addresses.iter().enumerate() {
                    let endpoint = [*address];
                    let endpoints: &[SocketAddr] = if mode_index == 0 { &endpoint } else { &[] };
                    let report = receiver
                        .fetch_member_parallel(
                            &destination,
                            index,
                            pin,
                            &expected.version,
                            CellBep52ReleaseParallelPeersV1 {
                                endpoints,
                                local_peer_id: *b"-CV2001-read-peer001",
                                policy,
                            },
                        )
                        .unwrap();
                    downloaded += report.fetch.downloaded_bytes;
                    cached_chunks += report.fetch.cached_chunks;
                    peak_active = peak_active.max(report.peak_active_peers);
                    peak_staged = peak_staged.max(report.peak_staged_payload_bytes);
                    assert_eq!(receiver.deadline(), deadline);
                    assert_eq!(receiver.operation_id(), [operation + 32; 32]);
                }
                let fetch_ns = started.elapsed().as_nanos();
                let readback_started = Instant::now();
                let readback = receiver
                    .verify_complete(&destination, pin, &expected.version)
                    .unwrap();
                let readback_ns = readback_started.elapsed().as_nanos();
                assert_eq!(readback.commitment, snapshot.version().commitment());
                assert_eq!(readback.manifests, 9);
                assert_eq!(readback.payload_bytes, plan.payload_bytes());
                assert_eq!(readback.chunks, plan.chunks());
                let compare_started = Instant::now();
                let (unique_bytes, logical_bytes, manifest_wire_bytes) =
                    compare_complete_cache(&source, &destination, &plan);
                let independent_compare_ns = compare_started.elapsed().as_nanos();
                let mut source_join_wait_ns = 0;
                if mode_index == 0 {
                    assert_eq!(downloaded, unique_bytes);
                    assert_eq!(cached_chunks, 0);
                    let join_started = Instant::now();
                    server_result = Some(worker.take().unwrap().join().unwrap().unwrap());
                    source_join_wait_ns = join_started.elapsed().as_nanos();
                    let (wire, work) = server_result.as_ref().unwrap();
                    assert_eq!(receiver.usage().received_bytes, wire.sent_bytes);
                    assert_eq!(receiver.usage().sent_bytes, wire.received_bytes);
                    assert_eq!(wire.connection_attempts, 9);
                    assert_eq!(wire.refused_connections, 0);
                    assert_eq!(work.cpu_scopes, 9);
                    assert!(!work.cpu_clock_fault && !work.refusal_latched);
                } else {
                    assert_eq!(downloaded, 0);
                    assert_eq!(cached_chunks as u64, plan.chunks());
                    assert_eq!(receiver.usage().received_bytes, before.received_bytes);
                    assert_eq!(receiver.usage().sent_bytes, before.sent_bytes);
                    assert_eq!(
                        receiver.usage().connection_attempts,
                        before.connection_attempts
                    );
                }
                assert_eq!(receiver.usage().connection_attempts, 9);
                assert_eq!(
                    receiver.usage().completed_fetches,
                    9 * (mode_index as u64 + 1)
                );
                assert_eq!(receiver.readback_usage().attempts, mode_index as u64 + 1);
                assert_eq!(receiver.readback_usage().completed, mode_index as u64 + 1);
                assert_eq!(
                    receiver.readback_usage().reserved_bytes,
                    (mode_index as u64 + 1) * plan.payload_bytes()
                );
                let file_snapshot_started = Instant::now();
                let (file_length_bytes, file_allocated_bytes, cache_files) =
                    cache_files_snapshot(&destination_path);
                let file_snapshot_ns = file_snapshot_started.elapsed().as_nanos();
                let consumer_phase_ns = mode_started.elapsed().as_nanos();
                let case_cumulative_ns = case_started.elapsed().as_nanos();
                let work = &server_result.as_ref().unwrap().1;
                let mut observation = serde_json::json!({
                    "schema": "trnm-bep52-complete-release-observation-v2",
                    "base_commit": &source_commit,
                    "source_tree": &source_tree,
                    "historical_donor_base_commit": "c7d2fe849d0b37bc3ad95239efc2b9b5f7e1f685",
                    "repeat": repeat, "window": window, "mode": mode,
                    "operation": hex::encode(receiver.operation_id()), "release_plan": hex::encode(pin),
                    "version": hex::encode(snapshot.version().commitment()),
                    "members": readback.manifests, "chunks": readback.chunks,
                    "payload_bytes": readback.payload_bytes, "unique_chunk_bytes": unique_bytes,
                    "logical_cache_bytes": logical_bytes, "downloaded_bytes": downloaded,
                    "cached_chunks": cached_chunks, "fetch_ns": fetch_ns,
                    "complete_readback_ns": readback_ns, "reopen_ns": reopen_ns,
                    "received_bytes": receiver.usage().received_bytes - before.received_bytes,
                    "sent_bytes": receiver.usage().sent_bytes - before.sent_bytes,
                    "connection_attempts": receiver.usage().connection_attempts - before.connection_attempts,
                    "cumulative_completed_members": receiver.usage().completed_fetches,
                    "cumulative_complete_readbacks": receiver.readback_usage().completed,
                    "cumulative_readback_bytes": receiver.readback_usage().reserved_bytes,
                    "peak_active_peers": peak_active, "peak_staged_payload_bytes": peak_staged,
                    "source_chunk_loads": work.chunk_loads,
                    "source_reserved_read_bytes": work.reserved_read_bytes,
                    "source_reserved_hash_bytes": work.reserved_chunk_hash_bytes,
                    "source_thread_cpu_ns": work.cpu_time_ns, "source_cpu_scopes": work.cpu_scopes,
                    "deadline_seconds": 30, "os_page_cache_controlled": false,
                    "whole_release_bytes_verified": true, "tensor_execution_or_quality_qualified": false,
                    "independent_domains_qualified": false, "wan_qualified": false, "production_activation": false
                });
                let extra = match serde_json::json!({
                    "manifest_wire_bytes": manifest_wire_bytes,
                    "cas_key_charge_bytes": logical_bytes - unique_bytes - manifest_wire_bytes,
                    "cache_files_apparent_bytes": file_length_bytes,
                    "cache_files_allocated_bytes": file_allocated_bytes,
                    "cache_files": cache_files, "physical_disk_write_bytes": serde_json::Value::Null,
                    "independent_compare_ns": independent_compare_ns,
                    "source_join_wait_ns": source_join_wait_ns,
                    "cache_file_snapshot_ns": file_snapshot_ns,
                    "consumer_phase_ns": consumer_phase_ns,
                    "case_fixture_ns": fixture_ns, "case_mapping_ns": plan_ns,
                    "case_setup_ns": setup_ns, "case_cumulative_ns": case_cumulative_ns,
                    "source_work_is_cold_case_total": true
                }) {
                    serde_json::Value::Object(fields) => fields,
                    _ => unreachable!("observation fields are an object"),
                };
                let fields = observation.as_object_mut().unwrap();
                for (key, value) in extra {
                    assert!(
                        fields.insert(key, value).is_none(),
                        "distinct observation fields"
                    );
                }
                println!("{observation}");
            }
        }
    }
}
