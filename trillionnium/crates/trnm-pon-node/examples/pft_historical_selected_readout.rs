//! Explicit local research bridge for an independently retained PFT bundle.
//! The data can be historical trained weights. No real-user, FinalUse, payment,
//! host-authentication, runtime-closure or consensus-credit claim is made here.

use std::error::Error;
use std::fs::{self, File};
use std::io::Read;
use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};

use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use trnm_checkpoint_store::cell_adoption_floor_v1::{
    CellAdoptionFloorNamespaceV1, UnixCellAdoptionFloorStoreV1,
};
use trnm_data_availability::cell::{
    CellAdoptionActionV1, CellAdoptionOwnerV1, CellAdoptionPolicyV1, CellAdoptionUseV1,
    CellCacheConfigV4, CellCandidateEvidenceV1, CellExecutionBoundaryV1, CellFileRoleV1,
    CellModelUpdateBoundaryV1, CellStoreV1, CellVersionManifestV1,
};
use trnm_pon_node::{
    cell_adoption_floor_v1::{CellAdoptionFloorBindingV1, PftAdoptionUseV1},
    pft_native_loader_v1 as loader, pft_readout_f64_v1 as core,
    pft_selected_readout_v1::{
        predict_selected_pft, PftResidentSelectedReadoutV1, MAX_RESIDENT_PFT_WEIGHT_BYTES,
    },
};

type Result<T> = std::result::Result<T, Box<dyn Error>>;

