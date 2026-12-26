//! One opaque artifact, existing storage APIs, and one caller-owned peer session.
use super::*;

pub(super) fn prepare(
    input: &Path,
    expected: Expected,
    root: &Path,
    deadline: Instant,
) -> Result<Value> {
    let cancelled = AtomicBool::new(false);
    let bytes = read_expected(input, expected, deadline, &cancelled)?;
    fs::create_dir(root)?;
    let snapshot = root.join("input.bin");
    write_new(&snapshot, &bytes)?;
    let store = CellStoreV1::open(&root.join("source.sqlite"), config())?;
    let manifest = store.pack_file(&snapshot, artifact_context(expected), MAX_BYTES as u32)?;
    check(deadline, &cancelled)?;
    ensure(
        manifest.size() == expected.bytes
            && manifest.payload_sha256() == expected.sha
            && manifest.chunks().len() == 1,
        "packed exact external artifact",
    )?;
    let binding = CellBep52StorageBindingV2::from_pinned_store(
        &manifest,
        manifest.id(),
        manifest.context(),
        &store,
        local_limits(deadline),
    )?;
    let metadata = control::encode(&binding)?;
    let pin: [u8; 32] = Sha256::digest(&metadata).into();
    write_new(&root.join("control.json"), &metadata)?;
    let loaded = control::load(&root.join("control.json"), pin, Some(expected))?;
    ensure(loaded.binding == binding, "canonical binding readback")?;
    check(deadline, &cancelled)?;
    Ok(
        json!({"event":"artifact_prepared", "control_sha256":hex::encode(pin),
        "manifest":hex::encode(binding.manifest_id()), "mapping":hex::encode(binding.mapping_id()),
        "artifact_sha256":hex::encode(expected.sha), "artifact_bytes":expected.bytes,
        "chunks":1, "input_is_external_file":true, "model_authority":false}),
    )
}

pub(super) struct Serve<'a> {
    pub root: &'a Path,
    pub pin: [u8; 32],
    pub endpoints: &'a Path,
    pub run: &'a str,
    pub bind: Ipv4Addr,
    pub peer: Ipv4Addr,
}

fn accept(
    listener: &TcpListener,
    peer: Ipv4Addr,
    deadline: Instant,
    cancelled: &AtomicBool,
) -> Result<TcpStream> {
    loop {
        check(deadline, cancelled)?;
        match listener.accept() {
            Ok((stream, remote)) => {
                if remote.ip() != IpAddr::V4(peer) {
                    return Err(io::Error::other(format!(
                        "expected receiver {peer}; observed {remote}"
                    ))
                    .into());
                }
                check(deadline, cancelled)?;
                stream.set_nonblocking(false)?;
                return Ok(stream);
            }
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => thread::sleep(
                Duration::from_millis(5).min(deadline.saturating_duration_since(Instant::now())),
            ),
            Err(error) => return Err(error.into()),
        }
    }
}

fn failure_observation(
    event: &str,
    run: &str,
    owner: &CellBep52PeerSessionV1,
    deadline: Instant,
    error: &(dyn Error + Send + Sync),
    progress: &Value,
) -> Value {
    json!({"event":event, "run_id":run, "error":error.to_string(),
        "operation":hex::encode(owner.operation_id()), "wire":wire(owner.usage()),
        "original_deadline_debug":format!("{deadline:?}"),
        "owner_deadline_debug":format!("{:?}",owner.deadline()),
        "original_deadline_retained":owner.deadline() == deadline,
        "refusals":owner.refusals().iter().map(|(peer, reason)|
            json!({"peer":peer.to_string(), "error":reason})).collect::<Vec<_>>(),
        "progress":progress, "performance_measurement":false, "model_authority":false})
}

pub(super) fn serve(args: Serve<'_>, deadline: Instant) -> Result<Value> {
    serve_with_ready(args, deadline, emit)
}

