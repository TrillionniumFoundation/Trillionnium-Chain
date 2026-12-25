//! Ordinary positive successor for selected-guard verified encoded-byte memo.
//! Same five normal windows and unchanged logical reservations as the executed
//! parent. Backend counters are new observations, never budget refunds.
//! Explicit reconstruction after an un-frozen draft was lost. Not an original
//! recovery, runtime attestation, large-model benchmark or authorization grant.
use std::{
    collections::BTreeSet,
    error::Error,
    fs::{self, DirBuilder, OpenOptions},
    io::Write,
    os::unix::fs::{DirBuilderExt, OpenOptionsExt},
    path::{Path, PathBuf},
    sync::atomic::AtomicBool,
    time::{Duration, Instant},
};

use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use trnm_data_availability::cell::quantized_window_selected_memo_v1::*;
use trnm_data_availability::cell::*;

type FixtureResult<T> = Result<T, Box<dyn Error>>;
const Q4_GROUPS: usize = 832;
const Q4_LEFT: usize = 820;
const Q8_GROUPS: usize = 4;
const CHUNK: u32 = 16_384;
const ENVIRONMENT: &[u8] =
    b"Synthetic fixture Configuration data. No runtime-closure attestation.\n";
const REQUESTS: [(u16, u64, u32, u64, u64); 5] = [
    (0, 818, 4, 3, 16_640),
    (1, 0, 4, 1, 144),
    (0, 0, 832, 3, 16_640),
    (0, 819, 1, 2, 16_400),
    (0, 820, 12, 1, 240),
];
// Expected successful Store calls/bytes and memo hits at logical reservation
// boundaries. These are acceptance targets, not pre-recorded measurements.
const EXPECTED_BACKEND: [(u64, u64, u64); 5] =
    [(3, 16_640, 0), (1, 144, 0), (0, 0, 3), (0, 0, 2), (0, 0, 1)];

