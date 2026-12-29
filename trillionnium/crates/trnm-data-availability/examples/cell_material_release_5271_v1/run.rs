use super::*;
use std::collections::BTreeSet;

#[path = "piece_union/fetch.rs"]
mod piece_union_fetch;
pub(super) use piece_union_fetch::fetch_complete_piece_checked;

pub(super) fn load(args: &BTreeMap<String, String>) -> Result<plan::Control> {
    plan::load(
        Path::new(&args["--control"]),
        pin(&args["--control-sha256"])?,
    )
}
fn residency() -> CellResidencyConfigV1 {
    CellResidencyConfigV1 {
        max_resident_bytes: MAX_PAYLOAD,
        max_resident_closures: 3,
        max_chunk_references: MAX_CHUNKS as usize,
    }
}
fn resident_usage(pool: &CellResidencyV1) -> Value {
    let usage = pool.usage();
    json!({"unique_payload_bytes":usage.unique_payload_bytes,"unique_chunks":usage.unique_chunks,
        "chunk_references":usage.chunk_references,"resident_closures":usage.resident_closures,
        "max_resident_bytes":MAX_PAYLOAD,"max_chunk_references":MAX_CHUNKS})
}
fn stage(
    pool: &mut CellResidencyV1,
    store: &CellStoreV1,
    release: &plan::Release,
    deadline: Instant,
    cancelled: &AtomicBool,
) -> Result<()> {
    pool.prepare_cached(
        store,
        release.snapshot.version().environment(),
        &release.environment,
        deadline,
        cancelled,
    )?;
    pool.prepare_cached(
        store,
        release.snapshot.version().model().closure(),
        &release.model,
        deadline,
        cancelled,
    )?;
    Ok(())
}
fn selected(
    pool: &CellResidencyV1,
    ticket: CellLocalReleaseSelectionV1,
    release: &plan::Release,
    task: [u8; 32],
    deadline: Instant,
    cancelled: &AtomicBool,
) -> Result<Value> {
    let current = release.snapshot_expected();
    let admitted = pool.admit_selected_local_release_snapshot(
        ticket,
        task,
        &release.snapshot,
        &current,
        residency(),
        deadline,
        cancelled,
    )?;
    admitted.with_local(task,&current,|view| -> Result<Value> {
        ensure(view.version().commitment() == release.snapshot.version().commitment(),"single exact selected version")?;
        let mut samples = Vec::new();
        let mut count = 0;
        for file in release.snapshot.tensors().contract().files() {
            count += file.tensors.len();
            for spec in [file.tensors.first().ok_or("first tensor")?,file.tensors.last().ok_or("last tensor")?] {
                let tensor = view.tensors().tensor(file.file_index,&spec.name).ok_or("selected named tensor")?;
                ensure(tensor.dtype() == spec.dtype && tensor.shape() == spec.shape,"selected tensor schema")?;
                let mut hash = Sha256::new(); let mut bytes = 0u64;
                for segment in tensor.segments() {check(deadline)?; hash.update(segment); bytes += segment.len() as u64;}
                ensure(bytes == tensor.byte_length(),"complete selected tensor bytes")?;
                samples.push(json!({"file_index":file.file_index,"name":spec.name,"dtype":format!("{:?}",spec.dtype),
                    "shape":spec.shape,"bytes":bytes,"sha256":hex::encode(hash.finalize())}));
            }
            ensure(view.tensors().tensor(file.file_index,"not-a-declared-tensor").is_none(),"missing named tensor has no fallback")?;
        }
        Ok(json!({"tensor_files":view.tensors().files().len(),"complete_tensor_count":count,"named_tensor_samples":samples,
            "snapshot":hex::encode(admitted.commitment()),"local_selection_revision":ticket.revision(),
            "model_and_environment_selected_together":true,"tensor_lookup_performed_no_network_or_cache_io":true}))
    })?
}
fn absent_delta(store: &CellStoreV1, control: &plan::Control) -> Result<Vec<Value>> {
    let mut absent = Vec::new();
    for index in plan::network_members(control)? {
        let binding = &control.successor.plan.transport().bindings()[index];
        for chunk in binding.manifest().chunks() {
            ensure(
                store.chunk(chunk.sha256)?.is_none(),
                "new receiver cache must contain no adapter/delta chunk",
            )?;
            absent.push(json!({"member":index,"chunk":hex::encode(chunk.sha256),"bytes":chunk.size,"present":false}));
        }
    }
    Ok(absent)
}
fn no_partial_switch(
    pool: &mut CellResidencyV1,
    store: &CellStoreV1,
    control: &plan::Control,
    old: CellLocalReleaseSelectionV1,
    task: [u8; 32],
    deadline: Instant,
    cancelled: &AtomicBool,
) -> Result<Value> {
    let initial = pool.usage();
    // Put only the already pinned metadata. This cannot satisfy missing bytes.
    for manifest in control.successor.snapshot.version().manifests() {
        store.put_manifest(manifest.id(), &manifest.encode())?;
    }
    let error = pool
        .prepare_cached(
            store,
            control.successor.snapshot.version().model().closure(),
            &control.successor.model,
            deadline,
            cancelled,
        )
        .err()
        .ok_or("incomplete successor unexpectedly resident")?;
    ensure(
        matches!(&error, &CellErrorV1::Unavailable),
        "missing-content control must fail as Unavailable, not capacity or budget",
    )?;
    ensure(
        pool.usage() == initial && pool.release_selection() == Some(old),
        "failed preparation preserves exact old selection and allocations",
    )?;
    let refused = pool
        .select_local_release_snapshot(
            Some(CellLocalSelectionStateV1::Release(old)),
            task,
            &control.successor.snapshot,
            &control.successor.snapshot_expected(),
            residency(),
            deadline,
            cancelled,
        )
        .err()
        .ok_or("incomplete successor unexpectedly selected")?;
    ensure(
        matches!(&refused, &CellErrorV1::Unavailable),
        "incomplete switch must fail for absent resident content",
    )?;
    ensure(
        pool.usage() == initial && pool.release_selection() == Some(old),
        "failed switch preserves complete base selection",
    )?;
    let mixed = CellReleaseSnapshotV1::new(
        control.successor.snapshot.version().clone(),
        control.baseline.snapshot.tensors().clone(),
        control.successor.snapshot.composition_file(),
        control.successor.snapshot.composition_profile(),
    )
    .err()
    .ok_or("mixed version and schema unexpectedly admitted")?;
    Ok(
        json!({"missing_adapter_preparation_refusal":error.to_string(),"incomplete_switch_refusal":refused.to_string(),
        "mixed_tensor_version_refusal":mixed.to_string(),"previous_selection_preserved":true,"resident_allocations_preserved":true}),
    )
}
pub(super) fn warm(args: &BTreeMap<String, String>, deadline: Instant) -> Result<Value> {
    let mut phases = Vec::new();
    let timer = PhaseTimer::start()?;
    let control = load(args)?;
    let root = Path::new(&args["--output"]);
    fresh_dir(root)?;
    let inputs = root.join("baseline-inputs");
    // The adapter directory is never created, enumerated or opened here.
    plan::snapshot_inputs(
        Path::new(&args["--materials"]),
        Path::new(&args["--runtime"]),
        &inputs,
        false,
        deadline,
    )?;
    let store = CellStoreV1::open(&root.join("receiver.sqlite"), config())?;
    let empty = store.cache_usage()?;
    ensure(
        empty.chunk_rows == 0 && empty.manifest_rows == 0,
        "fresh receiver cache",
    )?;
    for (closure, is_environment) in [
        (control.baseline.snapshot.version().model().closure(), false),
        (control.baseline.snapshot.version().environment(), true),
    ] {
        for file in closure.files() {
            let input = if is_environment {
                inputs.join("environment").join(&file.path)
            } else if file.path == "composition.json" {
                inputs.join("baseline-composition.json")
            } else {
                inputs.join(&file.path)
            };
            let actual = store.pack_file_batched_with_deadline(
                &input,
                closure.release().context().clone(),
                CHUNK_BYTES,
                deadline.min(Instant::now() + Duration::from_secs(60)),
            )?;
            ensure(
                actual.id() == file.manifest
                    && actual.payload_sha256() == file.payload_sha256
                    && actual.size() == file.payload_bytes,
                "warm exact baseline member",
            )?;
        }
    }
    timer.finish("base_snapshot_and_pack", &mut phases)?;
    let timer = PhaseTimer::start()?;
    control.baseline.snapshot.version().verify_cached(
        &store,
        &control.baseline.expected(),
        local_limits(deadline),
    )?;
    let absent = absent_delta(&store, &control)?;
    timer.finish("warm_base_readback_and_delta_absence", &mut phases)?;
    let timer = PhaseTimer::start()?;
    let cancelled = AtomicBool::new(false);
    let mut pool = CellResidencyV1::new(residency())?;
    stage(&mut pool, &store, &control.baseline, deadline, &cancelled)?;
    let task = digest(b"material5271-warm-only-task-v1");
    let old = pool.select_local_release_snapshot(
        None,
        task,
        &control.baseline.snapshot,
        &control.baseline.snapshot_expected(),
        residency(),
        deadline,
        &cancelled,
    )?;
    let controls = no_partial_switch(&mut pool, &store, &control, old, task, deadline, &cancelled)?;
    let base = selected(&pool, old, &control.baseline, task, deadline, &cancelled)?;
    timer.finish("baseline_residency_and_refusal_controls", &mut phases)?;
    let usage = store.cache_usage()?;
    Ok(
        json!({"event":"semantic_base_only_cache_warmed","control_sha256":hex::encode(control.sha),
        "cache":root.join("receiver.sqlite"),"initial_chunk_rows":empty.chunk_rows,"initial_manifest_rows":empty.manifest_rows,
        "final_chunk_rows":usage.chunk_rows,"final_manifest_rows":usage.manifest_rows,"logical_bytes":usage.logical_bytes,
        "adapter_and_delta_chunks_absent":absent,"adapter_input_opened":false,"network_used":false,
        "baseline":base,"refusal_controls":controls,"resident_usage":resident_usage(&pool),"phases":phases,
        "selection_is_process_local_and_expires_on_exit":true}),
    )
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Endpoint {
    member: usize,
    manifest: String,
    address: String,
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Endpoints {
    schema: String,
    run: String,
    control: String,
    operation: String,
    pid: u32,
    members: Vec<Endpoint>,
}
pub(super) fn serve(args: &BTreeMap<String, String>, deadline: Instant) -> Result<Value> {
    serve_mode(args, deadline, false)
}
pub(super) fn serve_complete(args: &BTreeMap<String, String>, deadline: Instant) -> Result<Value> {
    serve_mode(args, deadline, true)
}
fn transport_profile(complete: bool) -> &'static str {
    if complete {
        "smollm2-135m-base-lora-5271-complete-network-v2-prepared-source"
    } else {
        PROFILE
    }
}
fn source_role(complete: bool) -> &'static [u8] {
    if complete {
        b"complete-source-v2-prepared"
    } else {
        b"source"
    }
}
fn member_roster(control: &plan::Control, complete: bool) -> Result<Vec<usize>> {
    if complete {
        Ok((0..control.successor.plan.transport().bindings().len()).collect())
    } else {
        plan::network_members(control)
    }
}
fn serve_mode(args: &BTreeMap<String, String>, deadline: Instant, complete: bool) -> Result<Value> {
    let control = load(args)?;
    let release = &control.successor;
    let bind = private_ip(&args["--bind"])?;
    let peer = private_ip(&args["--peer"])?;
    let output = Path::new(&args["--output"]);
    fresh_dir(output)?;
    let store = CellStoreV1::open_read_only(&Path::new(&args["--root"]).join("source.sqlite"))?;
    let op = operation(&args["--run"], control.sha, source_role(complete))?;
    let transport = release.plan.transport();
    let session = CellBep52ReleaseSessionV2::new(
        op,
        transport,
        transport.commitment(),
        &release.expected(),
        limits(transport, deadline),
    )?;
    let delta = member_roster(&control, complete)?;
    let chunks: u64 = delta
        .iter()
        .map(|&index| transport.bindings()[index].manifest().chunks().len() as u64)
        .sum();
    let original_owner = CellBep52ReleaseSourceSessionV1::new(
        session,
        CellBep52SourceWorkLimitsV1 {
            max_chunk_loads: 4 * chunks,
            max_reserved_read_bytes: 8 * chunks * u64::from(CHUNK_BYTES),
            max_reserved_chunk_hash_bytes: 32 * chunks * u64::from(CHUNK_BYTES),
            max_cpu_time: Duration::from_secs(30),
        },
    )?;
    let mut owner = CellBep52ReleasePreparedSourceSessionV1::new(original_owner);
    let mut preparation_phases = Vec::new();
    if complete {
        let timer = PhaseTimer::start()?;
        for &index in &delta {
            owner.prepare_member(&store, index, transport.commitment(), &release.expected())?;
        }
        timer.finish(
            "all_source_members_prepared_before_advertisement",
            &mut preparation_phases,
        )?;
    }
    let mut listeners = Vec::new();
    let mut members = Vec::new();
    for index in delta {
        let listener = TcpListener::bind((bind, 0))?;
        listener.set_nonblocking(true)?;
        members.push(Endpoint {
            member: index,
            manifest: hex::encode(transport.bindings()[index].manifest_id()),
            address: listener.local_addr()?.to_string(),
        });
        listeners.push((index, listener));
    }
    let endpoints = Endpoints {
        schema: transport_profile(complete).into(),
        run: args["--run"].clone(),
        control: hex::encode(control.sha),
        operation: hex::encode(op),
        pid: std::process::id(),
        members,
    };
    let bytes = serde_json::to_vec(&endpoints)?;
    write_new(&output.join("endpoints.json"), &bytes)?;
    emit(
        &json!({"event":if complete {"semantic_complete_source_ready"}else{"semantic_delta_source_ready"},"control_sha256":hex::encode(control.sha),"endpoints_sha256":hex::encode(digest(&bytes)),
        "endpoints":output.join("endpoints.json"),"pid":std::process::id(),"remaining_deadline_ms":deadline.saturating_duration_since(Instant::now()).as_millis(),
        "only_delta_members":!complete,"all_complete_version_members":complete,"source_operation":hex::encode(op)}),
    )?;
    let mut served = Vec::new();
    let result = (|| -> Result<()> {
        for (index, listener) in listeners {
            let stream = loop {
                check(deadline)?;
                match listener.accept() {
                    Ok((stream, remote)) => {
                        ensure(remote.ip() == IpAddr::V4(peer), "explicit receiver IP")?;
                        break stream;
                    }
                    Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                        thread::sleep(Duration::from_millis(5))
                    }
                    Err(error) => return Err(error.into()),
                }
            };
            let member_started = Instant::now();
            if complete {
                owner.serve_prepared_member(
                    index,
                    transport.commitment(),
                    &release.expected(),
                    stream,
                    *b"-MR5271-sourcepeer01",
                )?;
            } else {
                owner.serve_member_unprepared(
                    &store,
                    index,
                    transport.commitment(),
                    &release.expected(),
                    stream,
                    *b"-MR5271-sourcepeer01",
                )?;
            }
            emit(
                &json!({"event":"semantic_source_member_returned","member":index,
                "wall_seconds":member_started.elapsed().as_secs_f64(),"prepared_before_advertisement":complete,
                "cumulative_wire":wire(owner.usage())}),
            )?;
            served.push(index);
        }
        check(deadline)
    })();
    let report = json!({"event":match (complete,result.is_ok()) {(true,true)=>"semantic_complete_source_complete",(true,false)=>"semantic_complete_source_failed",(false,true)=>"semantic_delta_source_complete",(false,false)=>"semantic_delta_source_failed"},
        "error":result.as_ref().err().map(ToString::to_string),"operation":hex::encode(op),"members_served":served,
        "preparation_phases":preparation_phases,"prepared_before_advertisement":complete,
        "wire":wire(owner.usage()),"original_deadline_retained":owner.deadline() == deadline,
        "source_work":{"chunk_loads":owner.source_usage().chunk_loads,"reserved_read_bytes":owner.source_usage().reserved_read_bytes,
            "reserved_chunk_hash_bytes":owner.source_usage().reserved_chunk_hash_bytes,"cpu_time_ns":owner.source_usage().cpu_time_ns}});
    if result.is_err() {
        emit(&report)?;
    }
    result?;
    Ok(report)
}
fn endpoints(
    args: &BTreeMap<String, String>,
    control: &plan::Control,
) -> Result<BTreeMap<usize, SocketAddr>> {
    endpoints_mode(args, control, false)
}
fn endpoints_mode(
    args: &BTreeMap<String, String>,
    control: &plan::Control,
    complete: bool,
) -> Result<BTreeMap<usize, SocketAddr>> {
    let bytes = bytes_pinned(
        Path::new(&args["--endpoints"]),
        pin(&args["--endpoints-sha256"])?,
        65536,
    )?;
    let value: Endpoints = serde_json::from_slice(&bytes)?;
    ensure(
        serde_json::to_vec(&value)? == bytes
            && value.schema == transport_profile(complete)
            && value.run == args["--run"]
            && value.control == hex::encode(control.sha)
            && value.operation
                == hex::encode(operation(
                    &args["--run"],
                    control.sha,
                    source_role(complete),
                )?)
            && value.pid > 1,
        "exact independently pinned endpoint context",
    )?;
    let wanted = member_roster(control, complete)?;
    ensure(
        value.members.iter().map(|row| row.member).eq(wanted),
        "exact selected transport endpoint roster",
    )?;
    let source = private_ip(&args["--source"])?;
    let mut addresses = BTreeMap::new();
    let mut unique = BTreeSet::new();
    for row in value.members {
        let address: SocketAddr = row.address.parse()?;
        ensure(
            address.ip() == IpAddr::V4(source)
                && address.port() != 0
                && unique.insert(address)
                && row.manifest
                    == hex::encode(
                        control.successor.plan.transport().bindings()[row.member].manifest_id(),
                    ),
            "exact source member endpoint",
        )?;
        addresses.insert(row.member, address);
    }
    Ok(addresses)
}
fn materialize(
    store: &CellStoreV1,
    release: &plan::Release,
    output: &Path,
    deadline: Instant,
) -> Result<Value> {
    fresh_dir(output)?;
    fresh_dir(&output.join("base"))?;
    fresh_dir(&output.join("adapter"))?;
    fresh_dir(&output.join("environment"))?;
    let mut rows = Vec::new();
    for (closure, environment) in [
        (release.snapshot.version().model().closure(), false),
        (release.snapshot.version().environment(), true),
    ] {
        for file in closure.files() {
            let manifest = store
                .manifest(file.manifest)?
                .ok_or("materialization manifest absent")?;
            ensure(
                manifest.payload_sha256() == file.payload_sha256
                    && manifest.size() == file.payload_bytes,
                "materialization exact declared bytes",
            )?;
            let path = if environment {
                output.join("environment").join(&file.path)
            } else {
                output.join(&file.path)
            };
            store.materialize_until(&manifest, &path, deadline)?;
            rows.push(json!({"path":if environment {format!("environment/{}",file.path)}else{file.path.clone()},
                "bytes":file.payload_bytes,"sha256":hex::encode(file.payload_sha256),"manifest":hex::encode(file.manifest)}));
        }
    }
    Ok(materialization_observation(output, rows))
}
/// An observation of the explicit data path, not an operating-system sandbox.
/// V2 replaces the inherited ambiguous `available_to_consumer` assertion.
pub(super) fn materialization_observation(output: &Path, rows: Vec<Value>) -> Value {
    json!({"schema":"trnm-cell-materialization-observation-v2","version":2,
        "directory":output,"files":rows,"only_new_cell_cache_used":true,
        "original_materials_directory_argument_supplied":false,
        "filesystem_access_isolation_enforced":false})
}
fn marker(
    store: &CellStoreV1,
    release: &plan::Release,
    output: &Path,
    deadline: Instant,
) -> Result<Value> {
    let model = release.snapshot.tensors();
    let report = fetch_tensor_model_to_file(
        store,
        model,
        (model.id(), &release.model),
        &[],
        CellReleaseFetchLimitsV1 {
            peer: CellPeerLimitsV1 {
                request_timeout: Duration::from_secs(10),
                overall_timeout: Duration::from_secs(OPERATION_SECONDS),
                max_cell_bytes: MAX_PAYLOAD,
                parallelism: 1,
                max_connections: 1,
                max_response_bytes: 0,
            },
            release: local_limits(deadline),
        },
        output,
    )?;
    ensure(
        report.release.connection_attempts == 0 && report.release.downloaded_bytes == 0,
        "cache-only ordinary atomic TMA1 publication",
    )?;
    let bytes = bytes_pinned(output, digest(&model.encode()), 1 << 20)?;
    ensure(bytes == model.encode(), "published exact immutable TMA1")?;
    Ok(
        json!({"path":output,"bytes":bytes.len(),"sha256":hex::encode(digest(&bytes)),"tma1":hex::encode(model.id()),
        "ordinary_create_only_atomic_marker":true,"network_response_budget":0,"whole_environment_or_current_receipt":false}),
    )
}
fn wrong_version_controls(
    pool: &mut CellResidencyV1,
    control: &plan::Control,
    old: CellLocalReleaseSelectionV1,
    current: CellLocalReleaseSelectionV1,
    task: [u8; 32],
    deadline: Instant,
    cancelled: &AtomicBool,
) -> Result<Value> {
    let stale = pool
        .select_local_release_snapshot(
            Some(CellLocalSelectionStateV1::Release(old)),
            task,
            &control.baseline.snapshot,
            &control.baseline.snapshot_expected(),
            residency(),
            deadline,
            cancelled,
        )
        .err()
        .ok_or("stale CAS unexpectedly succeeded")?;
    let mut wrong = control.successor.snapshot_expected();
    wrong.snapshot[0] ^= 1;
    let wrong_pin = pool
        .admit_selected_local_release_snapshot(
            current,
            task,
            &control.successor.snapshot,
            &wrong,
            residency(),
            deadline,
            cancelled,
        )
        .err()
        .ok_or("wrong snapshot unexpectedly admitted")?;
    let mut wrong_model = control.successor.model.clone();
    wrong_model.selected_generation += 1;
    let mut wrong_generation = control.successor.snapshot_expected();
    wrong_generation.version.model = &wrong_model;
    let generation = pool
        .admit_selected_local_release_snapshot(
            current,
            task,
            &control.successor.snapshot,
            &wrong_generation,
            residency(),
            deadline,
            cancelled,
        )
        .err()
        .ok_or("wrong generation unexpectedly admitted")?;
    ensure(
        pool.release_selection() == Some(current),
        "wrong versions preserve successor selection",
    )?;
    Ok(
        json!({"stale_cas_refusal":stale.to_string(),"wrong_snapshot_refusal":wrong_pin.to_string(),
        "wrong_generation_refusal":generation.to_string(),"successor_selection_preserved":true}),
    )
}
pub(super) fn fetch(args: &BTreeMap<String, String>, deadline: Instant) -> Result<Value> {
    let mut phases = Vec::new();
    let timer = PhaseTimer::start()?;
    let control = load(args)?;
    let addresses = endpoints(args, &control)?;
    let root = Path::new(&args["--root"]);
    let store = CellStoreV1::open(&root.join("receiver.sqlite"), config())?;
    let absent = absent_delta(&store, &control)?;
    let cancelled = AtomicBool::new(false);
    let mut pool = CellResidencyV1::new(residency())?;
    ensure(
        pool.local_selection().is_none(),
        "process restart has no inherited selection",
    )?;
    stage(&mut pool, &store, &control.baseline, deadline, &cancelled)?;
    let task = operation(&args["--run"], control.sha, b"receiver")?;
    let old = pool.select_local_release_snapshot(
        None,
        task,
        &control.baseline.snapshot,
        &control.baseline.snapshot_expected(),
        residency(),
        deadline,
        &cancelled,
    )?;
    let incomplete =
        no_partial_switch(&mut pool, &store, &control, old, task, deadline, &cancelled)?;
    let initial_resident = resident_usage(&pool);
    let baseline_unique_bytes = pool.usage().unique_payload_bytes;
    timer.finish("baseline_residency_and_refusal_controls", &mut phases)?;
    let timer = PhaseTimer::start()?;
    let release = &control.successor;
    let mut owner = CellBep52ReleaseContentSessionV3::new(
        task,
        &release.plan,
        release.plan.commitment(),
        &release.expected(),
        v3_limits(&release.plan, deadline),
    )?;
    let policy = CellBep52StorageParallelismV1::new(1, CellBep52StorageRequestWindowV1::new(16)?)?;
    let mut members = Vec::new();
    let mut downloaded = 0u64;
    let expected_download: u64 = addresses
        .keys()
        .map(|&i| release.plan.transport().bindings()[i].manifest().size())
        .sum();
    let attempt = (|| -> Result<()> {
        for (index, binding) in release.plan.transport().bindings().iter().enumerate() {
            let endpoints: Vec<_> = addresses.get(&index).copied().into_iter().collect();
            let observed = owner.fetch_member_parallel(
                &store,
                index,
                release.plan.commitment(),
                &release.expected(),
                CellBep52ReleaseParallelPeersV1 {
                    endpoints: &endpoints,
                    local_peer_id: *b"-MR5271-receiver001-",
                    policy,
                },
            )?;
            ensure(
                observed.fetch.payload_sha256 == binding.manifest().payload_sha256(),
                "exact member payload observation",
            )?;
            let expected = if endpoints.is_empty() {
                0
            } else {
                binding.manifest().size()
            };
            ensure(
                observed.fetch.downloaded_bytes == expected,
                "only declared delta bytes downloaded",
            )?;
            ensure(
                observed.fetch.supplying_peers.len() == usize::from(!endpoints.is_empty()),
                "exact fixed supplier count",
            )?;
            downloaded += observed.fetch.downloaded_bytes;
            members.push(json!({"index":index,"manifest":hex::encode(binding.manifest_id()),"payload_bytes":binding.manifest().size(),
                "downloaded_bytes":observed.fetch.downloaded_bytes,"downloaded_chunks":observed.fetch.downloaded_chunks,
                "cached_chunks":observed.fetch.cached_chunks,"supplying_peers":observed.fetch.supplying_peers.iter().map(ToString::to_string).collect::<Vec<_>>()}));
        }
        Ok(())
    })();
    if let Err(error) = attempt {
        emit(
            &json!({"event":"semantic_delta_fetch_failed","error":error.to_string(),"members":members,
        "wire":wire(owner.usage()),"original_deadline_retained":owner.deadline()==deadline}),
        )?;
        return Err(error);
    }
    timer.finish(
        "member_acquisition_including_cached_member_scans",
        &mut phases,
    )?;
    ensure(
        downloaded == expected_download && owner.usage().dht_query_attempts == 0,
        "exact delta and no DHT",
    )?;
    let timer = PhaseTimer::start()?;
    let readback = owner.verify_complete(&store, release.plan.commitment(), &release.expected())?;
    ensure(
        readback.verified_content().content() == release.plan.content(),
        "same complete actual content",
    )?;
    timer.finish("complete_version_content_readback", &mut phases)?;
    let timer = PhaseTimer::start()?;
    stage(&mut pool, &store, release, deadline, &cancelled)?;
    let current = pool.select_local_release_snapshot(
        Some(CellLocalSelectionStateV1::Release(old)),
        task,
        &release.snapshot,
        &release.snapshot_expected(),
        residency(),
        deadline,
        &cancelled,
    )?;
    let refusals = wrong_version_controls(
        &mut pool, &control, old, current, task, deadline, &cancelled,
    )?;
    let typed = selected(&pool, current, release, task, deadline, &cancelled)?;
    ensure(
        pool.usage().unique_payload_bytes == baseline_unique_bytes + expected_download,
        "only delta payload allocates new resident bytes; base chunks remain shared",
    )?;
    timer.finish(
        "successor_stage_atomic_selection_and_named_views",
        &mut phases,
    )?;
    let timer = PhaseTimer::start()?;
    let marker = marker(&store, release, &root.join("complete-model.tma1"), deadline)?;
    timer.finish(
        "ordinary_atomic_tma1_full_cache_and_tensor_check",
        &mut phases,
    )?;
    let timer = PhaseTimer::start()?;
    let materials = materialize(&store, release, &root.join("materialized"), deadline)?;
    timer.finish("complete_file_materialization", &mut phases)?;
    let usage = readback.readback_usage();
    let result = json!({"event":"semantic_delta_fetch_complete","control_sha256":hex::encode(control.sha),
        "initial_absent_delta_chunks":absent,"downloaded_bytes":downloaded,"expected_delta_bytes":expected_download,
        "base_bytes_downloaded":0,"delta_unit":"whole adapter/metadata Cell members","neuron_cold_fetch":false,
        "members":members,"wire":wire(owner.usage()),"original_deadline_retained":owner.deadline()==deadline,
        "full_readback":{"reserved_bytes":usage.reserved_bytes,"reserved_chunks":usage.reserved_chunks,"attempts":usage.attempts,"completed":usage.completed},
        "incomplete_controls":incomplete,"wrong_version_controls":refusals,"typed_selection":typed,"marker":marker,"materials":materials,
        "initial_resident_usage":initial_resident,"final_resident_usage":resident_usage(&pool),"phases":phases,
        "member_schedule":"sequential whole members; request window 16 only within each member",
        "network_reduction_is_not_end_to_end_speedup":true,
        "external_python_libraries_included_as_payload":false});
    write_new(
        &root.join("completed.json"),
        &(serde_json::to_vec_pretty(&result)?),
    )?;
    Ok(result)
}
pub(super) fn fetch_complete(args: &BTreeMap<String, String>, deadline: Instant) -> Result<Value> {
    let control = load(args)?;
    // The frozen single-source endpoint admission remains unchanged.
    let addresses = endpoints_mode(args, &control, true)?;
    let task = operation(&args["--run"], control.sha, b"complete-receiver-v1")?;
    fetch_complete_checked(
        &control,
        Path::new(&args["--root"]),
        &addresses,
        task,
        deadline,
        None,
    )
}

