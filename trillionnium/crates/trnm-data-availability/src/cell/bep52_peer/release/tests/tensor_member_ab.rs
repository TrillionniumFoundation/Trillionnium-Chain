//! Normal-path experiment for the immutable c7 BEP52/CTS1/TMT1 APIs.
//! This is a deterministic synthetic linear operator, not an LLM or FinalUse.
//! Install only as a child of cell::bep52_peer::release::tests on Linux.

use super::*;
use crate::cell::{
    CellBep52ReleaseSourceSessionV1, CellBep52SourceWorkLimitsV1, CellBep52StorageParallelismV1,
    CellBep52StorageRequestWindowV1, CellContextV1, CellLoaderContextV1,
    CellReleaseSnapshotLoaderContextV1, CellResidencyConfigV1, CellResidencyV1, CellTensorDTypeV1,
    CellTensorFileV1, CellTensorSpecV1, MAX_CHUNK_BYTES,
};
use serde_json::{json, Value};
use std::{
    collections::BTreeSet,
    path::PathBuf,
    sync::atomic::{AtomicBool, Ordering},
};

const ROWS_PER_SHARD: usize = 1024;
const COLUMNS: usize = 2048;
const SHARDS: usize = 2;
const CHUNK_BYTES: usize = 1 << 20;
const SOURCE_COMMIT: &str = "c7d2fe849d0b37bc3ad95239efc2b9b5f7e1f685";
const RULES: &[u8] = br#"{"format":"audit-linear-row-shards-v1","files":["part-0.safetensors","part-1.safetensors"],"tensor":"weight","rows_per_shard":1024,"columns":2048,"storage":"F32LE","accumulator":"F64","operation":"concatenate-row-matvec","activation":"none"}"#;
const ENVIRONMENT: &[u8] = br#"{"kind":"test-only-static-consumer","platform":"Linux","implementation":"tensor_consumer_positive.rs","host_runtime_inventory_complete":false}"#;
const TOKENIZER: &[u8] = br#"{"kind":"unused-in-linear-operator","vocabulary":["yes","no"]}"#;

fn test_context(runtime: CellDigestV1) -> CellContextV1 {
    CellContextV1 {
        family: "audit-linear-row-shards-v1".into(),
        base: [11; 32],
        parent: [12; 32],
        tokenizer: Sha256::digest(TOKENIZER).into(),
        layout: Sha256::digest(RULES).into(),
        runtime,
    }
}

fn weight_numerator(row: usize, column: usize) -> i64 {
    ((row * 131 + column * 17) % 2048) as i64 - 1024
}

fn input_numerator(column: usize) -> i64 {
    (column % 17) as i64 - 8
}

/// Independent exact integer reference. This never reads any source CAS.
fn reference_outputs() -> Vec<f64> {
    (0..SHARDS * ROWS_PER_SHARD)
        .map(|row| {
            let numerator: i64 = (0..COLUMNS)
                .map(|column| weight_numerator(row, column) * input_numerator(column))
                .sum();
            numerator as f64 / 16384.0
        })
        .collect()
}

fn output_digest(values: &[f64]) -> String {
    let mut digest = Sha256::new();
    for value in values {
        digest.update(value.to_le_bytes());
    }
    hex::encode(digest.finalize())
}

fn dense_shard(shard: usize) -> Vec<u8> {
    let tensor_bytes = ROWS_PER_SHARD * COLUMNS * 4;
    let mut header = format!(
        "{{\"weight\":{{\"dtype\":\"F32\",\"shape\":[{ROWS_PER_SHARD},{COLUMNS}],\"data_offsets\":[0,{tensor_bytes}]}}}}"
    )
    .into_bytes();
    while header.len() % 8 != 0 {
        header.push(b' ');
    }
    let mut bytes = Vec::with_capacity(8 + header.len() + tensor_bytes);
    bytes.extend_from_slice(&(header.len() as u64).to_le_bytes());
    bytes.extend_from_slice(&header);
    for row in 0..ROWS_PER_SHARD {
        for column in 0..COLUMNS {
            let value = weight_numerator(shard * ROWS_PER_SHARD + row, column) as f32 / 1024.0;
            bytes.extend_from_slice(&value.to_le_bytes());
        }
    }
    bytes
}

fn tensor_owners(snapshot: &CellReleaseSnapshotV1) -> (CellLoaderContextV1, CellLoaderContextV1) {
    let owner = |closure: &CellReleaseClosureV1, roles| CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles: roles,
        max_payload_bytes: 32 << 20,
        max_chunks: 128,
    };
    (
        owner(
            snapshot.version().model().closure(),
            vec![
                CellFileRoleV1::Base,
                CellFileRoleV1::Configuration,
                CellFileRoleV1::Tokenizer,
            ],
        ),
        owner(
            snapshot.version().environment(),
            vec![CellFileRoleV1::Configuration],
        ),
    )
}

fn tensor_expected<'a>(
    snapshot: &CellReleaseSnapshotV1,
    model: &'a CellLoaderContextV1,
    environment: &'a CellLoaderContextV1,
) -> CellReleaseSnapshotLoaderContextV1<'a> {
    CellReleaseSnapshotLoaderContextV1 {
        snapshot: snapshot.commitment(),
        composition_profile: snapshot.composition_profile(),
        version: CellVersionLoaderContextV1 {
            commitment: snapshot.version().commitment(),
            model,
            environment,
        },
    }
}

fn tensor_fixture() -> CellResultV1<(tempfile::TempDir, CellStoreV1, CellReleaseSnapshotV1)> {
    let directory = tempfile::tempdir()?;
    // The original helper's 64 MiB database / 32 MiB logical caps are unchanged.
    let store = CellStoreV1::open(&directory.path().join("fixture.sqlite"), config())?;
    let mut manifests = Vec::new();
    let mut add_file = |context: CellContextV1,
                        bytes: &[u8],
                        path: &str,
                        role: CellFileRoleV1,
                        dependencies: Vec<u16>|
     -> CellResultV1<CellClosureFileV1> {
        let chunks: Vec<_> = bytes
            .chunks(CHUNK_BYTES)
            .map(|chunk| CellChunkV1 {
                size: chunk.len() as u32,
                sha256: Sha256::digest(chunk).into(),
            })
            .collect();
        let manifest = CellManifestV1::new(
            context,
            bytes.len() as u64,
            Sha256::digest(bytes).into(),
            CHUNK_BYTES as u32,
            chunks,
        )?;
        for (chunk, payload) in manifest.chunks().iter().zip(bytes.chunks(CHUNK_BYTES)) {
            store.put_chunk(chunk, payload)?;
        }
        store.put_manifest(manifest.id(), &manifest.encode())?;
        let file = CellClosureFileV1 {
            path: path.into(),
            role,
            manifest: manifest.id(),
            payload_sha256: manifest.payload_sha256(),
            payload_bytes: manifest.size(),
            dependencies,
        };
        manifests.push(manifest);
        Ok(file)
    };
    let environment_context = test_context(Sha256::digest(ENVIRONMENT).into());
    let environment_file = add_file(
        environment_context.clone(),
        ENVIRONMENT,
        "runtime.json",
        CellFileRoleV1::Configuration,
        vec![],
    )?;
    let environment = CellReleaseClosureV1::new(
        environment_context,
        1,
        Sha256::digest(b"audit-test-environment-v1").into(),
        vec![0],
        vec![environment_file],
    )?;
    let context = test_context(environment.id());
    let first = dense_shard(0);
    let second = dense_shard(1);
    let files = vec![
        add_file(
            context.clone(),
            &first,
            "part-0.safetensors",
            CellFileRoleV1::Base,
            vec![2, 3],
        )?,
        add_file(
            context.clone(),
            &second,
            "part-1.safetensors",
            CellFileRoleV1::Base,
            vec![2, 3],
        )?,
        add_file(
            context.clone(),
            RULES,
            "rules.json",
            CellFileRoleV1::Configuration,
            vec![],
        )?,
        add_file(
            context.clone(),
            TOKENIZER,
            "tokenizer.json",
            CellFileRoleV1::Tokenizer,
            vec![],
        )?,
    ];
    drop(first);
    drop(second);
    let closure = CellReleaseClosureV1::new(
        context,
        2,
        Sha256::digest(b"audit-f32-row-shards-f64-consumer-v1").into(),
        vec![0, 1],
        files,
    )?;
    let root = CellModelReleaseRootV1::new(closure, vec![])?;
    let contract = CellTensorContractV1::new(
        root.id(),
        (0..2)
            .map(|file_index| CellTensorFileV1 {
                file_index,
                tensors: vec![CellTensorSpecV1 {
                    name: "weight".into(),
                    dtype: CellTensorDTypeV1::F32,
                    shape: vec![ROWS_PER_SHARD as u64, COLUMNS as u64],
                }],
            })
            .collect(),
    )?;
    let tensors = CellTensorModelManifestV1::new(root.clone(), contract)?;
    manifests.sort_by_key(CellManifestV1::id);
    let version = CellVersionManifestV1::new(root, environment, manifests)?;
    let snapshot = CellReleaseSnapshotV1::new(version, tensors, 2, Sha256::digest(RULES).into())?;
    Ok((directory, store, snapshot))
}