pub(super) fn serve_with_ready(
    args: Serve<'_>,
    deadline: Instant,
    mut ready: impl FnMut(&Value) -> Result<()>,
) -> Result<Value> {
    run_id(args.run)?;
    let loaded = control::load(&args.root.join("control.json"), args.pin, None)?;
    let store = CellStoreV1::open_read_only(&args.root.join("source.sqlite"))?;
    let mut owner = peer_owner(args.run, args.pin, b"source", deadline)?;
    let cancelled = owner.cancellation_handle();
    let mut progress = json!({"phase":"prepare_source"});
    let result: Result<SocketAddr> = (|| {
        let seed =
            CellBep52StorageSeedV2::prepare(&store, &loaded.binding, local_limits(deadline))?;
        check(deadline, &cancelled)?;
        let listener = TcpListener::bind((args.bind, 0))?;
        listener.set_nonblocking(true)?;
        let endpoint = listener.local_addr()?;
        let descriptor = control::Endpoint {
            schema: "trnm-single-artifact-endpoint-v1".into(),
            run_id: args.run.into(),
            control_sha256: hex::encode(args.pin),
            artifact_sha256: hex::encode(loaded.expected.sha),
            source_operation: hex::encode(owner.operation_id()),
            source_pid: std::process::id(),
            address: endpoint.to_string(),
        };
        let bytes = serde_json::to_vec(&descriptor)?;
        write_new(args.endpoints, &bytes)?;
        check(deadline, &cancelled)?;
        ready(&json!({"event":"artifact_source_ready", "run_id":args.run,
            "source_pid":std::process::id(), "source_operation":hex::encode(owner.operation_id()),
            "endpoint":endpoint.to_string(), "allowed_peer_ip":args.peer.to_string(),
            "control_sha256":hex::encode(args.pin), "endpoints_sha256":hex::encode(Sha256::digest(&bytes)),
            "artifact_sha256":hex::encode(loaded.expected.sha), "artifact_bytes":loaded.expected.bytes,
            "original_deadline_debug":format!("{deadline:?}"),
            "remaining_deadline_ms":deadline.saturating_duration_since(Instant::now()).as_millis()}))?;
        progress["phase"] = json!("accept");
        let stream = accept(&listener, args.peer, deadline, &cancelled)?;
        let remote = stream.peer_addr()?;
        progress["accepted_peer"] = json!(remote.to_string());
        progress["phase"] = json!("serve");
        seed.serve_connection(stream, *b"-CA1001-seed-peer001", &mut owner)?;
        check(deadline, &cancelled)?;
        Ok(remote)
    })();
    match result {
        Ok(remote) => Ok(
            json!({"event":"artifact_source_complete", "run_id":args.run,
            "source_pid":std::process::id(), "peer":remote.to_string(),
            "operation":hex::encode(owner.operation_id()), "wire":wire(owner.usage()),
            "original_deadline_retained":owner.deadline() == deadline,
            "performance_measurement":false, "model_authority":false}),
        ),
        Err(error) => {
            let _ = emit(&failure_observation(
                "artifact_source_failed",
                args.run,
                &owner,
                deadline,
                error.as_ref(),
                &progress,
            ));
            Err(error)
        }
    }
}

fn validate_cache(
    loaded: &control::Loaded,
    store: &CellStoreV1,
    deadline: Instant,
    cancelled: &AtomicBool,
) -> Result<()> {
    check(deadline, cancelled)?;
    let stored = store
        .manifest(loaded.binding.manifest_id())?
        .ok_or(CellErrorV1::Unavailable)?;
    ensure(
        stored == *loaded.binding.manifest(),
        "persisted original manifest",
    )?;
    let observed = CellBep52StorageBindingV2::from_pinned_store(
        loaded.binding.manifest(),
        loaded.binding.manifest_id(),
        loaded.binding.manifest().context(),
        store,
        local_limits(deadline),
    )?;
    ensure(
        observed == loaded.binding,
        "complete original cached artifact",
    )?;
    check(deadline, cancelled)
}

fn materialize(
    loaded: &control::Loaded,
    store: &CellStoreV1,
    output: &Path,
    deadline: Instant,
    cancelled: &AtomicBool,
) -> Result<()> {
    check(deadline, cancelled)?;
    store.materialize_until(loaded.binding.manifest(), output, deadline)?;
    read_expected(output, loaded.expected, deadline, cancelled)?;
    check(deadline, cancelled)
}

pub(super) struct Fetch<'a> {
    pub control: &'a Path,
    pub pin: [u8; 32],
    pub endpoints: &'a Path,
    pub endpoints_pin: [u8; 32],
    pub run: &'a str,
    pub source: Ipv4Addr,
    pub expected: Expected,
    pub output: &'a Path,
}

pub(super) fn fetch(args: Fetch<'_>, deadline: Instant) -> Result<Value> {
    fetch_with_failure_recorder(args, deadline, emit)
}

