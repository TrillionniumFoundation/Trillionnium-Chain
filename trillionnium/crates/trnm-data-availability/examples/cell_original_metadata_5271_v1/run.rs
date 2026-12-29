use super::*;

#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Endpoint {
    pub member: usize,
    pub manifest: String,
    pub address: String,
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Endpoints {
    pub schema: String,
    pub run: String,
    pub plan_sha256: String,
    pub operation: String,
    pub pid: u32,
    pub members: Vec<Endpoint>,
}
pub(super) fn validate_endpoints(
    value: &Endpoints,
    plan: &plan::Plan,
    source: Ipv4Addr,
    run: &str,
) -> Result<Vec<SocketAddr>> {
    ensure(
        value.schema == PROFILE
            && value.run == run
            && value.plan_sha256 == hex::encode(plan.sha)
            && value.operation == hex::encode(operation(run, plan.sha, b"source")?)
            && value.pid != 0
            && value.members.len() == 3,
        "exact supplement endpoint namespace and owner",
    )?;
    let mut unique = BTreeSet::new();
    let mut addresses = Vec::new();
    for (index, member) in value.members.iter().enumerate() {
        let address: SocketAddr = member.address.parse()?;
        ensure(
            member.member == index
                && member.manifest == hex::encode(plan.bindings[index].manifest_id())
                && address.ip() == IpAddr::V4(source)
                && address.port() != 0
                && unique.insert(address),
            "exact member endpoint and source address",
        )?;
        addresses.push(address);
    }
    Ok(addresses)
}
fn source_work(owner: &CellBep52StorageRosterSourceSessionV1<'_>) -> Value {
    let usage = owner.source_usage();
    json!({"chunk_loads":usage.chunk_loads,"reserved_read_bytes":usage.reserved_read_bytes,
        "reserved_chunk_hash_bytes":usage.reserved_chunk_hash_bytes,"cpu_time_ns":usage.cpu_time_ns,
        "cpu_scopes":usage.cpu_scopes,"cpu_clock_fault":usage.cpu_clock_fault,"refusal_latched":usage.refusal_latched,
        "preflight_included_in_this_work_ledger":false})
}
pub(super) fn serve(args: &Args, deadline: Instant) -> Result<Value> {
    let plan = plan::load(args, deadline)?;
    let bind = private_ip(&args["--bind"])?;
    let peer = private_ip(&args["--peer"])?;
    let op = operation(&args["--run"], plan.sha, b"source")?;
    let output = Path::new(&args["--output"]);
    fresh_dir(output)?;
    let store = CellStoreV1::open_read_only(Path::new(&args["--cache"]))?;
    let mut owner = CellBep52StorageRosterSourceSessionV1::new(
        op,
        &plan.bindings,
        peer_limits(deadline),
        work_limits(),
    )?;
    let cancel = owner.cancellation_handle();
    let mut budget = ContentReadBudget::new(6, plan.readback_bytes)?;
    let mut tally = storage::ReadTally::default();
    let timer = Timer::start()?;
    // No listener has been bound before this complete external preflight.
    let preflight = storage::preflight(&store, &plan, &mut budget, &mut tally, deadline)
        .and_then(|bytes| plan::semantics(&bytes));
    let preflight_report = json!({"schema":"original-metadata-source-external-preflight-v1",
        "success":preflight.is_ok(),"error":preflight.as_ref().err().map(ToString::to_string),
        "costs":timer.finish()?,"chunk_attempts":tally.chunk_attempts,"payload_bytes_returned":tally.returned_bytes,
        "content_reads_reserved":budget.reads_reserved(),"content_bytes_reserved":budget.bytes_reserved(),
        "same_original_operation_deadline":true,"internal_source_work_budget_charged":false,
        "listeners_bound_before_completion":0,"semantics":preflight.as_ref().ok()});
    write_new(
        &output.join("preflight.json"),
        &serde_json::to_vec(&preflight_report)?,
    )?;
    emit(&preflight_report)?;
    preflight?;
    check(deadline)?;
    ensure(
        !cancel.load(Ordering::Relaxed),
        "cancelled source before advertisement",
    )?;
    let mut listeners = Vec::new();
    let mut members = Vec::new();
    for (index, binding) in plan.bindings.iter().enumerate() {
        check(deadline)?;
        let listener = TcpListener::bind((bind, 0))?;
        listener.set_nonblocking(true)?;
        members.push(Endpoint {
            member: index,
            manifest: hex::encode(binding.manifest_id()),
            address: listener.local_addr()?.to_string(),
        });
        listeners.push(listener);
    }
    let ready = Endpoints {
        schema: PROFILE.into(),
        run: args["--run"].clone(),
        plan_sha256: hex::encode(plan.sha),
        operation: hex::encode(op),
        pid: std::process::id(),
        members,
    };
    let bytes = serde_json::to_vec(&ready)?;
    check(deadline)?;
    write_new(&output.join("endpoints.json"), &bytes)?;
    emit(
        &json!({"event":"metadata_supplement_source_ready","endpoints_sha256":hex::encode(digest(&bytes)),
        "endpoints":output.join("endpoints.json"),"pid":std::process::id(),"plan_sha256":hex::encode(plan.sha),
        "remaining_deadline_ms":deadline.saturating_duration_since(Instant::now()).as_millis()}),
    )?;
    let mut accepted = Vec::new();
    let mut served = Vec::new();
    let result = (|| -> Result<()> {
        for (index, listener) in listeners.into_iter().enumerate() {
            let stream = loop {
                check(deadline)?;
                ensure(!cancel.load(Ordering::Relaxed), "cancelled source wait")?;
                match listener.accept() {
                    Ok((stream, remote)) => {
                        accepted.push(json!({"member":index,"address":remote.to_string()}));
                        ensure(remote.ip() == IpAddr::V4(peer), "declared receiver address")?;
                        break stream;
                    }
                    Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                        thread::sleep(Duration::from_millis(5))
                    }
                    Err(error) => return Err(error.into()),
                }
            };
            owner.serve_member(
                &store,
                index,
                plan.bindings[index].manifest_id(),
                stream,
                *b"-OM5271-sourcepeer01",
            )?;
            served.push(index);
        }
        ensure(
            owner.usage().connection_attempts == 3,
            "one source three-connection owner",
        )?;
        check(deadline)
    })();
    let report = json!({"event":if result.is_ok(){"metadata_supplement_source_complete"}else{"metadata_supplement_source_failed"},
        "error":result.as_ref().err().map(ToString::to_string),"operation":hex::encode(op),
        "accepted_sockets":accepted,"served_members":served,"wire":wire(owner.usage()),"source_work":source_work(&owner),
        "external_preflight":preflight_report,"original_deadline_retained":owner.deadline()==deadline,
        "prepared_token_api_used":false,"complete_preflight_before_advertisement":true,
        "complete_payload_revalidated_during_service":true});
    write_new(&output.join("result.json"), &serde_json::to_vec(&report)?)?;
    if result.is_err() {
        emit(&report)?;
    }
    result?;
    Ok(report)
}