fn tensor_plan(
    store: &CellStoreV1,
    snapshot: &CellReleaseSnapshotV1,
    deadline: Instant,
) -> CellResultV1<CellBep52ReleasePlanV2> {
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
        })
        .collect::<CellResultV1<Vec<_>>>()?;
    let (model, environment) = tensor_owners(snapshot);
    let expected = tensor_expected(snapshot, &model, &environment);
    CellBep52ReleasePlanV2::new(snapshot.version().clone(), &expected.version, bindings)
}

fn tensor_limits(
    plan: &CellBep52ReleasePlanV2,
    deadline: Instant,
    connections: u64,
) -> CellBep52ReleaseLimitsV2 {
    // A predeclared larger workload within V2's unchanged protocol caps.
    // These are not the old 252-byte fixture's 1 MiB test allowance.
    CellBep52ReleaseLimitsV2 {
        deadline,
        request_timeout: Duration::from_secs(5),
        max_connections: connections,
        max_received_bytes: 64 << 20,
        max_sent_bytes: 64 << 20,
        max_messages: 16_384,
        max_readback_bytes: 2 * plan.payload_bytes(),
        max_readback_chunks: 2 * plan.chunks(),
        max_readback_attempts: 2,
    }
}

fn transport(value: &CellBep52PeerUsageV1) -> Value {
    json!({
        "connection_attempts":value.connection_attempts,"dht_query_attempts":value.dht_query_attempts,
        "received_bytes":value.received_bytes,"sent_bytes":value.sent_bytes,
        "received_messages":value.received_messages,"sent_messages":value.sent_messages,
        "refused_connections":value.refused_connections,"refused_dht_queries":value.refused_dht_queries,
        "completed_fetches":value.completed_fetches
    })
}

fn inventory(
    store: &CellStoreV1,
    plan: &CellBep52ReleasePlanV2,
    assigned: &[usize],
    deadline: Instant,
) -> CellResultV1<Value> {
    let mut rows = Vec::new();
    let mut assigned_chunks = 0u64;
    for (index, binding) in plan.bindings().iter().enumerate() {
        let present = assigned.contains(&index);
        let actual = store.manifest_with_deadline(binding.manifest_id(), Some(deadline))?;
        require(
            actual.is_some() == present,
            "tensor experiment exact manifest inventory",
        )?;
        if let Some(actual) = actual {
            require(
                actual == *binding.manifest(),
                "tensor experiment exact stored manifest",
            )?;
        }
        let mut chunks = Vec::new();
        for chunk in binding.manifest().chunks() {
            let bytes = store.chunk_with_deadline(chunk.sha256, Some(deadline))?;
            require(
                bytes.is_some() == present,
                "tensor experiment exact chunk inventory",
            )?;
            if let Some(bytes) = bytes {
                require(
                    bytes.len() == chunk.size as usize
                        && <[u8; 32]>::from(Sha256::digest(&bytes)) == chunk.sha256,
                    "tensor experiment exact chunk bytes",
                )?;
                assigned_chunks += 1;
            }
            chunks.push(
                json!({"sha256":hex::encode(chunk.sha256),"size":chunk.size,"present":present}),
            );
        }
        rows.push(json!({"index":index,"assigned":present,"manifest_id":hex::encode(binding.manifest_id()),
            "payload_bytes":binding.manifest().size(),"chunks":chunks}));
    }
    let actual_rows = store.cache_usage()?.chunk_rows;
    require(
        actual_rows == assigned_chunks,
        "tensor experiment exact CAS row count",
    )?;
    Ok(
        json!({"assigned_indices":assigned,"members":rows,"actual_chunk_rows":actual_rows,"verified":true}),
    )
}

struct Source {
    path: PathBuf,
    snapshot: CellReleaseSnapshotV1,
    plan: CellBep52ReleasePlanV2,
    deadline: Instant,
    peer_index: usize,
    assigned: Vec<usize>,
    listener: TcpListener,
}

fn source_worker(setup: Source) -> CellResultV1<Value> {
    let Source {
        path,
        snapshot,
        plan,
        deadline,
        peer_index,
        assigned,
        listener,
    } = setup;
    let store = CellStoreV1::open_read_only(&path)?;
    let (model, environment) = tensor_owners(&snapshot);
    let expected = tensor_expected(&snapshot, &model, &environment);
    let operation = [180 + peer_index as u8; 32];
    let release = CellBep52ReleaseSessionV2::new(
        operation,
        &plan,
        plan.commitment(),
        &expected.version,
        tensor_limits(&plan, deadline, assigned.len() as u64),
    )?;
    let chunks: u64 = assigned
        .iter()
        .map(|i| plan.bindings()[*i].manifest().chunks().len() as u64)
        .sum();
    let loads = 4 * chunks;
    let reads = loads * 2 * u64::from(MAX_CHUNK_BYTES);
    let mut owner = CellBep52ReleaseSourceSessionV1::new(
        release,
        CellBep52SourceWorkLimitsV1 {
            max_chunk_loads: loads,
            max_reserved_read_bytes: reads,
            max_reserved_chunk_hash_bytes: 2 * reads,
            max_cpu_time: Duration::from_secs(10),
        },
    )?;
    let mut peer_id = [b'S'; 20];
    peer_id[19] = b'0' + peer_index as u8;
    let mut served = Vec::new();
    let mut error = None;
    for index in &assigned {
        let result = accept_until(&listener, deadline).and_then(|stream| {
            owner.serve_member(
                &store,
                *index,
                plan.commitment(),
                &expected.version,
                stream,
                peer_id,
            )
        });
        served.push(json!({"index":index,"ok":result.is_ok(),"error":result.as_ref().err().map(ToString::to_string)}));
        if let Err(reason) = result {
            error = Some(reason.to_string());
            break;
        }
    }
    let work = owner.source_usage();
    let original_owner = owner.operation_id() == operation && owner.deadline() == deadline;
    let passed = error.is_none()
        && served.len() == assigned.len()
        && original_owner
        && owner.usage().connection_attempts == assigned.len() as u64
        && owner.usage().refused_connections == 0
        && owner.refusals().is_empty()
        && !work.cpu_clock_fault
        && !work.refusal_latched;
    let mut out = json!({"peer_index":peer_index,"status":if passed {"PASS"} else {"FAIL"},
        "error":error,"assigned_indices":assigned,"served":served,"original_owner_unchanged":original_owner});
    out["transport"] = transport(owner.usage());
    out["source_usage"] = json!({"chunk_loads":work.chunk_loads,"reserved_read_bytes":work.reserved_read_bytes,
        "reserved_chunk_hash_bytes":work.reserved_chunk_hash_bytes,"cpu_time_ns":work.cpu_time_ns,
        "cpu_scopes":work.cpu_scopes,"cpu_clock_fault":work.cpu_clock_fault,"refusal_latched":work.refusal_latched});
    out["source_limits"] = json!({"loads":loads,"read_credits":reads,"hash_credits":2*reads,"cpu_seconds":10,
        "cpu_semantics":"cooperative Linux calling-thread CPU, not process quota",
        "credit_semantics":"conservative reservations, not measured physical I/O"});
    Ok(out)
}

