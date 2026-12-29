use super::*;
use std::net::TcpStream;

struct Fixture {
    directory: tempfile::TempDir,
    plan: plan::Plan,
    payloads: Vec<Vec<u8>>,
}
fn fixture() -> Fixture {
    let directory = tempfile::tempdir().unwrap();
    let legacy = CellContextV1 {
        family: "metadata-supplement-functional-fixture-v1".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime: [5; 32],
    };
    let store = CellStoreV1::open(&directory.path().join("source.sqlite"), config()).unwrap();
    let deadline = Instant::now() + Duration::from_secs(20);
    let mut budget = ContentReadBudget::new(6, 100_000).unwrap();
    let mut bindings = Vec::new();
    let mut contents = Vec::new();
    let mut claims = Vec::new();
    let mut files = Vec::new();
    let mut payloads = Vec::new();
    for (index, size) in [83, 17_001, 33_003].into_iter().enumerate() {
        let bytes: Vec<_> = (0..size)
            .map(|i| ((i * 17 + index * 19) % 251) as u8)
            .collect();
        let input = directory.path().join(format!("input-{index}"));
        fs::write(&input, &bytes).unwrap();
        let spec = plan::Spec {
            path: format!("original/fixture-{index}.json"),
            input_name: format!("input-{index}"),
            bytes: size as u64,
            sha256: hex::encode(digest(&bytes)),
        };
        let wire = plan::build_member(
            &store,
            &input,
            &spec,
            &legacy,
            &bytes,
            &mut budget,
            deadline,
        )
        .unwrap();
        let manifest = CellManifestV1::decode(&hex::decode(&wire.manifest).unwrap()).unwrap();
        bindings.push(
            CellBep52StorageBindingV2::from_pinned_mapping(
                &manifest,
                manifest.id(),
                &legacy,
                pin(&wire.mapping_id).unwrap(),
                &hex::decode(&wire.mapping).unwrap(),
            )
            .unwrap(),
        );
        contents.push(CellContentManifestV2::decode(&hex::decode(&wire.content).unwrap()).unwrap());
        claims.push(ContentClaimV1::decode(&hex::decode(&wire.expected_claim).unwrap()).unwrap());
        files.push(CellClosureFileV1 {
            path: spec.path,
            role: CellFileRoleV1::Configuration,
            manifest: manifest.id(),
            payload_sha256: manifest.payload_sha256(),
            payload_bytes: manifest.size(),
            dependencies: vec![],
        });
        payloads.push(bytes);
    }
    let closure =
        CellReleaseClosureV1::new(legacy, 1, digest(PROFILE.as_bytes()), vec![0, 1, 2], files)
            .unwrap();
    let readback_bytes = payloads.iter().map(|b| b.len() as u64).sum::<u64>()
        + contents
            .iter()
            .map(|m| m.encode().len() as u64)
            .sum::<u64>()
        + 6;
    drop(store);
    Fixture {
        directory,
        plan: plan::Plan {
            closure,
            bindings,
            contents,
            claims,
            sha: [7; 32],
            readback_bytes,
        },
        payloads,
    }
}
fn expected_endpoints(plan: &plan::Plan) -> run::Endpoints {
    run::Endpoints {
        schema: PROFILE.into(),
        run: "test".into(),
        plan_sha256: hex::encode(plan.sha),
        operation: hex::encode(operation("test", plan.sha, b"source").unwrap()),
        pid: 1,
        members: plan
            .bindings
            .iter()
            .enumerate()
            .map(|(i, b)| run::Endpoint {
                member: i,
                manifest: hex::encode(b.manifest_id()),
                address: format!("127.0.0.1:{}", 30000 + i),
            })
            .collect(),
    }
}

#[test]
fn frozen_context_rejects_changed_artifact_and_cli_option_alias() {
    let mut value = plan::frozen_context(CONTEXT_BYTES).unwrap();
    value["artifact_id"] = json!("changed-original-artifact");
    assert!(plan::frozen_context(&serde_json::to_vec(&value).unwrap()).is_err());
    let args: Vec<String> = [
        "prepare",
        "--original-control",
        "a",
        "--inputs",
        "b",
        "--output",
        "c",
    ]
    .into_iter()
    .map(str::to_owned)
    .collect();
    assert!(parse(&args).is_ok());
    let mut duplicate = args.clone();
    duplicate.extend(["--output".into(), "other".into()]);
    assert!(parse(&duplicate).is_err());
    let mut unknown = args;
    unknown[0] = "fetch-complete".into();
    assert!(parse(&unknown).is_err());
}