fn ensure(value: bool, label: &'static str) -> CellResultV1<()> {
    if value {
        Ok(())
    } else {
        Err(CellErrorV1::Invalid(label))
    }
}
fn digest(bytes: &[u8]) -> [u8; 32] {
    Sha256::digest(bytes).into()
}
fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect::<String>()
}
fn directory(path: &Path) -> FixtureResult<()> {
    DirBuilder::new().mode(0o700).create(path)?;
    Ok(())
}
fn write_new(path: &Path, bytes: &[u8]) -> FixtureResult<Value> {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    Ok(json!({"path":path,"bytes":bytes.len(),"sha256":hex(&digest(bytes))}))
}
fn write_json(path: &Path, value: &Value) -> FixtureResult<Value> {
    let mut bytes = serde_json::to_vec_pretty(value)?;
    bytes.push(b'\n');
    write_new(path, &bytes)
}
fn f32_bytes(values: &[f32]) -> Vec<u8> {
    values.iter().flat_map(|v| v.to_le_bytes()).collect()
}
fn q4_scale(group: usize) -> f32 {
    [0.25, 0.5, 1.0, 2.0][group % 4]
}
fn q8_scale(group: usize) -> f32 {
    [0.125, 0.25, 0.5, 1.0][group % 4]
}
fn q4_code(group: usize, element: usize) -> i32 {
    ((3 * group + 5 * element) % 16) as i32 - 8
}
fn q8_code(group: usize, element: usize) -> i32 {
    ((17 * group + 11 * element) % 256) as i32 - 128
}
fn quantize_q4() -> CellResultV1<(Vec<u8>, Vec<f32>)> {
    let mut encoded = Vec::with_capacity(Q4_GROUPS * 20);
    let mut original = Vec::with_capacity(Q4_GROUPS * 32);
    for group in 0..Q4_GROUPS {
        let scale = q4_scale(group);
        encoded.extend_from_slice(&scale.to_le_bytes());
        let mut packed = [0_u8; 16];
        for element in 0..32 {
            let value = scale * q4_code(group, element) as f32;
            let quantized = (value / scale).round() as i32;
            ensure(
                (-8..=7).contains(&quantized) && quantized == q4_code(group, element),
                "fixture normal Q4 quantization",
            )?;
            packed[element / 2] |= ((quantized & 15) as u8) << ((element % 2) * 4);
            original.push(value);
        }
        encoded.extend_from_slice(&packed);
    }
    Ok((encoded, original))
}
fn quantize_q8() -> CellResultV1<(Vec<u8>, Vec<f32>)> {
    let mut encoded = Vec::with_capacity(Q8_GROUPS * 36);
    let mut original = Vec::with_capacity(Q8_GROUPS * 32);
    for group in 0..Q8_GROUPS {
        let scale = q8_scale(group);
        encoded.extend_from_slice(&scale.to_le_bytes());
        for element in 0..32 {
            let value = scale * q8_code(group, element) as f32;
            let quantized = (value / scale).round() as i32;
            ensure(
                (-128..=127).contains(&quantized) && quantized == q8_code(group, element),
                "fixture normal Q8 quantization",
            )?;
            encoded.push(quantized as i8 as u8);
            original.push(value);
        }
    }
    Ok((encoded, original))
}
fn roster() -> Vec<QuantizedTensorResearchV1> {
    vec![
        QuantizedTensorResearchV1 {
            name: "a_q4_weight".to_owned(),
            shape: vec![Q4_GROUPS as u64, 32],
            encoding: QuantizedEncodingResearchV1::Q4SymmetricGroup32ScaleF32Le,
            parts: vec![
                QuantizedTensorPartResearchV1 {
                    file_index: 0,
                    first_group: 0,
                    group_count: Q4_LEFT as u64,
                    byte_offset: 0,
                },
                QuantizedTensorPartResearchV1 {
                    file_index: 1,
                    first_group: Q4_LEFT as u64,
                    group_count: (Q4_GROUPS - Q4_LEFT) as u64,
                    byte_offset: 0,
                },
            ],
        },
        QuantizedTensorResearchV1 {
            name: "b_q8_weight".to_owned(),
            shape: vec![Q8_GROUPS as u64, 32],
            encoding: QuantizedEncodingResearchV1::Q8SymmetricGroup32ScaleF32Le,
            parts: vec![QuantizedTensorPartResearchV1 {
                file_index: 2,
                first_group: 0,
                group_count: Q8_GROUPS as u64,
                byte_offset: 0,
            }],
        },
    ]
}
fn context(layout: [u8; 32], runtime: [u8; 32]) -> CellContextV1 {
    CellContextV1 {
        family: "trnm-qw-positive-research-v2".to_owned(),
        base: digest(b"QW fixture base"),
        parent: digest(b"QW fixture origin"),
        tokenizer: digest(b"QW fixture no tokenizer execution"),
        layout,
        runtime,
    }
}
fn entry(name: &str, role: CellFileRoleV1, manifest: &CellManifestV1) -> CellClosureFileV1 {
    CellClosureFileV1 {
        path: name.to_owned(),
        role,
        manifest: manifest.id(),
        payload_sha256: manifest.payload_sha256(),
        payload_bytes: manifest.size(),
        dependencies: Vec::new(),
    }
}
fn loader(closure: &CellReleaseClosureV1, manifests: &[CellManifestV1]) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles: closure
            .files()
            .iter()
            .map(|f| f.role)
            .collect::<BTreeSet<_>>()
            .into_iter()
            .collect(),
        max_payload_bytes: closure.files().iter().map(|f| f.payload_bytes).sum(),
        max_chunks: manifests
            .iter()
            .filter(|m| closure.release().cells().binary_search(&m.id()).is_ok())
            .map(|m| m.chunks().len() as u64)
            .sum(),
    }
}
fn execution() -> CellExecutionBoundaryV1 {
    CellExecutionBoundaryV1 {
        network: digest(b"synthetic fixture network"),
        consensus: digest(b"synthetic fixture consensus"),
        fees: digest(b"synthetic fixture fees"),
        root_authority: digest(b"synthetic fixture root"),
        node_software: digest(b"synthetic fixture software, not an attestation"),
        protocol_configuration: digest(b"synthetic fixture protocol"),
    }
}