fn loader_and_forward(
    store: &CellStoreV1,
    snapshot: &CellReleaseSnapshotV1,
    expected: &CellReleaseSnapshotLoaderContextV1<'_>,
    task: CellDigestV1,
    deadline: Instant,
    cancelled: &AtomicBool,
    reference: &[f64],
) -> CellResultV1<Value> {
    let limits = CellResidencyConfigV1 {
        max_resident_bytes: 32 << 20,
        max_resident_closures: 2,
        max_chunk_references: 128,
    };
    let mut pool = CellResidencyV1::new(limits)?;
    let began = Instant::now();
    for (closure, owner) in [
        (snapshot.version().model().closure(), expected.version.model),
        (
            snapshot.version().environment(),
            expected.version.environment,
        ),
    ] {
        pool.prepare_cached(store, closure, owner, deadline, cancelled)?;
    }
    let prepare_ns = began.elapsed().as_nanos();
    let began = Instant::now();
    let ready =
        pool.admit_local_release_snapshot(task, snapshot, expected, limits, deadline, cancelled)?;
    let admission_ns = began.elapsed().as_nanos();
    require(
        ready.commitment() == snapshot.commitment() && ready.task_id() == task,
        "tensor experiment exact admitted snapshot",
    )?;
    let began = Instant::now();
    let values = ready.with_local(task, expected, |view| -> CellResultV1<Vec<f64>> {
        require(
            view.version().commitment() == snapshot.version().commitment(),
            "tensor experiment same complete version at use",
        )?;
        let actual_rules: Vec<u8> = view.composition().chunks().flatten().copied().collect();
        require(
            actual_rules == RULES,
            "tensor experiment actual declared composition",
        )?;
        let mut output = Vec::with_capacity(SHARDS * ROWS_PER_SHARD);
        for shard in 0..SHARDS {
            let tensor = view
                .tensors()
                .tensor(shard as u16, "weight")
                .ok_or(CellErrorV1::Unavailable)?;
            require(
                tensor.dtype() == CellTensorDTypeV1::F32
                    && tensor.shape() == [ROWS_PER_SHARD as u64, COLUMNS as u64]
                    && tensor.byte_length() == (ROWS_PER_SHARD * COLUMNS * 4) as u64,
                "tensor experiment exact dense F32 geometry",
            )?;
            for row in 0..ROWS_PER_SHARD {
                require(
                    Instant::now() < deadline,
                    "tensor experiment bounded forward",
                )?;
                require(
                    !cancelled.load(Ordering::Acquire),
                    "tensor experiment forward cancellation",
                )?;
                let mut sum = 0f64;
                for column in 0..COLUMNS {
                    // The sole weight source is the original admitted tensor view.
                    let weight = tensor.read_f32((row * COLUMNS + column) as u64)?;
                    let input = input_numerator(column) as f64 / 16.0;
                    sum += f64::from(weight) * input;
                }
                output.push(sum);
            }
        }
        Ok(output)
    })??;
    let forward_ns = began.elapsed().as_nanos();
    require(
        values.len() == reference.len()
            && values
                .iter()
                .zip(reference)
                .all(|(actual, wanted)| actual.to_bits() == wanted.to_bits()),
        "tensor experiment all forward outputs equal independent integer reference",
    )?;
    let usage = ready.usage();
    Ok(json!({"status":"PASS_TYPED_BYTES_AND_FIXED_FORWARD_ONLY",
        "task":hex::encode(task),"snapshot_commitment":hex::encode(ready.commitment()),
        "outputs":values.len(),"weight_elements_read":SHARDS*ROWS_PER_SHARD*COLUMNS,
        "tensor_data_bytes":SHARDS*ROWS_PER_SHARD*COLUMNS*4,"output_sha256":output_digest(&values),
        "reference_sha256":output_digest(reference),"all_outputs_bitwise_equal":true,
        "prepare_ns":prepare_ns,"admission_ns":admission_ns,"forward_ns":forward_ns,
        "residency":{"unique_payload_bytes":usage.unique_payload_bytes,"unique_chunks":usage.unique_chunks,
            "resident_closures":usage.resident_closures,"chunk_references":usage.chunk_references},
        "numeric_semantics":"F32 stored weights; exact binary64 accumulation; integer reference / 16384",
        "production_loader":false,"host_runtime_inventory_complete":false,"final_use":false}))
}

struct Consumer<'a> {
    destination: &'a CellStoreV1,
    snapshot: &'a CellReleaseSnapshotV1,
    plan: &'a CellBep52ReleasePlanV2,
    addresses: &'a [SocketAddr],
    assignment: &'a [usize],
    reference: &'a [f64],
}