#[test]
fn missing_member_refuses_before_closure_decode_or_cache_io() {
    let wire = plan::PlanWire {
        schema: "original-trial-metadata-supplement-plan-v1".into(),
        context: hex::encode(CONTEXT_BYTES),
        context_sha256: CONTEXT_SHA.into(),
        closure: "not-decoded".into(),
        closure_id: "not-decoded".into(),
        members: vec![],
        readback_bytes: 0,
    };
    let legacy = CellContextV1 {
        family: "metadata".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime: [5; 32],
    };
    let error = match plan::decode(wire, &legacy, [8; 32]) {
        Ok(_) => panic!("missing members admitted"),
        Err(e) => e,
    };
    assert!(error
        .to_string()
        .contains("exact supplement member coverage"));
}

#[test]
fn endpoint_roster_requires_exact_owner_members_and_unique_addresses() {
    let fixture = fixture();
    let valid = expected_endpoints(&fixture.plan);
    assert_eq!(
        run::validate_endpoints(&valid, &fixture.plan, Ipv4Addr::LOCALHOST, "test")
            .unwrap()
            .len(),
        3
    );
    let mut duplicate = valid.clone();
    duplicate.members[2].address = duplicate.members[0].address.clone();
    assert!(
        run::validate_endpoints(&duplicate, &fixture.plan, Ipv4Addr::LOCALHOST, "test").is_err()
    );
    let mut wrong = valid.clone();
    wrong.members[1].manifest = wrong.members[0].manifest.clone();
    assert!(run::validate_endpoints(&wrong, &fixture.plan, Ipv4Addr::LOCALHOST, "test").is_err());
    let mut missing = valid.clone();
    missing.members.pop();
    assert!(run::validate_endpoints(&missing, &fixture.plan, Ipv4Addr::LOCALHOST, "test").is_err());
    assert!(
        run::validate_endpoints(&valid, &fixture.plan, Ipv4Addr::new(192, 168, 0, 4), "test")
            .is_err()
    );
}

#[test]
fn preflight_reads_actual_payloads_and_retains_cumulative_failure_costs() {
    let fixture = fixture();
    let store =
        CellStoreV1::open_read_only(&fixture.directory.path().join("source.sqlite")).unwrap();
    let deadline = Instant::now() + Duration::from_secs(20);
    let mut budget = ContentReadBudget::new(6, fixture.plan.readback_bytes).unwrap();
    let mut tally = storage::ReadTally::default();
    let actual =
        storage::preflight(&store, &fixture.plan, &mut budget, &mut tally, deadline).unwrap();
    assert_eq!(actual, fixture.payloads);
    assert_eq!(tally.chunk_attempts, 3);
    assert_eq!(budget.reads_reserved(), 6);
    assert_eq!(budget.bytes_reserved(), fixture.plan.readback_bytes);
    let mut short = ContentReadBudget::new(5, fixture.plan.readback_bytes).unwrap();
    let mut failed = storage::ReadTally::default();
    assert!(storage::preflight(&store, &fixture.plan, &mut short, &mut failed, deadline).is_err());
    assert_eq!(short.reads_reserved(), 5);
    assert_eq!(failed.chunk_attempts, 3);
    assert!(short.exhausted());
}

#[test]
fn missing_preflight_chunk_has_no_successful_read_or_network_owner_charge() {
    let fixture = fixture();
    let empty = fixture.directory.path().join("empty.sqlite");
    let store = CellStoreV1::open(&empty, config()).unwrap();
    let deadline = Instant::now() + Duration::from_secs(20);
    let owner = CellBep52StorageRosterSourceSessionV1::new(
        [8; 32],
        &fixture.plan.bindings,
        peer_limits(deadline),
        work_limits(),
    )
    .unwrap();
    let mut budget = ContentReadBudget::new(6, fixture.plan.readback_bytes).unwrap();
    let mut tally = storage::ReadTally::default();
    assert!(storage::preflight(&store, &fixture.plan, &mut budget, &mut tally, deadline).is_err());
    assert_eq!(tally.chunk_attempts, 1);
    assert_eq!(tally.returned_bytes, 0);
    assert_eq!(budget.reads_reserved(), 0);
    assert_eq!(owner.usage().connection_attempts, 0);
    assert_eq!(owner.source_usage().chunk_loads, 0);
}