// Both explicit profiles enter only after their own endpoint/roster admission.
// One ContentSessionV3 remains alive across every member and complete readback.
pub(super) fn fetch_complete_checked(
    control: &plan::Control,
    root: &Path,
    addresses: &BTreeMap<usize, SocketAddr>,
    task: [u8; 32],
    deadline: Instant,
    union_observation: Option<Value>,
) -> Result<Value> {
    let mut phases = Vec::new();
    check(deadline)?;
    fresh_dir(root)?;
    let store = CellStoreV1::open(&root.join("receiver.sqlite"), config())?;
    let initial = store.cache_usage()?;
    ensure(
        initial.chunk_rows == 0 && initial.manifest_rows == 0,
        "complete receiver requires an empty new application cache",
    )?;
    let release = &control.successor;
    let mut owner = CellBep52ReleaseContentSessionV3::new(
        task,
        &release.plan,
        release.plan.commitment(),
        &release.expected(),
        v3_limits(&release.plan, deadline),
    )?;
    let policy = CellBep52StorageParallelismV1::new(1, CellBep52StorageRequestWindowV1::new(16)?)?;
    let mut members = Vec::new();
    let mut downloaded = 0u64;
    let mut downloaded_chunks = 0usize;
    let timer = PhaseTimer::start()?;
    let attempt = (|| -> Result<()> {
        for (index, binding) in release.plan.transport().bindings().iter().enumerate() {
            let endpoint = *addresses
                .get(&index)
                .ok_or("complete source endpoint absent")?;
            let observed = owner.fetch_member_parallel(
                &store,
                index,
                release.plan.commitment(),
                &release.expected(),
                CellBep52ReleaseParallelPeersV1 {
                    endpoints: &[endpoint],
                    local_peer_id: *b"-MR5271-receiver001-",
                    policy,
                },
            )?;
            ensure(
                observed.fetch.payload_sha256 == binding.manifest().payload_sha256()
                    && observed.fetch.downloaded_bytes == binding.manifest().size()
                    && observed.fetch.cached_chunks == 0
                    && observed.fetch.supplying_peers.len() == 1
                    && observed.fetch.supplying_peers.contains(&endpoint),
                "complete cold member bytes came from the exact pinned source",
            )?;
            downloaded += observed.fetch.downloaded_bytes;
            downloaded_chunks += observed.fetch.downloaded_chunks;
            let member = json!({"index":index,"manifest":hex::encode(binding.manifest_id()),
                "payload_bytes":binding.manifest().size(),"downloaded_bytes":observed.fetch.downloaded_bytes,
                "downloaded_chunks":observed.fetch.downloaded_chunks,"cached_chunks":observed.fetch.cached_chunks,
                "supplying_peer":endpoint.to_string()});
            emit(&json!({"event":"semantic_complete_member_received","member":member}))?;
            members.push(member);
        }
        Ok(())
    })();
    if let Err(error) = attempt {
        // Preserve the same failed operation's counters and every completed
        // member. No retry, budget reset, or alternative source is introduced.
        let _ = emit(
            &json!({"event":"semantic_complete_fetch_failed","error":error.to_string(),
            "members":members,"initial_chunk_rows":initial.chunk_rows,"initial_manifest_rows":initial.manifest_rows,
            "downloaded_bytes_so_far":downloaded,"downloaded_chunks_so_far":downloaded_chunks,
            "wire":wire(owner.usage()),"original_deadline_retained":owner.deadline()==deadline,
            "refusals":owner.refusals().iter().map(|(peer,reason)|json!({"peer":peer.to_string(),"reason":reason})).collect::<Vec<_>>()}),
        );
        return Err(error);
    }
    timer.finish("complete_cold_member_acquisition", &mut phases)?;
    ensure(
        downloaded == release.plan.transport().payload_bytes()
            && downloaded_chunks as u64 == release.plan.transport().chunks()
            && owner.usage().dht_query_attempts == 0,
        "all complete version bytes and chunks arrived through configured peers",
    )?;
    let timer = PhaseTimer::start()?;
    let observed = owner.verify_complete(&store, release.plan.commitment(), &release.expected())?;
    ensure(
        observed.verified_content().content() == release.plan.content(),
        "full cold complete content readback",
    )?;
    timer.finish("complete_version_content_readback", &mut phases)?;
    let cancelled = AtomicBool::new(false);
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
        owner.deadline() == deadline,
        "complete receiver original deadline retained",
    )?;
    let usage = observed.readback_usage();
    let mut result = json!({"event":"semantic_complete_fetch_complete","control_sha256":hex::encode(control.sha),
        "initial_chunk_rows":initial.chunk_rows,"initial_manifest_rows":initial.manifest_rows,
        "downloaded_bytes":downloaded,"downloaded_chunks":downloaded_chunks,
        "expected_complete_bytes":release.plan.transport().payload_bytes(),"members":members,
        "wire":wire(owner.usage()),"original_deadline_retained":true,
        "full_readback":{"reserved_bytes":usage.reserved_bytes,"reserved_chunks":usage.reserved_chunks,
            "attempts":usage.attempts,"completed":usage.completed},
        "typed_selection":typed,"marker":marker,"materials":materials,
        "final_resident_usage":resident_usage(&pool),"phases":phases,
        "cold_scope":"fresh application CAS; operating system page cache is not controlled",
        "member_schedule":"sequential complete members; request window 16 within each member",
        "external_python_libraries_included_as_payload":false});
    if let Some(observation) = union_observation {
        result["event"] = json!("semantic_complete_member_union_fetch_complete");
        result["member_union"] = observation;
    }
    write_new(
        &root.join("completed.json"),
        &serde_json::to_vec_pretty(&result)?,
    )?;
    Ok(result)
}