fn phase(
    receiver: &mut CellBep52ReleaseSessionV2<'_>,
    input: &Consumer<'_>,
    expected: &CellReleaseSnapshotLoaderContextV1<'_>,
    cohort: usize,
    warm: bool,
) -> CellResultV1<Value> {
    let began = Instant::now();
    println!(
        "TRNM_P2P_TENSOR_EVENT={}",
        json!({"event":"phase_begin","cohort":cohort,"warm":warm,
        "plan_commitment":hex::encode(input.plan.commitment())})
    );
    let before = receiver.usage().clone();
    let mut fetches = Vec::new();
    let policy = CellBep52StorageParallelismV1::new(1, CellBep52StorageRequestWindowV1::new(8)?)?;
    let fetch_began = Instant::now();
    let mut downloaded = 0u64;
    for (index, binding) in input.plan.bindings().iter().enumerate() {
        let endpoints = [input.addresses[input.assignment[index]]];
        let member_began = Instant::now();
        let report = receiver.fetch_member_parallel(
            input.destination,
            index,
            input.plan.commitment(),
            &expected.version,
            CellBep52ReleaseParallelPeersV1 {
                endpoints: &endpoints,
                local_peer_id: [b'R'; 20],
                policy,
            },
        )?;
        println!(
            "TRNM_P2P_TENSOR_EVENT={}",
            json!({"event":"member_fetch_returned","cohort":cohort,
            "warm":warm,"index":index,"downloaded_bytes":report.fetch.downloaded_bytes,
            "downloaded_chunks":report.fetch.downloaded_chunks,"cached_chunks":report.fetch.cached_chunks,
            "elapsed_ns":member_began.elapsed().as_nanos()})
        );
        let expected_download = if warm { 0 } else { binding.manifest().size() };
        let expected_cached = if warm {
            binding.manifest().chunks().len()
        } else {
            0
        };
        require(
            report.fetch.downloaded_bytes == expected_download
                && report.fetch.cached_chunks == expected_cached,
            "tensor experiment explicit cold/warm payload boundary",
        )?;
        if !warm {
            require(
                report.fetch.downloaded_chunks == binding.manifest().chunks().len(),
                "tensor experiment all unique chunks transferred",
            )?;
        }
        downloaded += report.fetch.downloaded_bytes;
        fetches.push(json!({"index":index,"source_index":input.assignment[index],
            "manifest_id":hex::encode(binding.manifest_id()),"downloaded_bytes":report.fetch.downloaded_bytes,
            "downloaded_chunks":report.fetch.downloaded_chunks,"cached_chunks":report.fetch.cached_chunks,
            "peak_active_peers":report.peak_active_peers,"peak_staged_payload_bytes":report.peak_staged_payload_bytes,
            "elapsed_ns":member_began.elapsed().as_nanos()}));
    }
    let fetch_ns = fetch_began.elapsed().as_nanos();
    let readback_began = Instant::now();
    let readback = receiver.verify_complete(
        input.destination,
        input.plan.commitment(),
        &expected.version,
    )?;
    let readback_ns = readback_began.elapsed().as_nanos();
    require(
        readback.commitment == input.snapshot.version().commitment()
            && readback.model_root == input.snapshot.version().model().id()
            && readback.environment_closure == input.snapshot.version().environment().id()
            && readback.manifests == 5
            && readback.payload_bytes == input.plan.payload_bytes()
            && readback.chunks == input.plan.chunks(),
        "tensor experiment complete readback identity",
    )?;
    let cancel = receiver.cancellation_handle();
    let task = [80 + (cohort * 2 + usize::from(warm)) as u8; 32];
    let loader = loader_and_forward(
        input.destination,
        input.snapshot,
        expected,
        task,
        receiver.deadline(),
        &cancel,
        input.reference,
    )?;
    println!(
        "TRNM_P2P_TENSOR_EVENT={}",
        json!({"event":"typed_consumer_returned","cohort":cohort,
        "warm":warm,"loader":loader})
    );
    let connections = receiver.usage().connection_attempts - before.connection_attempts;
    let received_bytes = receiver.usage().received_bytes - before.received_bytes;
    let sent_bytes = receiver.usage().sent_bytes - before.sent_bytes;
    require(
        connections == if warm { 0 } else { 5 },
        "tensor experiment exact phase connection count",
    )?;
    if warm {
        require(
            received_bytes == 0 && sent_bytes == 0,
            "tensor experiment warm phase has no transport",
        )?;
    }
    Ok(json!({"status":"PASS_COMPONENT_ONLY","cohort":cohort,
        "cache":if warm {"warm_verified_CAS_new_residency"} else {"fresh_destination_CAS_OS_cache_uncontrolled"},
        "downloaded_bytes":downloaded,"fetches":fetches,"connections":connections,
        "received_bytes":received_bytes,"sent_bytes":sent_bytes,"fetch_ns":fetch_ns,
        "readback_ns":readback_ns,"loader":loader,"pipeline_ns":began.elapsed().as_nanos(),
        "readback":{"manifests":readback.manifests,"payload_bytes":readback.payload_bytes,"chunks":readback.chunks,
            "commitment":hex::encode(readback.commitment)}}))
}

