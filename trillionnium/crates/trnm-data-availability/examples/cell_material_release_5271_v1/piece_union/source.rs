use super::*;

fn cache_inventory(
    store: &CellStoreV1,
    control: &plan::Control,
    source: &SourceSpec,
    deadline: Instant,
) -> Result<Value> {
    let bindings = control.successor.plan.transport().bindings();
    let selected: BTreeMap<_, _> = source
        .members
        .iter()
        .map(|selection| (selection.member, selection.pieces.as_slice()))
        .collect();
    let usage = store.cache_usage()?;
    ensure(
        usage.chunk_rows == SOURCE_CHUNKS[source.source_id]
            && usage.manifest_rows == source.members.len() as u64,
        "partial shard exact physical row counts",
    )?;
    let mut absent_chunks = 0u64;
    for (index, binding) in bindings.iter().enumerate() {
        check(deadline)?;
        let present = store.manifest(binding.manifest_id())?;
        let pieces = selected.get(&index).copied().unwrap_or(&[]);
        if pieces.is_empty() {
            ensure(
                present.is_none(),
                "unassigned partial shard manifest absent",
            )?;
        } else {
            ensure(
                present.as_ref() == Some(binding.manifest()),
                "assigned original manifest bytes",
            )?;
        }
        for (piece, chunk) in binding.manifest().chunks().iter().enumerate() {
            if pieces.binary_search(&(piece as u32)).is_err() {
                check(deadline)?;
                ensure(
                    store.chunk(chunk.sha256)?.is_none(),
                    "unassigned original piece absent",
                )?;
                absent_chunks += 1;
            }
        }
    }
    check(deadline)?;
    ensure(
        absent_chunks + usage.chunk_rows == TOTAL_CHUNKS,
        "exact physical chunk complement",
    )?;
    Ok(
        json!({"assigned_members_and_original_pieces":source.members,
        "actual_chunk_rows":usage.chunk_rows,"actual_manifest_rows":usage.manifest_rows,
        "assigned_payload_bytes":SOURCE_BYTES[source.source_id],"confirmed_absent_complement_chunks":absent_chunks,
        "logical_cache_bytes":usage.logical_bytes,"complete_version_held_by_this_cache":false,
        "filesystem_access_isolation_enforced":false}),
    )
}

pub(super) fn partition(args: &BTreeMap<String, String>, deadline: Instant) -> Result<Value> {
    let control = run::load(args)?;
    let (plan, plan_pin) = load_plan(args, &control)?;
    let source_id = shard(args)?;
    let source = &plan.sources[source_id];
    let input = CellStoreV1::open_read_only(Path::new(&args["--input-cache"]))?;
    let output = Path::new(&args["--output"]);
    fresh_dir(output)?;
    let store = CellStoreV1::open(&output.join("source.sqlite"), config())?;
    let initial = store.cache_usage()?;
    ensure(
        initial.chunk_rows == 0 && initial.manifest_rows == 0,
        "fresh partial shard CAS",
    )?;
    let mut phases = Vec::new();
    let timer = PhaseTimer::start()?;
    let mut chunk_rows = Vec::new();
    for selection in &source.members {
        check(deadline)?;
        let binding = &control.successor.plan.transport().bindings()[selection.member];
        let manifest = binding.manifest();
        ensure(
            input.manifest(binding.manifest_id())?.as_ref() == Some(manifest),
            "input cache exact assigned original manifest",
        )?;
        store.put_manifest(manifest.id(), &manifest.encode())?;
        for &piece in &selection.pieces {
            check(deadline)?;
            let chunk = &manifest.chunks()[piece as usize];
            let bytes = input
                .chunk(chunk.sha256)?
                .ok_or("assigned original input piece absent")?;
            binding.verify_storage_chunk(piece, &bytes)?;
            store.put_chunk(chunk, &bytes)?;
            check(deadline)?;
            let actual = store
                .chunk(chunk.sha256)?
                .ok_or("written partial shard piece absent")?;
            binding.verify_storage_chunk(piece, &actual)?;
            chunk_rows.push(json!({"member":selection.member,"piece":piece,"bytes":chunk.size,"sha256":hex::encode(chunk.sha256)}));
        }
    }
    let inventory = cache_inventory(&store, &control, source, deadline)?;
    timer.finish(
        "partial_piece_partition_and_actual_shard_readback",
        &mut phases,
    )?;
    let report = json!({"schema":"trnm-cell-complete-piece-shard-partition-v1","version":1,
        "event":"semantic_piece_shard_partition_complete","source_id":source_id,
        "piece_plan_sha256":hex::encode(plan_pin),"control_sha256":hex::encode(control.sha),
        "input_cache_opened_read_only":true,"input_cache":args["--input-cache"],
        "source_cache":output.join("source.sqlite"),"inventory":inventory,"actual_chunks":chunk_rows,
        "phases":phases,"original_operation_deadline_retained":true,
        "partition_is_separate_preparation_operation":true});
    write_new(
        &output.join("partition.json"),
        &serde_json::to_vec_pretty(&report)?,
    )?;
    Ok(report)
}