pub(super) fn fetch_with_failure_recorder(
    args: Fetch<'_>,
    deadline: Instant,
    mut record_failure: impl FnMut(&Value) -> Result<()>,
) -> Result<Value> {
    run_id(args.run)?;
    let loaded = control::load(args.control, args.pin, Some(args.expected))?;
    let endpoint = control::endpoint(
        args.endpoints,
        args.endpoints_pin,
        &loaded,
        args.run,
        args.source,
    )?;
    let mut owner = peer_owner(args.run, args.pin, b"receiver", deadline)?;
    let cancelled = owner.cancellation_handle();
    let mut progress = json!({"phase":"create_fresh_cache", "initial_chunk_rows":null,
        "initial_manifest_rows":null, "completed_fetch_report":null});
    let result: Result<Value> = (|| {
        check(deadline, &cancelled)?;
        fs::create_dir(args.output)?;
        let cache = args.output.join("received.sqlite");
        let store = CellStoreV1::open(&cache, config())?;
        let initial = store.cache_usage()?;
        progress["initial_chunk_rows"] = json!(initial.chunk_rows);
        progress["initial_manifest_rows"] = json!(initial.manifest_rows);
        ensure(
            initial.chunk_rows == 0 && initial.manifest_rows == 0,
            "fresh empty artifact cache",
        )?;
        emit(
            &json!({"event":"artifact_receiver_started", "run_id":args.run,
            "receiver_pid":std::process::id(), "operation":hex::encode(owner.operation_id()),
            "endpoint":endpoint.to_string(), "original_deadline_debug":format!("{deadline:?}"),
            "initial_chunk_rows":initial.chunk_rows, "initial_manifest_rows":initial.manifest_rows}),
        )?;
        progress["phase"] = json!("network_fetch");
        let report = fetch_cell_bep52_storage_v2(
            &store,
            &loaded.binding,
            &[endpoint],
            *b"-CA1001-read-peer001",
            &mut owner,
        )?;
        progress["completed_fetch_report"] = json!({"downloaded_bytes":report.downloaded_bytes,
            "downloaded_chunks":report.downloaded_chunks, "cached_chunks":report.cached_chunks});
        ensure(
            report.manifest_id == loaded.binding.manifest_id()
                && report.mapping_id == loaded.binding.mapping_id()
                && report.payload_sha256 == args.expected.sha
                && report.payload_bytes == args.expected.bytes
                && report.cached_chunks == 0
                && report.downloaded_chunks == 1
                && report.downloaded_bytes == args.expected.bytes
                && report.supplying_peers.len() == 1
                && report.supplying_peers.contains(&endpoint)
                && owner.usage().connection_attempts == 1
                && owner.usage().completed_fetches == 1,
            "one complete external artifact from the single declared peer",
        )?;
        let network_before_reopen = owner.usage().clone();
        check(deadline, &cancelled)?;
        drop(store);
        progress["phase"] = json!("read_only_reopen");
        let reopened = CellStoreV1::open_read_only(&cache)?;
        validate_cache(&loaded, &reopened, deadline, &cancelled)?;
        progress["phase"] = json!("materialize_and_read_all_bytes");
        let output = args.output.join("received.bin");
        materialize(&loaded, &reopened, &output, deadline, &cancelled)?;
        ensure(
            owner.usage() == &network_before_reopen && owner.deadline() == deadline,
            "original peer owner retained across local reopen",
        )?;
        Ok(
            json!({"event":"artifact_receiver_complete", "run_id":args.run,
            "receiver_pid":std::process::id(), "artifact_sha256":hex::encode(args.expected.sha),
            "artifact_bytes":args.expected.bytes, "downloaded_bytes":report.downloaded_bytes,
            "downloaded_chunks":report.downloaded_chunks, "cached_chunk_references":report.cached_chunks,
            "initial_chunk_rows":initial.chunk_rows, "initial_manifest_rows":initial.manifest_rows,
            "supplier":endpoint.to_string(), "materialized_path":output.to_string_lossy(),
            "operation":hex::encode(owner.operation_id()), "wire":wire(owner.usage()),
            "read_only_reopen_verified":true, "all_materialized_bytes_checked":true,
            "original_deadline_retained":true, "artifact_byte_roundtrip_complete":true,
            "native_decoder_executed":false, "numerical_execution":false,
            "performance_measurement":false, "model_authority":false}),
        )
    })();
    if let Err(error) = &result {
        // A failed diagnostic sink cannot replace the original typed error.
        let _ = record_failure(&failure_observation(
            "artifact_receiver_failed",
            args.run,
            &owner,
            deadline,
            error.as_ref(),
            &progress,
        ));
    }
    result
}

pub(super) struct Readback<'a> {
    pub control: &'a Path,
    pub pin: [u8; 32],
    pub cache: &'a Path,
    pub expected: Expected,
    pub run: &'a str,
    pub output: &'a Path,
}

pub(super) fn readback(args: Readback<'_>, deadline: Instant) -> Result<Value> {
    run_id(args.run)?;
    let loaded = control::load(args.control, args.pin, Some(args.expected))?;
    let cancelled = AtomicBool::new(false);
    check(deadline, &cancelled)?;
    let store = CellStoreV1::open_read_only(args.cache)?;
    validate_cache(&loaded, &store, deadline, &cancelled)?;
    fs::create_dir(args.output)?;
    let output = args.output.join("offline.bin");
    materialize(&loaded, &store, &output, deadline, &cancelled)?;
    Ok(
        json!({"event":"artifact_offline_complete", "run_id":args.run,
        "artifact_sha256":hex::encode(args.expected.sha), "artifact_bytes":args.expected.bytes,
        "materialized_path":output.to_string_lossy(), "all_materialized_bytes_checked":true,
        "network_capability_used":false, "native_decoder_executed":false,
        "numerical_execution":false, "performance_measurement":false, "model_authority":false}),
    )
}