fn run_cohort(cohort: usize) -> CellResultV1<Value> {
    let began = Instant::now();
    let reference = reference_outputs();
    let (full_directory, full_store, snapshot) = tensor_fixture()?;
    // Preserve the original 30-second owner deadline and 5-second I/O timeout.
    // The fixture's creation time is separately recorded, never called network time.
    let fixture_ns = began.elapsed().as_nanos();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = tensor_plan(&full_store, &snapshot, deadline)?;
    require(
        plan.bindings().len() == 5
            && plan.payload_bytes() > (16 << 20)
            && plan.payload_bytes() < (17 << 20),
        "tensor experiment predeclared geometry",
    )?;
    let all_hashes: BTreeSet<_> = plan
        .bindings()
        .iter()
        .flat_map(|b| b.manifest().chunks().iter().map(|c| c.sha256))
        .collect();
    require(
        all_hashes.len() as u64 == plan.chunks(),
        "tensor experiment no duplicate-chunk shortcut",
    )?;
    let part0 = snapshot.version().model().closure().files()[0].manifest;
    let part1 = snapshot.version().model().closure().files()[1].manifest;
    let assignment: Vec<usize> = plan
        .bindings()
        .iter()
        .enumerate()
        .map(|(index, b)| {
            if b.manifest_id() == part0 {
                0
            } else if b.manifest_id() == part1 {
                1
            } else {
                index % 2
            }
        })
        .collect();
    let assigned: Vec<Vec<usize>> = (0..2)
        .map(|peer| (0..5).filter(|index| assignment[*index] == peer).collect())
        .collect();
    let directory = tempfile::tempdir()?;
    let mut paths = Vec::new();
    let mut inventories = Vec::new();
    for (peer, members) in assigned.iter().enumerate() {
        let path = directory.path().join(format!("source-{peer}.sqlite"));
        let store = CellStoreV1::open(&path, config())?;
        for index in members {
            let binding = &plan.bindings()[*index];
            for chunk in binding.manifest().chunks() {
                let bytes = full_store
                    .chunk_with_deadline(chunk.sha256, Some(deadline))?
                    .ok_or(CellErrorV1::Unavailable)?;
                store.put_chunk(chunk, &bytes)?;
            }
            store.put_manifest(binding.manifest_id(), &binding.manifest().encode())?;
        }
        inventories.push(inventory(&store, &plan, members, deadline)?);
        drop(store);
        paths.push(path);
    }
    let full_path = full_directory.path().to_path_buf();
    drop(full_store);
    full_directory.close()?;
    require(
        !full_path.exists(),
        "tensor experiment full fixture source removed before serving",
    )?;
    let destination = CellStoreV1::open(&directory.path().join("destination.sqlite"), config())?;
    let empty_inventory = inventory(&destination, &plan, &[], deadline)?;
    let listeners: Vec<_> = (0..2)
        .map(|_| {
            let listener = TcpListener::bind("127.0.0.1:0")?;
            listener.set_nonblocking(true)?;
            Ok(listener)
        })
        .collect::<io::Result<_>>()?;
    let addresses: Vec<_> = listeners
        .iter()
        .map(TcpListener::local_addr)
        .collect::<io::Result<_>>()?;
    let (model, environment) = tensor_owners(&snapshot);
    let expected = tensor_expected(&snapshot, &model, &environment);
    let operation = [120 + cohort as u8; 32];
    let mut receiver = CellBep52ReleaseSessionV2::new(
        operation,
        &plan,
        plan.commitment(),
        &expected.version,
        tensor_limits(&plan, deadline, 5),
    )?;
    let mut workers = Vec::new();
    for (peer_index, listener) in listeners.into_iter().enumerate() {
        let setup = Source {
            path: paths[peer_index].clone(),
            snapshot: snapshot.clone(),
            plan: plan.clone(),
            deadline,
            peer_index,
            assigned: assigned[peer_index].clone(),
            listener,
        };
        workers.push(thread::spawn(move || source_worker(setup)));
    }
    let setup_ns = began.elapsed().as_nanos();
    let input = Consumer {
        destination: &destination,
        snapshot: &snapshot,
        plan: &plan,
        addresses: &addresses,
        assignment: &assignment,
        reference: &reference,
    };
    let cold = phase(&mut receiver, &input, &expected, cohort, false);
    let cold_transport = receiver.usage().clone();
    let join_began = Instant::now();
    let sources: Vec<_> = workers
        .into_iter()
        .enumerate()
        .map(|(peer, worker)| match worker.join() {
            Ok(Ok(value)) => value,
            Ok(Err(error)) => json!({"peer_index":peer,"status":"FAIL","error":error.to_string()}),
            Err(_) => json!({"peer_index":peer,"status":"FAIL","error":"source thread panicked"}),
        })
        .collect();
    let join_ns = join_began.elapsed().as_nanos();
    let sources_pass = sources.iter().all(|v| v["status"] == "PASS");
    let source_sent: u64 = sources
        .iter()
        .map(|v| v["transport"]["sent_bytes"].as_u64().unwrap_or(0))
        .sum();
    let source_received: u64 = sources
        .iter()
        .map(|v| v["transport"]["received_bytes"].as_u64().unwrap_or(0))
        .sum();
    let wire_matches = source_sent == cold_transport.received_bytes
        && source_received == cold_transport.sent_bytes;
    // Source threads/listeners have terminated before the warm phase.
    let warm = if cold.is_ok() && sources_pass {
        Some(phase(&mut receiver, &input, &expected, cohort, true))
    } else {
        None
    };
    let final_inventory = inventory(&destination, &plan, &(0..5).collect::<Vec<_>>(), deadline);
    let passed = cold.is_ok()
        && warm.as_ref().is_some_and(Result::is_ok)
        && sources_pass
        && wire_matches
        && final_inventory.is_ok()
        && receiver.operation_id() == operation
        && receiver.deadline() == deadline
        && receiver.readback_usage().attempts == 2
        && receiver.readback_usage().completed == 2
        && receiver.usage().refused_connections == 0
        && receiver.refusals().is_empty();
    let mut out = json!({"schema":"trnm-p2p-tensor-consumer-positive-v1","source_commit":SOURCE_COMMIT,
        "status":if passed {"PASS_COMPONENT_ONLY"} else {"FAIL"},"cohort":cohort,
        "payload_bytes":plan.payload_bytes(),"members":5,"chunks":plan.chunks(),
        "tensor_data_bytes":SHARDS*ROWS_PER_SHARD*COLUMNS*4,"source_count":2,"window":8,
        "member_parallelism":1,"members_fetched_sequentially":true,
        "plan_commitment":hex::encode(plan.commitment()),"snapshot_commitment":hex::encode(snapshot.commitment()),
        "version_commitment":hex::encode(snapshot.version().commitment()),"reference_sha256":output_digest(&reference)});
    out["fixture_ns"] = json!(fixture_ns);
    out["setup_total_including_fixture_ns"] = json!(setup_ns);
    out["source_join_ns"] = json!(join_ns);
    out["overall_ns"] = json!(began.elapsed().as_nanos());
    out["assigned_indices"] = json!(assigned);
    out["source_inventories"] = json!(inventories);
    out["initial_destination_inventory"] = empty_inventory;
    out["full_fixture_removed_before_serving"] = json!(!full_path.exists());
    out["cold"] = match cold {
        Ok(value) => value,
        Err(error) => json!({"status":"FAIL","error":error.to_string()}),
    };
    out["warm"] = match warm {
        Some(Ok(value)) => value,
        Some(Err(error)) => json!({"status":"FAIL","error":error.to_string()}),
        None => json!({"status":"NOT_RUN","reason":"cold phase or source did not complete"}),
    };
    out["sources"] = json!(sources);
    out["source_threads_terminal_before_warm"] = json!(true);
    out["wire_counts_match"] = json!(wire_matches);
    out["receiver_usage"] = transport(receiver.usage());
    out["original_receiver_owner_unchanged"] =
        json!(receiver.operation_id() == operation && receiver.deadline() == deadline);
    out["readback_usage"] = json!({"attempts":receiver.readback_usage().attempts,
        "completed":receiver.readback_usage().completed,"reserved_bytes":receiver.readback_usage().reserved_bytes,
        "reserved_chunks":receiver.readback_usage().reserved_chunks});
    out["final_inventory"] = match final_inventory {
        Ok(value) => value,
        Err(error) => json!({"verified":false,"error":error.to_string()}),
    };
    out["limits"] = json!({"owner_deadline_seconds":30,"request_timeout_seconds":5,"connections":5,
        "received_bytes":64<<20,"sent_bytes":64<<20,"messages":16384,"readback_attempts":2,
        "resident_bytes":32<<20,"resident_closures":2,"resident_chunk_references":128,
        "residency_semantics":"retained payload and reference limits, not process RSS"});
    out["claims"] = json!({"synthetic_deterministic_dense_weights":true,"full_tensor_payload_consumed":passed,
        "same_host_loopback":true,"independent_admins":false,"wan":false,"dht":false,
        "partial_chunk_sources":false,"real_llm":false,"hepta_runtime_loader":false,
        "final_use":false,"learning_benefit":false,"production":false});
    Ok(out)
}

#[test]
fn c2_tensor_loader_cold_warm_three_repetitions() {
    let mut all_passed = true;
    for cohort in 1..=3 {
        let result=run_cohort(cohort).unwrap_or_else(|error|json!({
            "schema":"trnm-p2p-tensor-consumer-positive-v1","source_commit":SOURCE_COMMIT,
            "cohort":cohort,"status":"FAIL","setup_error":error.to_string(),
            "claims":{"full_tensor_payload_consumed":false,"production":false,"final_use":false,
                "real_llm":false,"hepta_runtime_loader":false,"learning_benefit":false,"wan":false}}));
        all_passed &= result["status"] == "PASS_COMPONENT_ONLY";
        println!("TRNM_P2P_TENSOR_RESULT={result}");
    }
    assert!(
        all_passed,
        "one or more predeclared normal tensor-consumer cohorts did not complete"
    );
}

// Generated comparison child. The parent helpers are the pinned positive
// experiment; A invokes its original run_cohort without transport changes.
mod comparison {
    use super::*;
    use crate::cell::{CellBep52ReleaseMemberScheduleV1, CellBep52ReleaseScheduledMemberV1};

    const ORIGINAL_POSITIVE_SHA256: &str =
        "40a17bf0e1b8d0165528182285837f948247baf049331922745d6f2084924adf";
    const OVERLAY_IMPLEMENTATION_SHA256: &str =
        "6bd06da4afb8bb7e01fb17b9d9e43ab99ad0cca1410edda2b8d2829c9c2673f4";

