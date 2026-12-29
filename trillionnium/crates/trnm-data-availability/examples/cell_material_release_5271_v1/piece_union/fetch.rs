//! Child of the unchanged complete-release run helpers; one new owner profile.
use super::super::piece_union::{CONNECTIONS, MEMBERS, SPLIT_MEMBER};
use super::*;

pub(crate) fn fetch_complete_piece_checked(
    control: &plan::Control,
    root: &Path,
    addresses: &BTreeMap<usize, Vec<SocketAddr>>,
    task: [u8; 32],
    deadline: Instant,
    piece_observation: Value,
) -> Result<Value> {
    check(deadline)?;
    ensure(
        addresses.len() == MEMBERS
            && addresses.iter().all(|(&index, peers)| {
                index < MEMBERS && peers.len() == if index == SPLIT_MEMBER { 2 } else { 1 }
            }),
        "already admitted finite piece endpoint schedule",
    )?;
    fresh_dir(root)?;
    let store = CellStoreV1::open(&root.join("receiver.sqlite"), config())?;
    let initial = store.cache_usage()?;
    ensure(
        initial.chunk_rows == 0 && initial.manifest_rows == 0,
        "new empty piece receiver application cache",
    )?;
    let release = &control.successor;
    let mut original_limits = v3_limits(&release.plan, deadline);
    // The sole opt-in difference from the original receiver policy. No caller
    // may replace the owner, extend its deadline or reset it between members.
    original_limits.release.max_connections = CONNECTIONS;
    let mut owner = CellBep52ReleaseContentSessionV3::new(
        task,
        &release.plan,
        release.plan.commitment(),
        &release.expected(),
        original_limits,
    )?;
    let cancelled = owner.cancellation_handle();
    let mut phases = Vec::new();
    let mut members = Vec::new();
    let mut downloaded = 0u64;
    let mut downloaded_chunks = 0usize;
    let result = (|| -> Result<Value> {
        let timer = PhaseTimer::start()?;
        for (index, binding) in release.plan.transport().bindings().iter().enumerate() {
            let endpoints = addresses
                .get(&index)
                .ok_or("admitted piece member endpoints absent")?;
            let policy = CellBep52StorageParallelismV1::new(
                endpoints.len(),
                CellBep52StorageRequestWindowV1::new(16)?,
            )?;
            let observed = owner.fetch_member_parallel(
                &store,
                index,
                release.plan.commitment(),
                &release.expected(),
                CellBep52ReleaseParallelPeersV1 {
                    endpoints,
                    local_peer_id: *b"-MR5271-piecercv01--",
                    policy,
                },
            )?;
            ensure(
                observed.fetch.payload_sha256 == binding.manifest().payload_sha256()
                    && observed.fetch.downloaded_bytes == binding.manifest().size()
                    && observed.fetch.downloaded_chunks == binding.manifest().chunks().len()
                    && observed.fetch.cached_chunks == 0
                    && observed.fetch.supplying_peers.len() == endpoints.len()
                    && endpoints
                        .iter()
                        .all(|peer| observed.fetch.supplying_peers.contains(peer)),
                "complete original member came from its exact complementary suppliers",
            )?;
            ensure(
                observed.peak_staged_payload_bytes <= policy.maximum_staged_payload_bytes(),
                "bounded private parallel chunk buffers",
            )?;
            if index == SPLIT_MEMBER {
                ensure(
                    observed.peak_active_peers == 2,
                    "split member used two simultaneously active peers",
                )?;
            }
            downloaded += observed.fetch.downloaded_bytes;
            downloaded_chunks += observed.fetch.downloaded_chunks;
            let row = json!({"index":index,"manifest":hex::encode(binding.manifest_id()),
                "payload_bytes":binding.manifest().size(),"downloaded_bytes":observed.fetch.downloaded_bytes,
                "downloaded_chunks":observed.fetch.downloaded_chunks,"cached_chunks":observed.fetch.cached_chunks,
                "supplying_peers":observed.fetch.supplying_peers.iter().map(ToString::to_string).collect::<Vec<_>>(),
                "peak_active_peers":observed.peak_active_peers,"peak_staged_payload_bytes":observed.peak_staged_payload_bytes,
                "private_staging_ceiling_bytes":policy.maximum_staged_payload_bytes(),
                "staging_scope":"private original chunk buffers only; not process RSS"});
            emit(&json!({"event":"semantic_piece_union_member_received","member":row}))?;
            members.push(row);
        }
        timer.finish("complete_cold_piece_union_member_acquisition", &mut phases)?;
        let member_usage = owner.member_usage();
        ensure(
            downloaded == release.plan.transport().payload_bytes()
                && downloaded_chunks as u64 == release.plan.transport().chunks()
                && owner.usage().connection_attempts == CONNECTIONS
                && owner.usage().dht_query_attempts == 0
                && member_usage.attempts == MEMBERS as u64
                && member_usage.completed == MEMBERS as u64
                && member_usage.reserved_scan_bytes == original_limits.max_member_scan_bytes
                && member_usage.reserved_scan_chunks == original_limits.max_member_scan_chunks,
            "one original owner spent the exact total connection and member scan allowance",
        )?;
        let timer = PhaseTimer::start()?;
        let readback =
            owner.verify_complete(&store, release.plan.commitment(), &release.expected())?;
        ensure(
            readback.verified_content().content() == release.plan.content(),
            "same complete actual version content",
        )?;
        timer.finish("complete_version_content_readback", &mut phases)?;
        let timer = PhaseTimer::start()?;
        let mut pool = CellResidencyV1::new(residency())?;
        ensure(
            pool.local_selection().is_none(),
            "new process has no inherited selection",
        )?;
        stage(&mut pool, &store, release, deadline, &cancelled)?;
        let current = pool.select_local_release_snapshot(
            None,
            task,
            &release.snapshot,
            &release.snapshot_expected(),
            residency(),
            deadline,
            &cancelled,
        )?;
        let typed = selected(&pool, current, release, task, deadline, &cancelled)?;
        timer.finish("complete_typed_residency_and_local_selection", &mut phases)?;
        let timer = PhaseTimer::start()?;
        let marker = marker(&store, release, &root.join("complete-model.tma1"), deadline)?;
        timer.finish(
            "ordinary_atomic_tma1_full_cache_and_tensor_check",
            &mut phases,
        )?;
        let timer = PhaseTimer::start()?;
        let materials = materialize(&store, release, &root.join("materialized"), deadline)?;
        timer.finish("complete_file_materialization", &mut phases)?;
        check(deadline)?;
        ensure(
            owner.deadline() == deadline && owner.operation_id() == task,
            "piece receiver original deadline and operation retained",
        )?;
        let usage = readback.readback_usage();
        ensure(
            usage.attempts == 1
                && usage.completed == 1
                && usage.reserved_bytes == original_limits.release.max_readback_bytes
                && usage.reserved_chunks == original_limits.release.max_readback_chunks,
            "one original complete V3 readback reservation",
        )?;
        let observation = json!({"event":"semantic_complete_piece_union_fetch_complete","control_sha256":hex::encode(control.sha),
            "piece_union":piece_observation,"initial_chunk_rows":initial.chunk_rows,"initial_manifest_rows":initial.manifest_rows,
            "downloaded_bytes":downloaded,"downloaded_chunks":downloaded_chunks,
            "expected_complete_bytes":release.plan.transport().payload_bytes(),"members":members,
            "wire":wire(owner.usage()),"original_deadline_retained":true,"receiver_owner_count":1,
            "original_limits":{"max_connections":original_limits.release.max_connections,
                "request_timeout_ms":original_limits.release.request_timeout.as_millis(),
                "max_received_bytes":original_limits.release.max_received_bytes,"max_sent_bytes":original_limits.release.max_sent_bytes,
                "max_messages":original_limits.release.max_messages,"max_member_attempts":original_limits.max_member_attempts,
                "max_member_scan_bytes":original_limits.max_member_scan_bytes,"max_member_scan_chunks":original_limits.max_member_scan_chunks,
                "max_readback_attempts":original_limits.release.max_readback_attempts},
            "member_work":{"attempts":member_usage.attempts,"completed":member_usage.completed,
                "reserved_scan_bytes":member_usage.reserved_scan_bytes,"reserved_scan_chunks":member_usage.reserved_scan_chunks},
            "full_readback":{"reserved_bytes":usage.reserved_bytes,"reserved_chunks":usage.reserved_chunks,
                "attempts":usage.attempts,"completed":usage.completed},
            "typed_selection":typed,"marker":marker,"materials":materials,
            "final_resident_usage":resident_usage(&pool),"phases":phases,
            "cold_scope":"fresh application CAS; operating system page cache is not controlled",
            "member_schedule":"sequential members; two parallel peers for member 1; request window 16 per peer",
            "external_python_libraries_included_as_payload":false});
        write_new(
            &root.join("completed.json"),
            &serde_json::to_vec_pretty(&observation)?,
        )?;
        Ok(observation)
    })();
    if let Err(error) = &result {
        let usage = owner.member_usage();
        let readback = owner.readback_usage();
        let observation = json!({"event":"semantic_complete_piece_union_fetch_failed","error":error.to_string(),
            "receiver_operation":hex::encode(task),"piece_union":piece_observation,"members":members,"phases":phases,
            "initial_chunk_rows":initial.chunk_rows,"initial_manifest_rows":initial.manifest_rows,
            "downloaded_bytes_so_far":downloaded,"downloaded_chunks_so_far":downloaded_chunks,
            "wire":wire(owner.usage()),"original_deadline_retained":owner.deadline()==deadline,"receiver_owner_count":1,
            "member_work":{"attempts":usage.attempts,"completed":usage.completed,
                "reserved_scan_bytes":usage.reserved_scan_bytes,"reserved_scan_chunks":usage.reserved_scan_chunks},
            "full_readback":{"reserved_bytes":readback.reserved_bytes,"reserved_chunks":readback.reserved_chunks,
                "attempts":readback.attempts,"completed":readback.completed},
            "refusals":owner.refusals().iter().map(|(peer,reason)| json!({"peer":peer.to_string(),"reason":reason})).collect::<Vec<_>>()});
        let _ = write_new(
            &root.join("failed.json"),
            &serde_json::to_vec_pretty(&observation)?,
        );
        let _ = emit(&observation);
    }
    result
}