fn run(out: &Path) -> FixtureResult<Value> {
    ensure(out.is_absolute(), "fixture absolute output")?;
    directory(out)?;
    let started = Instant::now();
    let inputs = out.join("inputs");
    let outputs = out.join("outputs");
    directory(&inputs)?;
    directory(&outputs)?;
    let (q4, original_q4) = quantize_q4()?;
    let (q8, original_q8) = quantize_q8()?;
    let q4a = &q4[..Q4_LEFT * 20];
    let q4b = &q4[Q4_LEFT * 20..];
    ensure(
        (q4a.len(), q4b.len(), q8.len()) == (16_400, 240, 144),
        "fixture model sizes",
    )?;
    let files = [
        ("model-q4-a.bin", q4a),
        ("model-q4-b.bin", q4b),
        ("model-q8.bin", q8.as_slice()),
        ("environment-declared-data.bin", ENVIRONMENT),
    ];
    let mut input_records = Vec::new();
    for (name, bytes) in files {
        input_records.push(write_new(&inputs.join(name), bytes)?);
    }
    write_new(&inputs.join("reference-q4.f32le"), &f32_bytes(&original_q4))?;
    write_new(&inputs.join("reference-q8.f32le"), &f32_bytes(&original_q8))?;
    let store = CellStoreV1::open(
        &out.join("cache.sqlite"),
        CellCacheConfigV4 {
            max_database_bytes: 8 * 1024 * 1024,
            max_logical_bytes: 1024 * 1024,
            max_chunk_rows: 16,
            max_manifest_rows: 8,
        },
    )?;
    let env_context = context(
        digest(b"synthetic environment layout"),
        digest(b"not a runtime attestation"),
    );
    let env_manifest = store.pack_file(&inputs.join(files[3].0), env_context.clone(), CHUNK)?;
    let environment = CellReleaseClosureV1::new(
        env_context,
        1,
        digest(b"synthetic Configuration data loader"),
        vec![0],
        vec![entry(
            "configuration.bin",
            CellFileRoleV1::Configuration,
            &env_manifest,
        )],
    )?;
    let tensors = roster();
    let layout = QuantizedWindowPlanResearchV1::layout_id(&tensors)?;
    let model_context = context(layout, environment.id());
    let mut model_manifests = Vec::new();
    for name in ["model-q4-a.bin", "model-q4-b.bin", "model-q8.bin"] {
        model_manifests.push(store.pack_file(&inputs.join(name), model_context.clone(), CHUNK)?);
    }
    let model_closure = CellReleaseClosureV1::new(
        model_context,
        1,
        quantized_window_abi_research_v1(),
        vec![0, 1, 2],
        vec![
            entry("a-q4.bin", CellFileRoleV1::Base, &model_manifests[0]),
            entry("b-q4.bin", CellFileRoleV1::Base, &model_manifests[1]),
            entry("c-q8.bin", CellFileRoleV1::Adapter, &model_manifests[2]),
        ],
    )?;
    let model = CellModelReleaseRootV1::new(model_closure, Vec::new())?;
    let mut manifests = model_manifests;
    manifests.push(env_manifest);
    manifests.sort_by_key(CellManifestV1::id);
    let version = CellVersionManifestV1::new(model, environment, manifests)?;
    let model_expected = loader(version.model().closure(), version.manifests());
    let env_expected = loader(version.environment(), version.manifests());
    let current = CellVersionLoaderContextV1 {
        commitment: version.commitment(),
        model: &model_expected,
        environment: &env_expected,
    };
    let plan = QuantizedWindowPlanResearchV1::new(&version, &current, tensors)?;
    let plan_pin = plan.commitment()?;
    let wire = plan.encode()?;
    ensure(
        QuantizedWindowPlanResearchV1::decode(&wire, &version, &current)? == plan,
        "fixture canonical plan roundtrip",
    )?;
    write_new(&inputs.join("plan.tqw"), &wire)?;
    write_new(&inputs.join("version.tcv"), &version.encode())?;
    for (index, manifest) in version.manifests().iter().enumerate() {
        write_new(
            &inputs.join(format!("manifest-{index:02}.tcm")),
            &manifest.encode(),
        )?;
    }
    let execution = execution();
    let boundary = CellModelUpdateBoundaryV1::new(
        &version,
        vec![CellFileRoleV1::Base, CellFileRoleV1::Adapter],
        execution.clone(),
        16_784,
        4,
    )?;
    let policy = CellAdoptionPolicyV1::new(
        digest(b"fixture local node"),
        digest(b"fixture local policy"),
        digest(b"fixture local scope"),
        boundary,
    )?
    .with_limits(2, 4)?;
    let owner_path = out.join("owner.sqlite");
    let mut owner = CellAdoptionOwnerV1::create(&owner_path, &policy)?;
    let observation =
        owner.observe_candidate(&version, None, CellCandidateEvidenceV1::default())?;
    let before = owner.snapshot()?;
    ensure(
        before.revision() == 0 && before.selected().is_none(),
        "fixture initial owner",
    )?;
    let receipt = owner.decide(
        digest(b"fixture single normal adoption"),
        &before,
        CellAdoptionActionV1::Adopt,
        observation.candidate,
        plan_pin,
    )?;
    let floor = owner.snapshot()?;
    ensure(
        floor.revision() == 1
            && floor.selected() == Some(version.commitment())
            && receipt.after() == &floor,
        "fixture committed owner selection",
    )?;
    write_new(&inputs.join("selected-floor.tas"), &floor.encode())?;
    drop(owner);
    drop(store);
    let pack_and_adoption_wall = started.elapsed().as_secs_f64();

    // A cold cache/owner reopen, using the actual retained floor. These metadata
    // pins are fixture-owner comparison values, not a host/runtime attestation.
    let reopened_version = CellVersionManifestV1::decode(&fs::read(inputs.join("version.tcv"))?)?;
    ensure(reopened_version == version, "fixture cold version metadata")?;
    let reopened_plan = QuantizedWindowPlanResearchV1::decode(
        &fs::read(inputs.join("plan.tqw"))?,
        &reopened_version,
        &current,
    )?;
    ensure(reopened_plan == plan, "fixture cold quantized plan")?;
    let recovered_floor =
        CellAdoptionSnapshotV1::decode(&fs::read(inputs.join("selected-floor.tas"))?)?;
    ensure(recovered_floor == floor, "fixture cold exact floor")?;
    let store = CellStoreV1::open_read_only(&out.join("cache.sqlite"))?;
    let mut owner = CellAdoptionOwnerV1::open(&owner_path, &policy, &recovered_floor)?;
    let selected = owner.snapshot()?;
    ensure(selected == floor, "fixture cold selected snapshot")?;
    let cancel = AtomicBool::new(false);
    let mut session = QuantizedWindowSessionResearchV1::new(
        digest(b"fixture quantized selected task"),
        &reopened_plan,
        plan_pin,
        QuantizedWindowLimitsResearchV1 {
            deadline: Instant::now() + Duration::from_secs(30),
            max_window_elements: 32_768,
            max_attempts: 8,
            max_chunk_reads: 16,
            max_chunk_bytes: 65_536,
        },
        &cancel,
    )?;
    let selected_started = Instant::now();
    let buffered = session.with_selected(
        &store,
        &current,
        CellAdoptionUseV1 {
            owner: &mut owner,
            snapshot: &selected,
            execution: &execution,
        },
        |scope| {
            let mut pending = Vec::new();
            for (
                index,
                &(tensor_index, first_group, group_count, expected_reads, expected_bytes),
            ) in REQUESTS.iter().enumerate()
            {
                let request = QuantizedWindowRequestResearchV1 {
                    tensor_index,
                    first_group,
                    group_count,
                };
                let reference = if tensor_index == 0 {
                    &original_q4
                } else {
                    &original_q8
                };
                let first = first_group as usize * 32;
                let last = first + group_count as usize * 32;
                let (copied, readback) = scope.with_window(request, |values| {
                    ensure(
                        values.len() == last - first
                            && values
                                .iter()
                                .zip(&reference[first..last])
                                .all(|(actual, expected)| actual.to_bits() == expected.to_bits()),
                        "fixture exact normal quantization roundtrip",
                    )?;
                    Ok(values.to_vec())
                })?;
                ensure(
                    readback.charged_chunk_reads() == expected_reads
                        && readback.charged_chunk_bytes() == expected_bytes
                        && readback.returned_elements() == group_count * 32
                        && readback.scope()
                            == QuantizedWindowScopeResearchV1::DeclaredChunkWindowOnly,
                    "fixture unchanged logical window accounting",
                )?;
                let (backend_reads, backend_bytes, memo_hits) = EXPECTED_BACKEND[index];
                ensure(
                    readback.backend_reads() == backend_reads
                        && readback.backend_requested_bytes() == backend_bytes
                        && readback.backend_verified_reads() == backend_reads
                        && readback.backend_verified_bytes() == backend_bytes
                        && readback.memo_hits() == memo_hits
                        && readback.memo_misses() == backend_reads,
                    "fixture actual bounded memo/backend accounting",
                )?;
                pending.push((copied, readback));
            }
            Ok(pending)
        },
    )?;
    let selected_wall = selected_started.elapsed().as_secs_f64();
    let usage = session.usage();
    ensure(
        usage.selection_scopes_attempted == 1
            && usage.attempts == 5
            && usage.reserved_chunk_reads == 10
            && usage.reserved_chunk_bytes == 50_064
            && usage.reserved_output_elements == 27_296
            && usage.callback_entries == 5
            && usage.selected_guard_returns == 1,
        "fixture total unchanged logical reservations",
    )?;
    ensure(
        usage.backend_reads == 4
            && usage.backend_requested_bytes == 16_784
            && usage.backend_verified_reads == 4
            && usage.backend_verified_bytes == 16_784
            && usage.memo_hits == 6
            && usage.memo_misses == 4
            && usage.memo_peak_payload_bytes == 16_784
            && usage.memo_peak_entries == 4
            && usage.memo_peak_capacity_bytes >= usage.memo_peak_payload_bytes
            && usage.memo_peak_capacity_bytes <= MAX_SELECTED_MEMO_CAPACITY_BYTES_RESEARCH_V1,
        "fixture actual backend reads and bounded memo",
    )?;
    ensure(
        owner.snapshot()? == floor,
        "fixture post-consumption selected snapshot",
    )?;

    // Only publish the buffered observations after the entire existing guard,
    // including its final commit, returned Ok. Outputs remain historical data.
    let mut windows = Vec::new();
    for (index, (values, readback)) in buffered.iter().enumerate() {
        let file = write_new(
            &outputs.join(format!("window-{index:02}.f32le")),
            &f32_bytes(values),
        )?;
        let request = readback.request();
        windows.push(json!({
            "index":index,"tensor_index":request.tensor_index,"first_group":request.first_group,
            "group_count":request.group_count,"returned_elements":readback.returned_elements(),
            "charged_chunk_reads":readback.charged_chunk_reads(),
            "charged_chunk_bytes":readback.charged_chunk_bytes(),
            "backend_reads":readback.backend_reads(),
            "backend_requested_bytes":readback.backend_requested_bytes(),
            "backend_verified_reads":readback.backend_verified_reads(),
            "backend_verified_bytes":readback.backend_verified_bytes(),
            "memo_hits":readback.memo_hits(),"memo_misses":readback.memo_misses(),
            "plan":hex(&readback.plan()),"version":hex(&readback.version()),
            "scope":"DeclaredChunkWindowOnly","file":file,
        }));
    }
    let result = json!({
        "schema":"TRNM-QW-SELECTED-MEMO-POSITIVE-FIXTURE1","success":true,"ordinary_positive_fixture":true,
        "source_reconstruction":true,"model_parameters":26_752,"model_bytes":16_784,
        "model_cells":3,"model_chunks":4,"TCV_manifests":version.manifests().len(),
        "TCV_chunk_references":version.manifests().iter().map(|m|m.chunks().len()).sum::<usize>(),
        "TCV_payload_bytes":16_784+ENVIRONMENT.len(),
        "complete_release_cap_bytes":MAX_CELL_BEP52_RELEASE_PAYLOAD_V2,
        "complete_release_cap_chunks":MAX_CELL_BEP52_RELEASE_CHUNKS_V2,
        "abi":hex(&quantized_window_abi_research_v1()),"layout":hex(&layout),
        "model_root":hex(&version.model().id()),"plan":hex(&plan_pin),
        "version":hex(&version.commitment()),"inputs":input_records,"windows":windows,
        "selected_revision":floor.revision(),
        "usage":{"selection_scopes_attempted":usage.selection_scopes_attempted,
            "attempts":usage.attempts,"reserved_chunk_reads":usage.reserved_chunk_reads,
            "reserved_chunk_bytes":usage.reserved_chunk_bytes,
            "reserved_output_elements":usage.reserved_output_elements,
            "callback_entries":usage.callback_entries,
            "selected_guard_returns":usage.selected_guard_returns,
            "backend_reads":usage.backend_reads,
            "backend_requested_bytes":usage.backend_requested_bytes,
            "backend_verified_reads":usage.backend_verified_reads,
            "backend_verified_bytes":usage.backend_verified_bytes,
            "memo_hits":usage.memo_hits,"memo_misses":usage.memo_misses,
            "memo_peak_payload_bytes":usage.memo_peak_payload_bytes,
            "memo_peak_capacity_bytes":usage.memo_peak_capacity_bytes,
            "memo_peak_entries":usage.memo_peak_entries},
        "memo_policy":{"scope":"one existing selected owner guard",
            "max_entries":MAX_SELECTED_MEMO_ENTRIES_RESEARCH_V1,
            "max_retained_vec_capacity_bytes":MAX_SELECTED_MEMO_CAPACITY_BYTES_RESEARCH_V1,
            "legacy_logical_reservations_preserved":true,
            "decoded_groups_cached":false,"survives_guard":false,
            "current_store_availability_proved_by_hit":false,
            "backend_counters_measure_Store_calls_not_disk_IO":true},
        "pack_and_adoption_wall_seconds":pack_and_adoption_wall,
        "selected_scope_wall_seconds":selected_wall,
        "total_wall_seconds":started.elapsed().as_secs_f64(),
        "selected_scope_timer_includes_owner_audit_and_commit":true,
        "output_publication_after_complete_guard":true,
        "whole_file_SHA_relation_proved_by_window_loader":false,
        "complete_closure_readback":false,"runtime_closure_attested":false,
        "CURRENT_or_FinalUse_authority":false,"Hepta_adoption":false,
        "production_qualification":false,"PQ_qualification":false,
        "large_model_or_quality_or_throughput_claim":false,"network_used":false,
        "native_result_requires_outer_terminal_and_original_streams":true,
    });
    write_json(&out.join("RESULT.json"), &result)?;
    Ok(result)
}

fn main() {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.len() != 2 || args[0] != "--out" {
        eprintln!("usage: quantized_window_selected_memo_positive_v1 --out NEW_ABSOLUTE_DIRECTORY");
        std::process::exit(2);
    }
    let out = PathBuf::from(&args[1]);
    match run(&out) {
        Ok(_) => {
            println!("{{\"schema\":\"TRNM-QW-SELECTED-MEMO-POSITIVE-FIXTURE1\",\"success\":true}}")
        }
        Err(error) => {
            eprintln!("positive fixture failed: {error}");
            if out.is_dir() {
                let _ = write_json(
                    &out.join("FAILURE.json"),
                    &json!({
                        "schema":"TRNM-QW-SELECTED-MEMO-POSITIVE-FAILURE1","success":false,
                        "error":error.to_string(),"partial_outputs_retained":true,
                        "automatic_retry":false,"qualification":false,
                    }),
                );
            }
            std::process::exit(1);
        }
    }
}