    fn phase_scheduled(
        receiver: &mut CellBep52ReleaseSessionV2<'_>,
        input: &Consumer<'_>,
        expected: &CellReleaseSnapshotLoaderContextV1<'_>,
        cohort: usize,
        warm: bool,
    ) -> CellResultV1<Value> {
        let began = Instant::now();
        println!(
            "TRNM_P2P_TENSOR_EVENT={}",
            json!({"event":"phase_begin","cohort":cohort,"warm":warm,
        "plan_commitment":hex::encode(input.plan.commitment())})
        );
        let before = receiver.usage().clone();
        let mut fetches = Vec::new();
        let policy =
            CellBep52StorageParallelismV1::new(1, CellBep52StorageRequestWindowV1::new(8)?)?;
        let fetch_began = Instant::now();
        let mut downloaded = 0u64;
        let endpoints: Vec<_> = input
            .assignment
            .iter()
            .map(|peer| [input.addresses[*peer]])
            .collect();
        let selections: Vec<_> = input
            .plan
            .bindings()
            .iter()
            .enumerate()
            .map(|(index, _)| CellBep52ReleaseScheduledMemberV1 {
                index,
                peers: CellBep52ReleaseParallelPeersV1 {
                    endpoints: &endpoints[index],
                    local_peer_id: [b'R'; 20],
                    policy,
                },
            })
            .collect();
        let scheduled = receiver.fetch_members_scheduled(
            input.destination,
            input.plan.commitment(),
            &expected.version,
            &selections,
            CellBep52ReleaseMemberScheduleV1::new(2, 2, 4 << 20)?,
        )?;
        // Batch return reports completed per-member intervals; it does not claim
        // these records were emitted at each member's actual completion instant.
        let schedule_report = json!({"peak_active_members":scheduled.peak_active_members,
        "peak_reserved_peers":scheduled.peak_reserved_peers,
        "peak_active_peers":scheduled.peak_active_peers,
        "peak_staged_payload_bytes":scheduled.peak_staged_payload_bytes,
        "completion_order":scheduled.completion_order,"idle_polls":scheduled.idle_polls,
        "maximum_members":2,"maximum_reserved_peers":2,"maximum_staged_payload_bytes":4<<20,
        "staging_semantics":"all concurrent private unverified chunk payloads; not process RSS",
        "member_time_semantics":"overlapping intervals including preparation and verification"});
        require(
            scheduled.members.len() == input.plan.bindings().len()
                && scheduled.peak_staged_payload_bytes <= 4 << 20,
            "tensor experiment complete scheduled reports and original staging cap",
        )?;
        for member in scheduled.members {
            let index = member.index;
            let binding = &input.plan.bindings()[index];
            let report = member.report;
            println!(
                "TRNM_P2P_TENSOR_EVENT={}",
                json!({"event":"member_fetch_batch_reported","cohort":cohort,
            "warm":warm,"index":index,"downloaded_bytes":report.fetch.downloaded_bytes,
            "downloaded_chunks":report.fetch.downloaded_chunks,"cached_chunks":report.fetch.cached_chunks,
            "elapsed_ns":member.elapsed.as_nanos()})
            );
            let expected_download = if warm { 0 } else { binding.manifest().size() };
            let expected_cached = if warm {
                binding.manifest().chunks().len()
            } else {
                0
            };
            require(
                report.fetch.downloaded_bytes == expected_download
                    && report.fetch.cached_chunks == expected_cached,
                "tensor experiment explicit cold/warm payload boundary",
            )?;
            if !warm {
                require(
                    report.fetch.downloaded_chunks == binding.manifest().chunks().len(),
                    "tensor experiment all unique chunks transferred",
                )?;
            }
            downloaded += report.fetch.downloaded_bytes;
            fetches.push(json!({"index":index,"source_index":input.assignment[index],
            "manifest_id":hex::encode(binding.manifest_id()),"downloaded_bytes":report.fetch.downloaded_bytes,
            "downloaded_chunks":report.fetch.downloaded_chunks,"cached_chunks":report.fetch.cached_chunks,
            "peak_active_peers":report.peak_active_peers,"peak_staged_payload_bytes":report.peak_staged_payload_bytes,
            "elapsed_ns":member.elapsed.as_nanos()}));
        }
        let fetch_ns = fetch_began.elapsed().as_nanos();
        let readback_began = Instant::now();
        let readback = receiver.verify_complete(
            input.destination,
            input.plan.commitment(),
            &expected.version,
        )?;
        let readback_ns = readback_began.elapsed().as_nanos();
        require(
            readback.commitment == input.snapshot.version().commitment()
                && readback.model_root == input.snapshot.version().model().id()
                && readback.environment_closure == input.snapshot.version().environment().id()
                && readback.manifests == 5
                && readback.payload_bytes == input.plan.payload_bytes()
                && readback.chunks == input.plan.chunks(),
            "tensor experiment complete readback identity",
        )?;
        let cancel = receiver.cancellation_handle();
        let task = [80 + (cohort * 2 + usize::from(warm)) as u8; 32];
        let loader = loader_and_forward(
            input.destination,
            input.snapshot,
            expected,
            task,
            receiver.deadline(),
            &cancel,
            input.reference,
        )?;
        println!(
            "TRNM_P2P_TENSOR_EVENT={}",
            json!({"event":"typed_consumer_returned","cohort":cohort,
        "warm":warm,"loader":loader})
        );
        let connections = receiver.usage().connection_attempts - before.connection_attempts;
        let received_bytes = receiver.usage().received_bytes - before.received_bytes;
        let sent_bytes = receiver.usage().sent_bytes - before.sent_bytes;
        require(
            connections == if warm { 0 } else { 5 },
            "tensor experiment exact phase connection count",
        )?;
        if warm {
            require(
                received_bytes == 0 && sent_bytes == 0,
                "tensor experiment warm phase has no transport",
            )?;
        }
        Ok(json!({"status":"PASS_COMPONENT_ONLY","cohort":cohort,
        "cache":if warm {"warm_verified_CAS_new_residency"} else {"fresh_destination_CAS_OS_cache_uncontrolled"},
        "schedule":schedule_report,"downloaded_bytes":downloaded,"fetches":fetches,"connections":connections,
        "received_bytes":received_bytes,"sent_bytes":sent_bytes,"fetch_ns":fetch_ns,
        "readback_ns":readback_ns,"loader":loader,"pipeline_ns":began.elapsed().as_nanos(),
        "readback":{"manifests":readback.manifests,"payload_bytes":readback.payload_bytes,"chunks":readback.chunks,
            "commitment":hex::encode(readback.commitment)}}))
    }