#[test]
fn content_budget_refusal_leaves_no_third_file_or_complete_marker() {
    let fixture = fixture();
    let store =
        CellStoreV1::open_read_only(&fixture.directory.path().join("source.sqlite")).unwrap();
    let output = fixture.directory.path().join("incomplete");
    fresh_dir(&output).unwrap();
    let deadline = Instant::now() + Duration::from_secs(20);
    let mut budget = ContentReadBudget::new(5, fixture.plan.readback_bytes).unwrap();
    assert!(storage::materialize(&store, &fixture.plan, &output, &mut budget, deadline).is_err());
    assert_eq!(budget.reads_reserved(), 5);
    assert!(output
        .join("materialized/original/fixture-0.json")
        .is_file());
    assert!(output
        .join("materialized/original/fixture-1.json")
        .is_file());
    assert!(!output.join("materialized/original/fixture-2.json").exists());
    assert!(!output.join("completion.json").exists());
    assert!(!output.join("materialization-phase.json").exists());
}

#[test]
fn tail_failure_leaves_only_phase_evidence_without_operation_success() {
    let fixture = fixture();
    let store =
        CellStoreV1::open_read_only(&fixture.directory.path().join("source.sqlite")).unwrap();
    let output = fixture.directory.path().join("tail-failure");
    fresh_dir(&output).unwrap();
    let deadline = Instant::now() + Duration::from_secs(20);
    let mut budget = ContentReadBudget::new(6, fixture.plan.readback_bytes).unwrap();
    let rows = storage::materialize(&store, &fixture.plan, &output, &mut budget, deadline).unwrap();
    storage::record_materialization(
        &output,
        &fixture.plan,
        rows,
        json!({"synthetic_functional_fixture":true}),
        &budget,
        deadline,
    )
    .unwrap();
    // This is the same create-only result publication used after the phase in
    // fetch/reopen. Its failure must not turn the surviving phase into success.
    write_new(&output.join("result.json"), b"existing-owned-tail-control").unwrap();
    assert!(write_new(&output.join("result.json"), b"new-result").is_err());
    let phase: Value =
        serde_json::from_slice(&fs::read(output.join("materialization-phase.json")).unwrap())
            .unwrap();
    assert_eq!(
        phase["schema"],
        "original-trial-metadata-supplement-materialization-phase-v2"
    );
    assert_eq!(phase["materialization_phase_complete"], true);
    assert_eq!(phase["whole_native_operation_success_asserted"], false);
    assert_eq!(
        phase["final_success_event_and_authoritative_native_exit_zero_required"],
        true
    );
    assert_eq!(phase["producer_pid"], std::process::id());
    assert!(check(Instant::now() - Duration::from_secs(1)).is_err());
    assert_eq!(
        phase["later_tail_failure_may_leave_this_phase_evidence"],
        true
    );
    assert!(!output.join("completion.json").exists());
    assert_eq!(
        fs::read(output.join("result.json")).unwrap(),
        b"existing-owned-tail-control"
    );
}

