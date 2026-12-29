use super::*;

// Metadata/absence checks happen before the metered preparation. Selected
// payload verification in serve() is performed by the original work owner.
fn cache_inventory(
    store: &CellStoreV1,
    control: &plan::Control,
    selected: &[usize],
    deadline: Instant,
) -> Result<Value> {
    let bindings = control.successor.plan.transport().bindings();
    let expected_chunks: u64 = selected
        .iter()
        .map(|&index| bindings[index].manifest().chunks().len() as u64)
        .sum();
    let expected_bytes: u64 = selected
        .iter()
        .map(|&index| bindings[index].manifest().size())
        .sum();
    let usage = store.cache_usage()?;
    ensure(
        usage.chunk_rows == expected_chunks && usage.manifest_rows == selected.len() as u64,
        "shard cache exact physical row counts",
    )?;
    let mut absent_chunks = 0u64;
    for (index, binding) in bindings.iter().enumerate() {
        check(deadline)?;
        let present = store.manifest(binding.manifest_id())?;
        if selected.binary_search(&index).is_ok() {
            ensure(
                present.as_ref() == Some(binding.manifest()),
                "assigned shard manifest bytes",
            )?;
        } else {
            ensure(present.is_none(), "unassigned shard manifest absent")?;
            for chunk in binding.manifest().chunks() {
                check(deadline)?;
                ensure(
                    store.chunk(chunk.sha256)?.is_none(),
                    "unassigned shard payload absent",
                )?;
                absent_chunks += 1;
            }
        }
    }
    check(deadline)?;
    Ok(
        json!({"assigned_members":selected,"actual_chunk_rows":usage.chunk_rows,
        "actual_manifest_rows":usage.manifest_rows,"assigned_payload_bytes":expected_bytes,
        "confirmed_absent_complement_chunks":absent_chunks,
        "logical_cache_bytes":usage.logical_bytes,"complete_version_held_by_this_cache":false,
        "filesystem_access_isolation_enforced":false}),
    )
}