    fn run_scheduled_cohort(cohort: usize) -> CellResultV1<Value> {
        let began = Instant::now();
        let reference = reference_outputs();
        let (full_directory, full_store, snapshot) = tensor_fixture()?;
        // Preserve the original 30-second owner deadline and 5-second I/O timeout.
        // The fixture's creation time is separately recorded, never called network time.
        let fixture_ns = began.elapsed().as_nanos();
        let deadline = Instant::now() + Duration::from_secs(30);
        let plan = tensor_plan(&full_store, &snapshot, deadline)?;
        require(
            plan.bindings().len() == 5
                && plan.payload_bytes() > (16 << 20)
                && plan.payload_bytes() < (17 << 20),
            "tensor experiment predeclared geometry",
        )?;
        let all_hashes: BTreeSet<_> = plan
            .bindings()
            .iter()
            .flat_map(|b| b.manifest().chunks().iter().map(|c| c.sha256))
            .collect();
        require(
            all_hashes.len() as u64 == plan.chunks(),
            "tensor experiment no duplicate-chunk shortcut",
        )?;
        let part0 = snapshot.version().model().closure().files()[0].manifest;
        let part1 = snapshot.version().model().closure().files()[1].manifest;
        let assignment: Vec<usize> = plan
            .bindings()
            .iter()
            .enumerate()
            .map(|(index, b)| {
                if b.manifest_id() == part0 {
                    0
                } else if b.manifest_id() == part1 {
                    1
                } else {
                    index % 2
                }
            })
            .collect();
        let assigned: Vec<Vec<usize>> = (0..2)
            .map(|peer| (0..5).filter(|index| assignment[*index] == peer).collect())
            .collect();
        let directory = tempfile::tempdir()?;
        let mut paths = Vec::new();
        let mut inventories = Vec::new();
        for (peer, members) in assigned.iter().enumerate() {
            let path = directory.path().join(format!("source-{peer}.sqlite"));
            let store = CellStoreV1::open(&path, config())?;
            for index in members {
                let binding = &plan.bindings()[*index];
                for chunk in binding.manifest().chunks() {
                    let bytes = full_store
                        .chunk_with_deadline(chunk.sha256, Some(deadline))?
                        .ok_or(CellErrorV1::Unavailable)?;
                    store.put_chunk(chunk, &bytes)?;
                }
                store.put_manifest(binding.manifest_id(), &binding.manifest().encode())?;
            }
            inventories.push(inventory(&store, &plan, members, deadline)?);
            drop(store);
            paths.push(path);
        }
        let full_path = full_directory.path().to_path_buf();
        drop(full_store);
        full_directory.close()?;
        require(
            !full_path.exists(),
            "tensor experiment full fixture source removed before serving",
        )?;
        let destination =
            CellStoreV1::open(&directory.path().join("destination.sqlite"), config())?;
        let empty_inventory = inventory(&destination, &plan, &[], deadline)?;
        let listeners: Vec<_> = (0..2)
            .map(|_| {
                let listener = TcpListener::bind("127.0.0.1:0")?;
                listener.set_nonblocking(true)?;
                Ok(listener)
            })
            .collect::<io::Result<_>>()?;
        let addresses: Vec<_> = listeners
            .iter()
            .map(TcpListener::local_addr)
            .collect::<io::Result<_>>()?;
        let (model, environment) = tensor_owners(&snapshot);
        let expected = tensor_expected(&snapshot, &model, &environment);
        let operation = [120 + cohort as u8; 32];
        let mut receiver = CellBep52ReleaseSessionV2::new(
            operation,
            &plan,
            plan.commitment(),
            &expected.version,
            tensor_limits(&plan, deadline, 5),
        )?;
        let mut workers = Vec::new();
        for (peer_index, listener) in listeners.into_iter().enumerate() {
            let setup = Source {
                path: paths[peer_index].clone(),
                snapshot: snapshot.clone(),
                plan: plan.clone(),
                deadline,
                peer_index,
                assigned: assigned[peer_index].clone(),
                listener,
            };
            workers.push(thread::spawn(move || source_worker(setup)));
        }
        let setup_ns = began.elapsed().as_nanos();
        let input = Consumer {
            destination: &destination,
            snapshot: &snapshot,
            plan: &plan,
            addresses: &addresses,
            assignment: &assignment,
            reference: &reference,
        };
        let cold = phase_scheduled(&mut receiver, &input, &expected, cohort, false);
        let cold_transport = receiver.usage().clone();
        let join_began = Instant::now();
        let sources: Vec<_> = workers
            .into_iter()
            .enumerate()
            .map(|(peer, worker)| match worker.join() {
                Ok(Ok(value)) => value,
                Ok(Err(error)) => {
                    json!({"peer_index":peer,"status":"FAIL","error":error.to_string()})
                }
                Err(_) => {
                    json!({"peer_index":peer,"status":"FAIL","error":"source thread panicked"})
                }
            })
            .collect();
        let join_ns = join_began.elapsed().as_nanos();
        let sources_pass = sources.iter().all(|v| v["status"] == "PASS");
        let source_sent: u64 = sources
            .iter()
            .map(|v| v["transport"]["sent_bytes"].as_u64().unwrap_or(0))
            .sum();
        let source_received: u64 = sources
            .iter()
            .map(|v| v["transport"]["received_bytes"].as_u64().unwrap_or(0))
            .sum();
        let wire_matches = source_sent == cold_transport.received_bytes
            && source_received == cold_transport.sent_bytes;
        // Source threads/listeners have terminated before the warm phase.
        let warm = if cold.is_ok() && sources_pass {
            Some(phase_scheduled(
                &mut receiver,
                &input,
                &expected,
                cohort,
                true,
            ))
        } else {
            None
        };
        let final_inventory = inventory(&destination, &plan, &(0..5).collect::<Vec<_>>(), deadline);
        let passed = cold.is_ok()
            && warm.as_ref().is_some_and(Result::is_ok)
            && sources_pass
            && wire_matches
            && final_inventory.is_ok()
            && receiver.operation_id() == operation
            && receiver.deadline() == deadline
            && receiver.readback_usage().attempts == 2
            && receiver.readback_usage().completed == 2
            && receiver.usage().refused_connections == 0
            && receiver.refusals().is_empty();
        let mut out = json!({"schema":"trnm-p2p-tensor-consumer-positive-v1","source_commit":SOURCE_COMMIT,
        "status":if passed {"PASS_COMPONENT_ONLY"} else {"FAIL"},"cohort":cohort,
        "payload_bytes":plan.payload_bytes(),"members":5,"chunks":plan.chunks(),
        "tensor_data_bytes":SHARDS*ROWS_PER_SHARD*COLUMNS*4,"source_count":2,"window":8,
        "member_parallelism":2,"members_fetched_sequentially":false,
        "plan_commitment":hex::encode(plan.commitment()),"snapshot_commitment":hex::encode(snapshot.commitment()),
        "version_commitment":hex::encode(snapshot.version().commitment()),"reference_sha256":output_digest(&reference)});
        out["fixture_ns"] = json!(fixture_ns);
        out["setup_total_including_fixture_ns"] = json!(setup_ns);
        out["source_join_ns"] = json!(join_ns);
        out["overall_ns"] = json!(began.elapsed().as_nanos());
        out["assigned_indices"] = json!(assigned);
        out["source_inventories"] = json!(inventories);
        out["initial_destination_inventory"] = empty_inventory;
        out["full_fixture_removed_before_serving"] = json!(!full_path.exists());
        out["cold"] = match cold {
            Ok(value) => value,
            Err(error) => json!({"status":"FAIL","error":error.to_string()}),
        };
        out["warm"] = match warm {
            Some(Ok(value)) => value,
            Some(Err(error)) => json!({"status":"FAIL","error":error.to_string()}),
            None => json!({"status":"NOT_RUN","reason":"cold phase or source did not complete"}),
        };
        out["sources"] = json!(sources);
        out["source_threads_terminal_before_warm"] = json!(true);
        out["wire_counts_match"] = json!(wire_matches);
        out["receiver_usage"] = transport(receiver.usage());
        out["original_receiver_owner_unchanged"] =
            json!(receiver.operation_id() == operation && receiver.deadline() == deadline);
        out["readback_usage"] = json!({"attempts":receiver.readback_usage().attempts,
        "completed":receiver.readback_usage().completed,"reserved_bytes":receiver.readback_usage().reserved_bytes,
        "reserved_chunks":receiver.readback_usage().reserved_chunks});
        out["final_inventory"] = match final_inventory {
            Ok(value) => value,
            Err(error) => json!({"verified":false,"error":error.to_string()}),
        };
        out["limits"] = json!({"owner_deadline_seconds":30,"request_timeout_seconds":5,"connections":5,
        "received_bytes":64<<20,"sent_bytes":64<<20,"messages":16384,"readback_attempts":2,
        "resident_bytes":32<<20,"resident_closures":2,"resident_chunk_references":128,
        "residency_semantics":"retained payload and reference limits, not process RSS"});
        out["claims"] = json!({"synthetic_deterministic_dense_weights":true,"full_tensor_payload_consumed":passed,
        "same_host_loopback":true,"independent_admins":false,"wan":false,"dht":false,
        "partial_chunk_sources":false,"real_llm":false,"hepta_runtime_loader":false,
        "final_use":false,"learning_benefit":false,"production":false});
        Ok(out)
    }

