use super::*;

pub(super) fn run(args: &BTreeMap<String, String>) -> Result<()> {
    let started = Instant::now();
    let bundle = load_bundle(
        Path::new(arg(args, "--metadata")?),
        arg(args, "--snapshot")?,
        arg(args, "--plan")?,
    )?;
    let store_path = PathBuf::from(arg(args, "--store")?);
    let source = arg(args, "--source")?;
    check(
        ["0", "1", "full"].contains(&source),
        "finite source selection",
    )?;
    let bind: IpAddr = arg(args, "--bind")?.parse()?;
    let expected_peer: IpAddr = arg(args, "--peer-ip")?.parse()?;
    let output = PathBuf::from(arg(args, "--output")?);
    check(!output.exists(), "fresh source observation directory")?;
    fs::create_dir(&output)?;
    let store = CellStoreV1::open_read_only(&store_path)?;
    let deadline = Instant::now() + Duration::from_secs(OPERATION_SECONDS);
    let expected = CellVersionLoaderContextV1 {
        commitment: bundle.plan.version().commitment(),
        model: &bundle.model,
        environment: &bundle.environment,
    };
    let operation =
        digest(format!("smollm-source-{source}:{}", arg(args, "--snapshot")?).as_bytes());
    let release = CellBep52ReleaseSessionV2::new(
        operation,
        &bundle.plan,
        bundle.plan.commitment(),
        &expected,
        limits(&bundle.plan, deadline),
    )?;
    let source_owner = CellBep52ReleaseSourceSessionV1::new(
        release,
        CellBep52SourceWorkLimitsV1 {
            max_chunk_loads: 4 * bundle.plan.chunks(),
            max_reserved_read_bytes: 8 * bundle.plan.chunks() * u64::from(MAX_CHUNK_BYTES),
            max_reserved_chunk_hash_bytes: 32 * bundle.plan.chunks() * u64::from(MAX_CHUNK_BYTES),
            max_cpu_time: Duration::from_secs(180),
        },
    )?;
    let mut owner = CellBep52ReleasePartialSourceSessionV1::new(source_owner);
    let mut listeners = Vec::new();
    let mut endpoints = vec![Vec::<SocketAddr>::new(); bundle.plan.bindings().len()];
    let mut selections = Vec::new();
    for (index, binding) in bundle.plan.bindings().iter().enumerate() {
        let selected: Vec<u32> = (0..binding.manifest().chunks().len())
            .filter(|piece| {
                source == "full"
                    || if index == bundle.tensor_member {
                        piece % 2 == usize::from(source == "1")
                    } else {
                        source == "0"
                    }
            })
            .map(|piece| piece as u32)
            .collect();
        selections.push(json!({"member":index,"pieces":selected}));
        if selected.is_empty() {
            continue;
        }
        let listener = TcpListener::bind(SocketAddr::new(bind, 0))?;
        listener.set_nonblocking(true)?;
        endpoints[index].push(listener.local_addr()?);
        listeners.push((index, selected, listener));
    }
    let ready = json!({"schema":"smollm-bep52-source-ready-v1","status":"ready","pid":std::process::id(),
        "source":source,"store":store_path,"snapshot_pin":arg(args,"--snapshot")?,"plan_pin":arg(args,"--plan")?,
        "expected_consumer_ip":expected_peer.to_string(),"endpoints":endpoints,"selections":selections,
        "one_connection_per_selected_member":true,"absolute_operation_budget_seconds":OPERATION_SECONDS});
    write_json(&output.join("ready.json"), &ready)?;
    println!("{}", serde_json::to_string(&ready)?);
    std::io::stdout().flush()?;
    let mut calls = Vec::new();
    let run = (|| -> Result<()> {
        for (index, pieces, listener) in listeners {
            let accepted = loop {
                check(
                    Instant::now() < deadline,
                    "original source operation deadline",
                )?;
                match listener.accept() {
                    Ok((stream, peer)) => {
                        check(
                            peer.ip() == expected_peer,
                            "explicit configured consumer IP",
                        )?;
                        break stream;
                    }
                    Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                        thread::sleep(Duration::from_millis(10))
                    }
                    Err(error) => return Err(error.into()),
                }
            };
            let begin = Instant::now();
            owner.serve_member(
                &store,
                CellBep52PartialMemberV1 {
                    member_index: index,
                    storage_pieces: &pieces,
                },
                bundle.plan.commitment(),
                &expected,
                accepted,
                *b"-RM1001-sourcepeer01",
            )?;
            calls.push(json!({"member":index,"selected_storage_pieces":pieces,
                "wall_ns":begin.elapsed().as_nanos(),"cumulative_wire":wire(owner.usage()),
                "cumulative_source_chunk_loads":owner.source_usage().chunk_loads,
                "cumulative_source_cpu_time_ns":owner.source_usage().cpu_time_ns}));
        }
        Ok(())
    })();
    let report = json!({"schema":"smollm-bep52-source-final-v1",
        "status":if run.is_ok(){"pass"}else{"fail"},"error":run.as_ref().err().map(ToString::to_string),
        "pid":std::process::id(),"source":source,"store":store_path,"calls":calls,
        "snapshot_pin":arg(args,"--snapshot")?,"plan_pin":arg(args,"--plan")?,
        "wire":wire(owner.usage()),
        "source_work":{"chunk_loads":owner.source_usage().chunk_loads,
            "reserved_read_bytes":owner.source_usage().reserved_read_bytes,
            "reserved_chunk_hash_bytes":owner.source_usage().reserved_chunk_hash_bytes,
            "cpu_time_ns":owner.source_usage().cpu_time_ns,"cpu_scopes":owner.source_usage().cpu_scopes,
            "cpu_clock_fault":owner.source_usage().cpu_clock_fault,"refusal_latched":owner.source_usage().refusal_latched},
        "wall_ns":started.elapsed().as_nanos(),"listeners_closed_on_return":true,
        "runtime_durable_lease_api_used":false,"gc_api_used":false,"hepta_final_use":false});
    write_json(&output.join("final.json"), &report)?;
    println!("{}", serde_json::to_string(&report)?);
    run
}