pub(super) fn fetch(args: &Args, deadline: Instant) -> Result<Value> {
    let plan = plan::load(args, deadline)?;
    let raw = read_bounded_pinned(
        Path::new(&args["--endpoints"]),
        pin(&args["--endpoints-sha256"])?,
        8192,
        deadline,
    )?;
    let endpoints: Endpoints = serde_json::from_slice(&raw)?;
    let addresses = validate_endpoints(
        &endpoints,
        &plan,
        private_ip(&args["--source"])?,
        &args["--run"],
    )?;
    let op = operation(&args["--run"], plan.sha, b"receiver")?;
    let mut owner = CellBep52PeerSessionV1::new(op, peer_limits(deadline))?;
    let output = Path::new(&args["--output"]);
    fresh_dir(output)?;
    let store = CellStoreV1::open(&output.join("receiver.sqlite"), config())?;
    let initial = store.cache_usage()?;
    ensure(
        initial.chunk_rows == 0 && initial.manifest_rows == 0 && initial.logical_bytes == 0,
        "new empty metadata cache",
    )?;
    let mut content_budget = ContentReadBudget::new(6, plan.readback_bytes)?;
    let mut acquired = Vec::new();
    let mut downloaded = 0;
    let result = (|| -> Result<Value> {
        for (index, binding) in plan.bindings.iter().enumerate() {
            check(deadline)?;
            let report = fetch_cell_bep52_storage_windowed_v2(
                &store,
                binding,
                &[addresses[index]],
                *b"-OM5271-receiver001-",
                CellBep52StorageRequestWindowV1::new(4)?,
                &mut owner,
            )?;
            ensure(
                report.cached_chunks == 0
                    && report.downloaded_chunks == 1
                    && report.downloaded_bytes == binding.manifest().size()
                    && report.supplying_peers.len() == 1,
                "one newly obtained original metadata member",
            )?;
            downloaded += report.downloaded_bytes;
            acquired.push(
                json!({"member":index,"manifest":hex::encode(binding.manifest_id()),
                "payload_bytes":report.downloaded_bytes,"source":addresses[index].to_string()}),
            );
        }
        ensure(
            downloaded == PAYLOAD_BYTES
                && owner.usage().connection_attempts == 3
                && owner.usage().completed_fetches == 3,
            "complete cold supplemental transport",
        )?;
        let rows = storage::materialize(&store, &plan, output, &mut content_budget, deadline)?;
        let semantic = storage::validate_materialized(output, deadline)?;
        storage::record_materialization(output, &plan, rows, semantic, &content_budget, deadline)
    })();
    let report = json!({"event":if result.is_ok(){"metadata_supplement_fetch_complete"}else{"metadata_supplement_fetch_failed"},
        "error":result.as_ref().err().map(ToString::to_string),"operation":hex::encode(op),
        "acquired":acquired,"downloaded_payload_bytes":downloaded,"wire":wire(owner.usage()),
        "original_deadline_retained":owner.deadline()==deadline,"content_reads_reserved":content_budget.reads_reserved(),
        "content_bytes_reserved":content_budget.bytes_reserved(),"materialization_phase":result.as_ref().ok(),
        "whole_native_operation_success_asserted":false,
        "final_success_event_and_authoritative_native_exit_zero_required":true,
        "old_fifteen_member_version_modified":false});
    write_new(&output.join("result.json"), &serde_json::to_vec(&report)?)?;
    if result.is_err() {
        emit(&report)?;
    }
    result?;
    Ok(report)
}
pub(super) fn reopen(args: &Args, deadline: Instant) -> Result<Value> {
    let plan = plan::load(args, deadline)?;
    let store = CellStoreV1::open_read_only(Path::new(&args["--cache"]))?;
    let output = Path::new(&args["--output"]);
    fresh_dir(output)?;
    let mut budget = ContentReadBudget::new(6, plan.readback_bytes)?;
    let result = (|| -> Result<Value> {
        let rows = storage::materialize(&store, &plan, output, &mut budget, deadline)?;
        let semantic = storage::validate_materialized(output, deadline)?;
        storage::record_materialization(output, &plan, rows, semantic, &budget, deadline)
    })();
    let report = json!({"event":if result.is_ok(){"metadata_supplement_reopen_complete"}else{"metadata_supplement_reopen_failed"},
        "error":result.as_ref().err().map(ToString::to_string),"network_connections":0,
        "content_reads_reserved":budget.reads_reserved(),"content_bytes_reserved":budget.bytes_reserved(),
        "independent_new_operation":true,"source_process_exit_evidence_owned_by_external_supervisor":true,
        "whole_native_operation_success_asserted":false,
        "final_success_event_and_authoritative_native_exit_zero_required":true,
        "materialization_phase":result.as_ref().ok()});
    write_new(&output.join("result.json"), &serde_json::to_vec(&report)?)?;
    if result.is_err() {
        emit(&report)?;
    }
    result?;
    Ok(report)
}