    fn trial(pair: usize, order: usize, cohort: usize, candidate: bool) -> Value {
        let mode = if candidate {
            "B_bounded_members"
        } else {
            "A_original_serial_members"
        };
        println!(
            "TRNM_MEMBER_AB_TRIAL_BEGIN={}",
            json!({"pair":pair,"order":order,
        "trial":cohort,"mode":mode,"expected_pairs":6,"expected_trials":12})
        );
        let attempted = std::panic::catch_unwind(|| {
            if candidate {
                run_scheduled_cohort(cohort)
            } else {
                super::run_cohort(cohort)
            }
        });
        let failure = |error: String| {
            json!({"status":"FAIL","cohort":cohort,
        "error":error,"claims":{"full_tensor_payload_consumed":false,
            "production":false,"final_use":false,"real_llm":false,
            "hepta_runtime_loader":false,"learning_benefit":false,"wan":false}})
        };
        let mut result = match attempted {
            Ok(Ok(value)) => value,
            Ok(Err(error)) => failure(error.to_string()),
            Err(_) => failure("trial panicked; see preserved native stderr".into()),
        };
        result["comparison"] = json!({"schema":"trnm-member-schedule-ab-v1",
        "pair":pair,"order":order,"trial":cohort,"mode":mode,
        "original_positive_sha256":ORIGINAL_POSITIVE_SHA256,
        "overlay_implementation_sha256":OVERLAY_IMPLEMENTATION_SHA256,
        "same_binary_control":true,"global_payload_staging_limit":4<<20,
        "global_active_member_limit":if candidate {2} else {1},
        "global_reserved_peer_limit":if candidate {2} else {1},
        "member_peer_limit":1,"request_window":8,
        "cache_semantics":"fresh independent CAS per trial; OS cache uncontrolled",
        "claims":{"performance_proven":false,"wan":false,"production":false}});
        println!("TRNM_MEMBER_AB_RESULT={result}");
        result
    }

    fn equal_pair_inputs(a: &Value, b: &Value) -> bool {
        let keys = [
            "source_commit",
            "payload_bytes",
            "members",
            "chunks",
            "tensor_data_bytes",
            "source_count",
            "window",
            "plan_commitment",
            "snapshot_commitment",
            "version_commitment",
            "reference_sha256",
            "assigned_indices",
            "source_inventories",
            "initial_destination_inventory",
            "limits",
        ];
        keys.iter()
            .all(|key| !a[*key].is_null() && a[*key] == b[*key])
    }

    fn equal_pair_outputs(a: &Value, b: &Value) -> bool {
        let phases = ["cold", "warm"];
        phases.iter().all(|phase| {
            let left = &a[*phase];
            let right = &b[*phase];
            left["status"] == "PASS_COMPONENT_ONLY"
                && right["status"] == "PASS_COMPONENT_ONLY"
                && [
                    "downloaded_bytes",
                    "connections",
                    "received_bytes",
                    "sent_bytes",
                    "readback",
                ]
                .iter()
                .all(|key| left[*key] == right[*key])
                && [
                    "outputs",
                    "weight_elements_read",
                    "tensor_data_bytes",
                    "output_sha256",
                    "reference_sha256",
                    "all_outputs_bitwise_equal",
                    "residency",
                ]
                .iter()
                .all(|key| {
                    !left["loader"][*key].is_null() && left["loader"][*key] == right["loader"][*key]
                })
        }) && a["receiver_usage"] == b["receiver_usage"]
            && a["readback_usage"] == b["readback_usage"]
            && a["final_inventory"] == b["final_inventory"]
    }

    #[test]
    fn bounded_members_six_alternating_ab_ba_pairs() {
        let mut all_passed = true;
        let mut observed = Vec::new();
        for pair in 1..=6 {
            let candidate_first = pair % 2 == 0;
            let first = trial(pair, 1, 2 * pair - 1, candidate_first);
            let second = trial(pair, 2, 2 * pair, !candidate_first);
            let (a, b) = if candidate_first {
                (&second, &first)
            } else {
                (&first, &second)
            };
            let passed =
                a["status"] == "PASS_COMPONENT_ONLY" && b["status"] == "PASS_COMPONENT_ONLY";
            let equal_inputs = equal_pair_inputs(a, b);
            let equal_outputs = equal_pair_outputs(a, b);
            let concurrent = b["cold"]["schedule"]["peak_active_members"] == 2
                && b["cold"]["schedule"]["peak_reserved_peers"] == 2
                && b["cold"]["schedule"]["peak_active_peers"] == 2
                && b["cold"]["schedule"]["peak_staged_payload_bytes"]
                    .as_u64()
                    .is_some_and(|value| value <= 4 << 20)
                && b["warm"]["schedule"]["peak_active_members"] == 0
                && b["warm"]["schedule"]["peak_staged_payload_bytes"] == 0;
            let correct = passed && equal_inputs && equal_outputs && concurrent;
            all_passed &= correct;
            let result = json!({"schema":"trnm-member-schedule-ab-pair-v1","pair":pair,
            "order":if candidate_first {"BA"} else {"AB"},
            "status":if correct {"PASS_COMPONENT_CORRECTNESS_ONLY"} else {"FAIL"},
            "both_trials_pass":passed,"equal_fixture_and_limits":equal_inputs,
            "equal_wire_complete_version_and_output":equal_outputs,
            "candidate_observed_bounded_overlap":concurrent,
            "a_cold_fetch_ns":a["cold"]["fetch_ns"],"b_cold_fetch_ns":b["cold"]["fetch_ns"],
            "a_cold_pipeline_ns":a["cold"]["pipeline_ns"],"b_cold_pipeline_ns":b["cold"]["pipeline_ns"],
            "a_warm_pipeline_ns":a["warm"]["pipeline_ns"],"b_warm_pipeline_ns":b["warm"]["pipeline_ns"],
            "performance_acceptance_evaluated_externally":true,"production":false});
            println!("TRNM_MEMBER_AB_PAIR={result}");
            observed.push(result);
        }
        println!(
            "TRNM_MEMBER_AB_SUMMARY={}",
            json!({"expected_pairs":6,"expected_trials":12,
        "observed_pairs":observed.len(),"all_correct":all_passed,
        "pairs":observed,"performance_proven":false,"production":false})
        );
        assert!(all_passed,"one or more preregistered pairs failed correctness or overlap; all attempted pairs retained");
    }
}