pub(super) fn readback(args: &BTreeMap<String, String>, deadline: Instant) -> Result<Value> {
    let mut phases = Vec::new();
    let timer = PhaseTimer::start()?;
    let control = load(args)?;
    let release = &control.successor;
    let store = CellStoreV1::open_read_only(&Path::new(&args["--root"]).join("receiver.sqlite"))?;
    let output = Path::new(&args["--output"]);
    fresh_dir(output)?;
    let task = digest(b"material5271-independent-offline-readback-v1");
    let mut owner = CellBep52ReleaseContentSessionV3::new(
        task,
        &release.plan,
        release.plan.commitment(),
        &release.expected(),
        v3_limits(&release.plan, deadline),
    )?;
    let observed = owner.verify_complete(&store, release.plan.commitment(), &release.expected())?;
    ensure(
        observed.verified_content().content() == release.plan.content(),
        "independent offline complete content",
    )?;
    timer.finish("complete_read_only_cache_content_scan", &mut phases)?;
    let timer = PhaseTimer::start()?;
    let cancelled = AtomicBool::new(false);
    let mut pool = CellResidencyV1::new(residency())?;
    ensure(
        pool.local_selection().is_none(),
        "offline restart does not restore selection",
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
    timer.finish("typed_residency_and_local_selection", &mut phases)?;
    let timer = PhaseTimer::start()?;
    let marker = marker(
        &store,
        release,
        &output.join("complete-model.tma1"),
        deadline,
    )?;
    timer.finish(
        "ordinary_atomic_tma1_full_cache_and_tensor_check",
        &mut phases,
    )?;
    let timer = PhaseTimer::start()?;
    let materials = materialize(&store, release, &output.join("materialized"), deadline)?;
    timer.finish("complete_file_materialization", &mut phases)?;
    ensure(
        owner.usage().connection_attempts == 0
            && owner.usage().received_bytes == 0
            && owner.usage().dht_query_attempts == 0,
        "offline readback uses no peers",
    )?;
    Ok(
        json!({"event":"semantic_offline_readback_complete","control_sha256":hex::encode(control.sha),
        "snapshot":hex::encode(release.snapshot.commitment()),"typed_selection":typed,"marker":marker,"materials":materials,
        "wire":wire(owner.usage()),"read_only_cache":true,"source_required":false,"restart_selection_restored":false,
        "resident_usage":resident_usage(&pool),"phases":phases}),
    )
}