pub(super) fn partition(args: &BTreeMap<String, String>, deadline: Instant) -> Result<Value> {
    let control = run::load(args)?;
    let (plan, plan_pin) = load_plan(args, &control)?;
    let source_id = shard(args)?;
    let selected = &plan.sources[source_id].members;
    let input = CellStoreV1::open_read_only(Path::new(&args["--input-cache"]))?;
    let output = Path::new(&args["--output"]);
    fresh_dir(output)?;
    let store = CellStoreV1::open(&output.join("source.sqlite"), config())?;
    let initial = store.cache_usage()?;
    ensure(
        initial.chunk_rows == 0 && initial.manifest_rows == 0,
        "fresh shard CAS",
    )?;
    let mut phases = Vec::new();
    let timer = PhaseTimer::start()?;
    let mut chunk_rows = Vec::new();
    for &index in selected {
        check(deadline)?;
        let binding = &control.successor.plan.transport().bindings()[index];
        let manifest = binding.manifest();
        ensure(
            input.manifest(binding.manifest_id())?.as_ref() == Some(manifest),
            "input cache exact assigned manifest",
        )?;
        store.put_manifest(manifest.id(), &manifest.encode())?;
        for (piece, chunk) in manifest.chunks().iter().enumerate() {
            check(deadline)?;
            let bytes = input
                .chunk(chunk.sha256)?
                .ok_or("assigned input cache chunk absent")?;
            binding.verify_storage_chunk(piece as u32, &bytes)?;
            store.put_chunk(chunk, &bytes)?;
            check(deadline)?;
            let actual = store
                .chunk(chunk.sha256)?
                .ok_or("written shard chunk absent")?;
            binding.verify_storage_chunk(piece as u32, &actual)?;
            chunk_rows.push(json!({"member":index,"piece":piece,"bytes":chunk.size,"sha256":hex::encode(chunk.sha256)}));
        }
    }
    let inventory = cache_inventory(&store, &control, selected, deadline)?;
    timer.finish("partition_and_actual_shard_readback", &mut phases)?;
    let report = json!({"schema":"trnm-cell-complete-member-shard-partition-v1","version":1,
        "event":"semantic_member_shard_partition_complete","source_id":source_id,
        "union_plan_sha256":hex::encode(plan_pin),"control_sha256":hex::encode(control.sha),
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
    let inventory = cache_inventory(&store, &control, &source.members, deadline)?;
    let release = &control.successor;
    let transport = release.plan.transport();
    let op = operation_id(&plan, plan_pin, Some(source_id))?;
    let session = CellBep52ReleaseSessionV2::new(
        op,
        transport,
        transport.commitment(),
        &release.expected(),
        limits(transport, deadline),
    )?;
    let chunks: u64 = source
        .members
        .iter()
        .map(|&index| transport.bindings()[index].manifest().chunks().len() as u64)
        .sum();
    let original = CellBep52ReleaseSourceSessionV1::new(
        session,
        CellBep52SourceWorkLimitsV1 {
            max_chunk_loads: 4 * chunks,
            max_reserved_read_bytes: 8 * chunks * u64::from(CHUNK_BYTES),
            max_reserved_chunk_hash_bytes: 32 * chunks * u64::from(CHUNK_BYTES),
            max_cpu_time: Duration::from_secs(30),
        },
    )?;
    let mut owner = CellBep52ReleasePreparedSourceSessionV1::new(original);
    let mut phases = Vec::new();
    let mut served = Vec::new();
    let result = (|| -> Result<()> {
        let timer = PhaseTimer::start()?;
        for &index in &source.members {
            owner.prepare_member(&store, index, transport.commitment(), &release.expected())?;
        }
        timer.finish(
            "assigned_members_prepared_before_advertisement",
            &mut phases,
        )?;
        let mut listeners = Vec::new();
        let mut members = Vec::new();
        for &index in &source.members {
            check(deadline)?;
            let listener = TcpListener::bind((bind, 0))?;
            listener.set_nonblocking(true)?;
            members.push(MemberEndpoint {
                member: index,
                manifest: hex::encode(transport.bindings()[index].manifest_id()),
                address: listener.local_addr()?.to_string(),
            });
            listeners.push((index, listener));
        }
        let ready = SourceReady {
            schema: READY_SCHEMA.into(),
            version: 1,
            run: plan.run.clone(),
            control_sha256: hex::encode(control.sha),
            union_plan_sha256: hex::encode(plan_pin),
            source_id,
            source_operation: hex::encode(op),
            pid: std::process::id(),
            members,
        };
        let ready_bytes = serde_json::to_vec(&ready)?;
        write_new(&output.join("ready.json"), &ready_bytes)?;
        emit(
            &json!({"event":"semantic_member_shard_source_ready","source_id":source_id,
        "ready":output.join("ready.json"),"ready_sha256":hex::encode(digest(&ready_bytes)),
        "pid":std::process::id(),"remaining_deadline_ms":deadline.saturating_duration_since(Instant::now()).as_millis(),
        "source_operation":hex::encode(op),"inventory":inventory}),
        )?;
        for (index, listener) in listeners {
            let stream = loop {
                check(deadline)?;
                match listener.accept() {
                    Ok((stream, remote)) => {
                        ensure(
                            remote.ip() == IpAddr::V4(peer),
                            "explicit configured union receiver IP",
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
                *b"-MR5271-unionsrc01--",
            )?;
            served.push(index);
            emit(
                &json!({"event":"semantic_member_shard_served","source_id":source_id,"member":index,
                "wall_seconds":started.elapsed().as_secs_f64(),"cumulative_wire":wire(owner.usage())}),
            )?;
        }
        check(deadline)
    })();
    let report = json!({"event":if result.is_ok(){"semantic_member_shard_source_complete"}else{"semantic_member_shard_source_failed"},
        "source_id":source_id,"error":result.as_ref().err().map(ToString::to_string),"source_operation":hex::encode(op),
        "union_plan_sha256":hex::encode(plan_pin),"assigned_members":source.members,"members_served":served,
        "source_cache_inventory":inventory,"source_cpu_limit_seconds":30,
        "wire":wire(owner.usage()),"phases":phases,"original_deadline_retained":owner.deadline()==deadline,
        "source_work":{"chunk_loads":owner.source_usage().chunk_loads,"reserved_read_bytes":owner.source_usage().reserved_read_bytes,
            "reserved_chunk_hash_bytes":owner.source_usage().reserved_chunk_hash_bytes,"cpu_time_ns":owner.source_usage().cpu_time_ns}});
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