#[test]
fn three_member_loopback_one_owner_then_offline_readback_and_fourth_refusal() {
    let fixture = fixture();
    let deadline = Instant::now() + Duration::from_secs(20);
    let bindings = fixture.plan.bindings.clone();
    let cache = fixture.directory.path().join("source.sqlite");
    let mut listeners = Vec::new();
    let mut addresses = Vec::new();
    for _ in 0..3 {
        let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
        listener.set_nonblocking(true).unwrap();
        addresses.push(listener.local_addr().unwrap());
        listeners.push(listener);
    }
    let source = thread::spawn(move || {
        let store = CellStoreV1::open_read_only(&cache).unwrap();
        let mut owner = CellBep52StorageRosterSourceSessionV1::new(
            [8; 32],
            &bindings,
            peer_limits(deadline),
            work_limits(),
        )
        .unwrap();
        for (index, listener) in listeners.into_iter().enumerate() {
            let stream = loop {
                assert!(Instant::now() < deadline);
                match listener.accept() {
                    Ok((stream, _)) => break stream,
                    Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                        thread::sleep(Duration::from_millis(2))
                    }
                    Err(error) => panic!("{error}"),
                }
            };
            owner
                .serve_member(
                    &store,
                    index,
                    bindings[index].manifest_id(),
                    stream,
                    *b"-OM5271-sourcepeer01",
                )
                .unwrap();
        }
        (owner.usage().clone(), owner.source_usage().clone())
    });
    let receiver_cache = fixture.directory.path().join("receiver.sqlite");
    let receiver = CellStoreV1::open(&receiver_cache, config()).unwrap();
    let mut owner = CellBep52PeerSessionV1::new([9; 32], peer_limits(deadline)).unwrap();
    for (index, binding) in fixture.plan.bindings.iter().enumerate() {
        let report = fetch_cell_bep52_storage_windowed_v2(
            &receiver,
            binding,
            &[addresses[index]],
            *b"-OM5271-receiver001-",
            CellBep52StorageRequestWindowV1::new(4).unwrap(),
            &mut owner,
        )
        .unwrap();
        assert_eq!(report.cached_chunks, 0);
        assert_eq!(report.downloaded_chunks, 1);
        assert_eq!(
            report.downloaded_bytes,
            fixture.payloads[index].len() as u64
        );
    }
    let (source_wire, source_work) = source.join().unwrap();
    assert_eq!(source_wire.connection_attempts, 3);
    assert!(source_work.chunk_loads <= 12);
    assert_eq!(owner.usage().connection_attempts, 3);
    assert_eq!(owner.usage().completed_fetches, 3);
    assert_eq!(owner.usage().received_bytes, source_wire.sent_bytes);
    assert_eq!(owner.usage().sent_bytes, source_wire.received_bytes);
    let fourth =
        CellStoreV1::open(&fixture.directory.path().join("fourth.sqlite"), config()).unwrap();
    let refused = fetch_cell_bep52_storage_windowed_v2(
        &fourth,
        &fixture.plan.bindings[0],
        &[addresses[0]],
        *b"-OM5271-receiver001-",
        CellBep52StorageRequestWindowV1::new(4).unwrap(),
        &mut owner,
    );
    assert!(refused.is_err());
    assert_eq!(owner.usage().connection_attempts, 3);
    drop(receiver);
    let offline = CellStoreV1::open_read_only(&receiver_cache).unwrap();
    let output = fixture.directory.path().join("reopened");
    fresh_dir(&output).unwrap();
    let mut budget = ContentReadBudget::new(6, fixture.plan.readback_bytes).unwrap();
    assert_eq!(
        storage::materialize(&offline, &fixture.plan, &output, &mut budget, deadline)
            .unwrap()
            .len(),
        3
    );
    for (index, bytes) in fixture.payloads.iter().enumerate() {
        assert_eq!(
            &fs::read(output.join(format!("materialized/original/fixture-{index}.json"))).unwrap(),
            bytes
        );
    }
    assert_eq!(budget.reads_reserved(), 6);
    assert_eq!(budget.bytes_reserved(), fixture.plan.readback_bytes);
}

fn socket_pair() -> (TcpStream, TcpStream) {
    let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
    let client = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
    (client, listener.accept().unwrap().0)
}
#[test]
fn source_cancellation_and_zero_work_refusals_keep_original_owner() {
    let fixture = fixture();
    let deadline = Instant::now() + Duration::from_secs(20);
    let store =
        CellStoreV1::open_read_only(&fixture.directory.path().join("source.sqlite")).unwrap();
    let mut cancelled = CellBep52StorageRosterSourceSessionV1::new(
        [8; 32],
        &fixture.plan.bindings,
        peer_limits(deadline),
        work_limits(),
    )
    .unwrap();
    let flag = cancelled.cancellation_handle();
    for value in [true, false] {
        flag.store(value, Ordering::Release);
        let (_client, stream) = socket_pair();
        assert!(cancelled
            .serve_member(
                &store,
                0,
                fixture.plan.bindings[0].manifest_id(),
                stream,
                *b"-OM5271-sourcepeer01"
            )
            .is_err());
    }
    assert_eq!(cancelled.usage().connection_attempts, 0);
    assert_eq!(cancelled.source_usage().chunk_loads, 0);
    let mut zero = work_limits();
    zero.max_chunk_loads = 0;
    let mut bounded = CellBep52StorageRosterSourceSessionV1::new(
        [9; 32],
        &fixture.plan.bindings,
        peer_limits(deadline),
        zero,
    )
    .unwrap();
    for _ in 0..2 {
        let (_client, stream) = socket_pair();
        assert!(bounded
            .serve_member(
                &store,
                0,
                fixture.plan.bindings[0].manifest_id(),
                stream,
                *b"-OM5271-sourcepeer01"
            )
            .is_err());
    }
    assert_eq!(bounded.usage().connection_attempts, 1);
    assert_eq!(bounded.source_usage().chunk_loads, 0);
    assert!(bounded.source_usage().refusal_latched);
    assert_eq!(bounded.deadline(), deadline);
}