fn read(path: &Path, maximum: u64) -> Result<Vec<u8>> {
    let mut bytes = Vec::new();
    File::open(path)?
        .take(maximum + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 > maximum {
        return Err("bounded research input exceeded".into());
    }
    Ok(bytes)
}

fn hash(bytes: &[u8]) -> [u8; 32] {
    Sha256::digest(bytes).into()
}

fn pin<const N: usize>(document: &Value, name: &str) -> Result<[u8; N]> {
    let text = document[name].as_str().ok_or("missing retained pin")?;
    if text.len() != N * 2
        || !text
            .bytes()
            .all(|v| v.is_ascii_digit() || (b'a'..=b'f').contains(&v))
    {
        return Err("noncanonical retained pin".into());
    }
    let value: [u8; N] = hex::decode(text)?.try_into().map_err(|_| "pin length")?;
    if value == [0; N] {
        return Err("absent retained pin".into());
    }
    Ok(value)
}

fn expectations(document: &Value) -> Result<loader::PftNativeExpectationsV1> {
    let dimension = u32::try_from(document["dimension"].as_u64().ok_or("dimension")?)?;
    let outputs = u32::try_from(document["outputs"].as_u64().ok_or("outputs")?)?;
    let rows = u32::try_from(document["rows"].as_u64().ok_or("rows")?)?;
    if document["numeric_profile"] != core::PROFILE || document["loader_profile"] != loader::PROFILE
    {
        return Err("retained native profiles differ".into());
    }
    Ok(loader::PftNativeExpectationsV1 {
        profile: loader::PROFILE.into(),
        model: core::PftModelDescriptorV1 {
            schema: core::MODEL_SCHEMA.into(),
            family: core::FAMILY.into(),
            numeric_profile: core::PROFILE.into(),
            candidate_sha256: pin(document, "candidate_sha256")?,
            contract_sha256: pin(document, "contract_sha256")?,
            head: pin(document, "head")?,
            weight_sha256: pin(document, "weight_sha256")?,
            feature_program_sha256: pin(document, "feature_program_sha256")?,
            normalization_sha256: pin(document, "normalization_sha256")?,
            time_semantics_sha256: pin(document, "time_semantics_sha256")?,
            dimension,
            outputs,
        },
        input: core::PftInputDescriptorV1 {
            schema: core::INPUT_SCHEMA.into(),
            candidate_sha256: pin(document, "candidate_sha256")?,
            weight_sha256: pin(document, "weight_sha256")?,
            contract_sha256: pin(document, "contract_sha256")?,
            feature_program_sha256: pin(document, "feature_program_sha256")?,
            normalization_sha256: pin(document, "normalization_sha256")?,
            time_semantics_sha256: pin(document, "time_semantics_sha256")?,
            request_id: pin(document, "request_id")?,
            source_sha256: pin(document, "source_sha256")?,
            row_ids_sha256: pin(document, "row_ids_sha256")?,
            feature_packet_sha256: pin(document, "feature_packet_sha256")?,
            rows,
            dimension,
        },
        parent_model_sha256: pin(document, "parent_model_sha256")?,
        objective_sha256: pin(document, "objective_sha256")?,
        feature_binary_sha256: pin(document, "feature_binary_sha256")?,
    })
}

fn run() -> Result<Value> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() < 6
        || !matches!(
            args[1].as_str(),
            "init" | "reconcile" | "predict" | "predict-repeat" | "predict-resident"
        )
    {
        return Err("usage: pft_historical_selected_readout init|reconcile|predict|predict-repeat|predict-resident BUNDLE STATE EXPECTED_SHA256 PROVISIONED_FLOOR_SOCKET [REPETITIONS]".into());
    }
    let initialize = args[1] == "init";
    let repeated = matches!(args[1].as_str(), "predict-repeat" | "predict-resident");
    if args.len() != if repeated { 7 } else { 6 } {
        return Err("exact mode arguments required".into());
    }
    let repetitions = if repeated {
        args[6].parse::<usize>()?
    } else {
        1
    };
    if !(1..=256).contains(&repetitions) {
        return Err("research repetition bound exceeded".into());
    }
    let bundle = PathBuf::from(&args[2]);
    let state = PathBuf::from(&args[3]);
    let expected_raw = read(&bundle.join("expectations.json"), 65536)?;
    if hex::encode(hash(&expected_raw)) != args[4] {
        return Err("independently retained expectations bytes changed".into());
    }
    let document: Value = serde_json::from_slice(&expected_raw)?;
    if document["schema"] != "trnm-pft-historical-selected-bridge-v1"
        || document["research_only"] != true
    {
        return Err("explicit research scope required".into());
    }
    let expected = expectations(&document)?;
    let executable = read(&std::env::current_exe()?, 256 * 1024 * 1024)?;
    if hash(&executable) != pin::<32>(&document["execution"], "node_software")? {
        return Err("observed executable bytes differ from retained boundary".into());
    }
    let wire = read(&bundle.join("version.tcv1"), 8 * 1024 * 1024)?;
    if hash(&wire) != pin::<32>(&document, "version_wire_sha256")? {
        return Err("retained version wire changed".into());
    }
    let version = CellVersionManifestV1::decode(&wire)?;
    if version.commitment() != pin::<64>(&document, "version_commitment_sha512")? {
        return Err("retained complete version commitment changed".into());
    }
    let e = &document["execution"];
    let execution = CellExecutionBoundaryV1 {
        network: pin(e, "network")?,
        consensus: pin(e, "consensus")?,
        fees: pin(e, "fees")?,
        root_authority: pin(e, "root_authority")?,
        node_software: pin(e, "node_software")?,
        protocol_configuration: pin(e, "protocol_configuration")?,
    };
    let boundary = CellModelUpdateBoundaryV1::new(
        &version,
        vec![CellFileRoleV1::Base],
        execution.clone(),
        16 * 1024 * 1024,
        2048,
    )?;
    let p = &document["policy"];
    let policy = CellAdoptionPolicyV1::new(
        pin(p, "node")?,
        pin(p, "policy")?,
        pin(p, "scope")?,
        boundary,
    )?;
    let namespace = CellAdoptionFloorNamespaceV1::new(pin(p, "scope")?, policy.digest())?;
    let floor_client = UnixCellAdoptionFloorStoreV1::new(PathBuf::from(&args[5]))?;
    let recovery = CellAdoptionFloorBindingV1::new(namespace, floor_client.clone());
    if initialize {
        if floor_client.load_checked(namespace)?.is_some() {
            return Err("init requires an explicitly provisioned empty custodian namespace".into());
        }
        fs::create_dir(&state)?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            fs::set_permissions(&state, fs::Permissions::from_mode(0o700))?;
        }
    }
    let cache_path = state.join("content.sqlite");
    let store = if initialize {
        CellStoreV1::open(
            &cache_path,
            CellCacheConfigV4 {
                max_database_bytes: 64 * 1024 * 1024,
                max_logical_bytes: 32 * 1024 * 1024,
                max_chunk_rows: 4096,
                max_manifest_rows: 16,
            },
        )?
    } else {
        CellStoreV1::open_read_only(&cache_path)?
    };
    for manifest in version.manifests() {
        if initialize {
            store.put_manifest(manifest.id(), &manifest.encode())?;
            for chunk in manifest.chunks() {
                let bytes = read(
                    &bundle.join("chunks").join(hex::encode(chunk.sha256)),
                    16384,
                )?;
                store.put_chunk(chunk, &bytes)?;
            }
        }
        if store.manifest(manifest.id())?.as_ref() != Some(manifest) {
            return Err("actual cached manifest changed".into());
        }
        store.verify_complete(manifest)?;
    }
    let owner_path = state.join("adoption.sqlite");
    if initialize {
        let mut owner = CellAdoptionOwnerV1::create(&owner_path, &policy)?;
        owner.observe_candidate(&version, None, CellCandidateEvidenceV1::default())?;
        recovery.enroll_initial(&mut owner)?;
        let before = owner.snapshot()?;
        let selected = owner
            .decide(
                pin(&document, "request_id")?,
                &before,
                CellAdoptionActionV1::Adopt,
                version.commitment(),
                pin(&document, "research_review_sha512")?,
            )?
            .after()
            .clone();
        recovery.reconcile_committed(&mut owner, pin(&document, "request_id")?)?;
        return Ok(json!({
            "phase":"init", "pid":std::process::id(),
            "external_recovery_floor_hex":hex::encode(selected.encode()),
            "selection_revision":selected.revision(),
            "version_commitment_sha512":hex::encode(version.commitment()),
            "verified_content_manifests":version.manifests().len(),
            "native_selected_readout_executed":false,
            "research_only":true, "final_use_verified":false,
            "consensus_credit_authorized":false
        }));
    }
    let floor = recovery.load_recovery_floor()?;
    let mut owner = CellAdoptionOwnerV1::open(&owner_path, &policy, &floor)?;
    if args[1] == "reconcile" {
        let snapshot = recovery.reconcile_committed(&mut owner, pin(&document, "request_id")?)?;
        return Ok(
            json!({"phase":"reconcile", "selection_revision":snapshot.revision(),
            "external_recovery_floor_hex":hex::encode(snapshot.encode()),
            "native_selected_readout_executed":false,"final_use_verified":false,
            "consensus_credit_authorized":false,"research_only":true}),
        );
    }
    if owner.snapshot()? != floor {
        return Err("retained selection changed".into());
    }
    let model_file = version
        .model()
        .closure()
        .files()
        .first()
        .ok_or("missing model")?;
    let manifest = version
        .manifests()
        .iter()
        .find(|m| m.id() == model_file.manifest)
        .ok_or("missing candidate manifest")?;
    let mut candidate = Vec::new();
    for chunk in manifest.chunks() {
        candidate.extend(
            store
                .chunk(chunk.sha256)?
                .ok_or("missing candidate chunk")?,
        );
    }
    let features = read(&bundle.join("features.json"), 16 * 1024 * 1024)?;
    let deadline = Instant::now() + Duration::from_secs(30);
    let mut checks = 0_u64;
    let resident = args[1] == "predict-resident";
    let mut cache = PftResidentSelectedReadoutV1::new(MAX_RESIDENT_PFT_WEIGHT_BYTES)
        .map_err(|error| format!("resident configuration refused: {error:?}"))?;
    let started = Instant::now();
    let mut last = None;
    let mut original_bytes = None;
    for _ in 0..repetitions {
        let choice = PftAdoptionUseV1 {
            selection: CellAdoptionUseV1 {
                owner: &mut owner,
                snapshot: &floor,
                execution: &execution,
            },
            recovery: &recovery,
        };
        let check_current = || {
            checks += 1;
            Instant::now() < deadline
        };
        let output = if resident {
            cache.predict_selected(choice, &candidate, &features, &expected, check_current)
        } else {
            predict_selected_pft(choice, &candidate, &features, &expected, check_current)
        }
        .map_err(|error| format!("original selected readout refused: {error:?}"))?;
        let bytes = output.prediction().to_le_bytes();
        if original_bytes.as_ref().is_some_and(|first| first != &bytes) {
            return Err("repeated immutable research output changed".into());
        }
        original_bytes.get_or_insert(bytes);
        last = Some(output);
    }
    let readout_wall_ns = started.elapsed().as_nanos();
    let output = last.ok_or("missing bounded readout")?;
    if owner.snapshot()? != floor {
        return Err("selection changed during research call".into());
    }
    let mut result = json!({
        "phase":"cold-predict", "pid":std::process::id(),
        "version_commitment_sha512":hex::encode(output.version_commitment()),
        "selection_revision":output.selection_revision(),
        "model_generation":output.model_generation(),
        "candidate_sha256":hex::encode(output.model_descriptor().candidate_sha256),
        "feature_packet_sha256":hex::encode(output.input_descriptor().feature_packet_sha256),
        "weight_sha256":hex::encode(output.model_descriptor().weight_sha256),
        "numeric_profile":core::PROFILE,
        "prediction_shape":output.prediction().shape(),
        "prediction_f64_le_hex":hex::encode(output.prediction().to_le_bytes()),
        "prediction_values":output.prediction().values(),
        "cooperative_deadline_checks":checks,
        "native_selected_readout_executed":true,
        "research_only":true, "final_use_verified":false,
        "feature_program_executed":false, "live_user_trajectory":false,
        "runtime_closure_complete":false, "host_authorization_verified":false,
        "consensus_credit_authorized":false, "production_activation":false
    });
    if repeated {
        result["schema"] = "trnm-pft-repeated-selected-observation-v1".into();
        result["phase"] = "repeated-predict".into();
        result["readout_mode"] = if resident {
            "resident-model-v1"
        } else {
            "original-v1"
        }
        .into();
        result["readout_repetitions"] = repetitions.into();
        result["readout_wall_ns"] = serde_json::to_value(readout_wall_ns)?;
        result["resident_weight_bytes"] = cache.retained_weight_bytes().into();
    }
    Ok(result)
}

fn main() {
    match run() {
        Ok(value) => println!("{value}"),
        Err(error) => {
            eprintln!("{error}");
            std::process::exit(2);
        }
    }
}