pub(super) fn serve(args: &BTreeMap<String, String>, deadline: Instant) -> Result<Value> {
    let control = run::load(args)?;
    let (plan, plan_pin) = load_plan(args, &control)?;
    let source_id = shard(args)?;
    let source = &plan.sources[source_id];
    let bind = private_ip(&source.bind_ip)?;
    let peer = private_ip(&plan.receiver_ip)?;
    let output = Path::new(&args["--output"]);
    fresh_dir(output)?;
    let store = CellStoreV1::open_read_only(&Path::new(&args["--root"]).join("source.sqlite"))?;
    let inventory = cache_inventory(&store, &control, source, deadline)?;
    let release = &control.successor;
    let transport = release.plan.transport();
    let operation = operation_id(&plan, plan_pin, Some(source_id))?;
    let mut network_limits = limits(transport, deadline);
    // This source needs only its one or fifteen assigned member connections.
    network_limits.max_connections = source.members.len() as u64;
    let session = CellBep52ReleaseSessionV2::new(
        operation,
        transport,
        transport.commitment(),
        &release.expected(),
        network_limits,
    )?;
    let chunks = SOURCE_CHUNKS[source_id];
    let work_limits = CellBep52SourceWorkLimitsV1 {
        max_chunk_loads: 4 * chunks,
        max_reserved_read_bytes: 8 * chunks * u64::from(CHUNK_BYTES),
        max_reserved_chunk_hash_bytes: 32 * chunks * u64::from(CHUNK_BYTES),
        max_cpu_time: Duration::from_secs(30),
    };
    let original = CellBep52ReleaseSourceSessionV1::new(session, work_limits)?;
    let mut owner = CellBep52ReleasePreparedPartialSourceSessionV1::new(original);
    let mut phases = Vec::new();
    let mut served = Vec::new();
    let result = (|| -> Result<()> {
        let timer = PhaseTimer::start()?;
        for selection in &source.members {
            owner.prepare_member(
                &store,
                CellBep52PartialMemberV1 {
                    member_index: selection.member,
                    storage_pieces: &selection.pieces,
                },
                transport.commitment(),
                &release.expected(),
            )?;
        }
        timer.finish(
            "all_assigned_pieces_prepared_before_any_listener",
            &mut phases,
        )?;
        ensure(
            owner.usage().connection_attempts == 0,
            "preparation admits no connection",
        )?;
        let mut listeners = Vec::new();
        let mut members = Vec::new();
        for selection in &source.members {
            check(deadline)?;
            let listener = TcpListener::bind((bind, 0))?;
            listener.set_nonblocking(true)?;
            members.push(MemberEndpoint {
                member: selection.member,
                manifest: hex::encode(transport.bindings()[selection.member].manifest_id()),
                pieces: selection.pieces.clone(),
                address: listener.local_addr()?.to_string(),
            });
            listeners.push((selection.member, listener));
        }
        let ready = SourceReady {
            schema: READY_SCHEMA.into(),
            version: 1,
            run: plan.run.clone(),
            control_sha256: hex::encode(control.sha),
            piece_plan_sha256: hex::encode(plan_pin),
            source_id,
            source_operation: hex::encode(operation),
            pid: std::process::id(),
            members,
        };
        let ready_bytes = serde_json::to_vec(&ready)?;
        write_new(&output.join("ready.json"), &ready_bytes)?;
        emit(
            &json!({"event":"semantic_piece_shard_source_ready","source_id":source_id,
            "ready":output.join("ready.json"),"ready_sha256":hex::encode(digest(&ready_bytes)),"pid":std::process::id(),
            "remaining_deadline_ms":deadline.saturating_duration_since(Instant::now()).as_millis(),
            "source_operation":hex::encode(operation),"inventory":inventory,
            "prepared_partial_profile":CELL_BEP52_RELEASE_PREPARED_PARTIAL_SOURCE_PROFILE_V1}),
        )?;
        for (index, listener) in listeners {
            let stream = loop {
                check(deadline)?;
                match listener.accept() {
                    Ok((stream, remote)) => {
                        ensure(
                            remote.ip() == IpAddr::V4(peer),
                            "explicit configured piece receiver IP",
                        )?;
                        break stream;
                    }
                    Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                        thread::sleep(Duration::from_millis(5))
                    }
                    Err(error) => return Err(error.into()),
                }
            };
            let started = Instant::now();
            owner.serve_prepared_member(
                index,
                transport.commitment(),
                &release.expected(),
                stream,
                *b"-MR5271-piecesrc01--",
            )?;
            served.push(index);
            emit(
                &json!({"event":"semantic_piece_shard_served","source_id":source_id,"member":index,
                "wall_seconds":started.elapsed().as_secs_f64(),"cumulative_wire":wire(owner.usage())}),
            )?;
        }
        ensure(
            owner.usage().connection_attempts == source.members.len() as u64,
            "exact original source connection usage",
        )?;
        check(deadline)
    })();
    let report = json!({"event":if result.is_ok(){"semantic_piece_shard_source_complete"}else{"semantic_piece_shard_source_failed"},
        "source_id":source_id,"error":result.as_ref().err().map(ToString::to_string),"source_operation":hex::encode(operation),
        "piece_plan_sha256":hex::encode(plan_pin),"assigned_members_and_original_pieces":source.members,"members_served":served,
        "source_cache_inventory":inventory,"source_cpu_limit_seconds":30,
        "source_work_limits":{"max_chunk_loads":work_limits.max_chunk_loads,"max_reserved_read_bytes":work_limits.max_reserved_read_bytes,
            "max_reserved_chunk_hash_bytes":work_limits.max_reserved_chunk_hash_bytes,"max_connections":network_limits.max_connections},
        "wire":wire(owner.usage()),"phases":phases,"original_deadline_retained":owner.deadline()==deadline,
        "source_work":{"chunk_loads":owner.source_usage().chunk_loads,"reserved_read_bytes":owner.source_usage().reserved_read_bytes,
            "reserved_chunk_hash_bytes":owner.source_usage().reserved_chunk_hash_bytes,"cpu_time_ns":owner.source_usage().cpu_time_ns,
            "refusal_latched":owner.source_usage().refusal_latched}});
    write_new(
        &output.join("final.json"),
        &serde_json::to_vec_pretty(&report)?,
    )?;
    if result.is_err() {
        emit(&report)?;
    }
    result?;
    Ok(report)
}
