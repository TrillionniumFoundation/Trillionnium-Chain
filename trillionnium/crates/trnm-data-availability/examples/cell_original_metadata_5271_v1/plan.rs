use super::*;

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(super) struct Spec {
    pub path: String,
    pub input_name: String,
    pub bytes: u64,
    pub sha256: String,
}

pub(super) fn frozen_context(bytes: &[u8]) -> Result<Value> {
    ensure(
        bytes == CONTEXT_BYTES && digest(bytes) == pin(CONTEXT_SHA)?,
        "exact frozen supplement context",
    )?;
    let value: Value = serde_json::from_slice(bytes)?;
    ensure(
        value["profile"] == PROFILE
            && value["artifact_id"] == ARTIFACT
            && value["origin_experiment_id"] == EXPERIMENT
            && value["origin_contract_id"] == CONTRACT,
        "fixed original metadata anchors",
    )?;
    Ok(value)
}
pub(super) fn specs() -> Result<Vec<Spec>> {
    let value = frozen_context(CONTEXT_BYTES)?;
    let specs: Vec<Spec> = serde_json::from_value(value["metadata"].clone())?;
    ensure(
        specs.len() == 3 && specs.iter().map(|s| s.bytes).sum::<u64>() == PAYLOAD_BYTES,
        "exact three original metadata members",
    )?;
    Ok(specs)
}
fn text<'a>(value: &'a Value, key: &str) -> Result<&'a str> {
    value[key]
        .as_str()
        .ok_or_else(|| "required textual metadata field".into())
}
pub(super) fn original(path: &Path, deadline: Instant) -> Result<CellContextV1> {
    let bytes = read_pinned(path, pin(CONTROL_SHA)?, 193_708, deadline)?;
    let wire: Value = serde_json::from_slice(&bytes)?;
    let fixed = frozen_context(CONTEXT_BYTES)?;
    let successor = &wire["successor"];
    ensure(
        successor["snapshot_pin"] == fixed["original_snapshot_commitment"]
            && successor["plan_pin"] == fixed["original_bep52_content_plan_commitment"],
        "original model and content plan anchors",
    )?;
    let snapshot = CellReleaseSnapshotV1::decode_pinned(
        &hex::decode(text(successor, "snapshot")?)?,
        pin(text(successor, "snapshot_pin")?)?,
    )?;
    let manifests = snapshot.version().manifests();
    ensure(
        manifests.len() == 15 && manifests.iter().map(|m| m.size()).sum::<u64>() == 272_150_925,
        "original fifteen member version",
    )?;
    let ids: Vec<_> = manifests.iter().map(|m| hex::encode(m.id())).collect();
    ensure(
        serde_json::to_value(ids)? == fixed["original_member_manifests"],
        "original member identities",
    )?;
    let closure = snapshot.version().model().closure();
    for key in [
        "original_composition",
        "original_artifact_descriptor",
        "original_wrapped_adapter",
    ] {
        let anchor = &fixed[key];
        let file = closure
            .files()
            .iter()
            .find(|f| Some(f.path.as_str()) == anchor["path"].as_str())
            .ok_or("original model anchor absent")?;
        ensure(
            file.payload_bytes == anchor["bytes"].as_u64().ok_or("anchor byte length")?
                && file.payload_sha256 == pin(text(anchor, "sha256")?)?,
            "original model anchor byte pin",
        )?;
    }
    check(deadline)?;
    Ok(closure.release().context().clone())
}

pub(super) fn content_context(path: &str, kind: ContentKind) -> Result<ContentContextV1> {
    // Existing candidate content encoding only; no signature or network activation.
    let profile = CryptoProfile::CandidateMlDsa65V1.bind(ProfileBinding {
        network: digest(b"TRNM/OriginalMetadata5271/local-profile/v1"),
        parameters: digest(PROFILE.as_bytes()),
        genesis: pin(CONTEXT_SHA)?,
        protocol_version: 1,
        scope: ProfileScope::WholeSystemCandidate,
        activation_height: 0,
        retirement_height: None,
    })?;
    let mut instance = b"TRNM/OriginalMetadata5271/content-instance/v1\0".to_vec();
    instance.extend(pin::<32>(CONTEXT_SHA)?);
    instance.extend((path.len() as u64).to_be_bytes());
    instance.extend(path.as_bytes());
    Ok(ContentContextV1::new(
        &profile,
        kind,
        Sha512::digest(&instance).into(),
        1,
    )?)
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct MemberWire {
    pub path: String,
    pub manifest: String,
    pub manifest_id: String,
    pub mapping: String,
    pub mapping_id: String,
    pub content: String,
    pub expected_claim: String,
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct PlanWire {
    pub schema: String,
    pub context: String,
    pub context_sha256: String,
    pub closure: String,
    pub closure_id: String,
    pub members: Vec<MemberWire>,
    pub readback_bytes: u64,
}
pub(super) struct Plan {
    pub closure: CellReleaseClosureV1,
    pub bindings: Vec<CellBep52StorageBindingV2>,
    pub contents: Vec<CellContentManifestV2>,
    pub claims: Vec<ContentClaimV1>,
    pub sha: [u8; 32],
    pub readback_bytes: u64,
}
pub(super) fn owner(closure: &CellReleaseClosureV1) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: 1,
        loader_profile: digest(PROFILE.as_bytes()),
        required_roles: vec![CellFileRoleV1::Configuration],
        max_payload_bytes: PAYLOAD_BYTES,
        max_chunks: 3,
    }
}
pub(super) fn build_member(
    store: &CellStoreV1,
    input: &Path,
    spec: &Spec,
    legacy: &CellContextV1,
    observed_bytes: &[u8],
    budget: &mut ContentReadBudget,
    deadline: Instant,
) -> Result<MemberWire> {
    check(deadline)?;
    let manifest = store.pack_file(input, legacy.clone(), CHUNK_BYTES)?;
    check(deadline)?;
    ensure(
        manifest.size() == spec.bytes
            && manifest.payload_sha256() == pin(&spec.sha256)?
            && manifest.chunks().len() == 1,
        "packed original metadata exact bytes",
    )?;
    let binding = CellBep52StorageBindingV2::from_pinned_store(
        &manifest,
        manifest.id(),
        legacy,
        store,
        CellReleaseLimitsV1 {
            max_payload_bytes: spec.bytes,
            max_chunks: 1,
            deadline,
        },
    )?;
    let observed = observe_bytes(
        &content_context(&spec.path, ContentKind::ModelPayload)?,
        budget,
        observed_bytes,
    )?;
    let content = CellContentManifestV2::from_observed_payload(legacy.clone(), &observed)?;
    let expected = content.observe_manifest(
        &content_context(&spec.path, ContentKind::ModelManifest)?,
        budget,
    )?;
    check(deadline)?;
    Ok(MemberWire {
        path: spec.path.clone(),
        manifest: hex::encode(manifest.encode()),
        manifest_id: hex::encode(manifest.id()),
        mapping: hex::encode(binding.mapping_bytes()),
        mapping_id: hex::encode(binding.mapping_id()),
        content: hex::encode(content.encode()),
        expected_claim: hex::encode(expected.claim().encode()),
    })
}
pub(super) fn decode(wire: PlanWire, legacy: &CellContextV1, sha: [u8; 32]) -> Result<Plan> {
    ensure(
        wire.schema == "original-trial-metadata-supplement-plan-v1"
            && wire.context_sha256 == CONTEXT_SHA,
        "supplement plan namespace and frozen context",
    )?;
    frozen_context(&hex::decode(&wire.context)?)?;
    let specs = specs()?;
    ensure(
        wire.members.len() == specs.len(),
        "exact supplement member coverage",
    )?;
    let closure = CellReleaseClosureV1::decode(&hex::decode(&wire.closure)?)?;
    ensure(
        closure.id() == pin(&wire.closure_id)?
            && closure.release().context() == legacy
            && closure.files().len() == 3
            && closure.roots() == [0, 1, 2],
        "exact supplemental closure",
    )?;
    closure.verify_for_loader(&owner(&closure))?;
    let mut bindings = Vec::new();
    let mut contents = Vec::new();
    let mut claims = Vec::new();
    for ((member, spec), file) in wire.members.iter().zip(&specs).zip(closure.files()) {
        let manifest = CellManifestV1::decode(&hex::decode(&member.manifest)?)?;
        ensure(
            member.path == spec.path
                && file.path == spec.path
                && file.role == CellFileRoleV1::Configuration
                && file.dependencies.is_empty()
                && file.manifest == manifest.id()
                && manifest.id() == pin(&member.manifest_id)?
                && file.payload_bytes == spec.bytes
                && manifest.size() == spec.bytes
                && file.payload_sha256 == pin(&spec.sha256)?
                && manifest.payload_sha256() == file.payload_sha256
                && manifest.chunk_bytes() == CHUNK_BYTES
                && manifest.chunks().len() == 1,
            "exact supplement member and file binding",
        )?;
        bindings.push(CellBep52StorageBindingV2::from_pinned_mapping(
            &manifest,
            manifest.id(),
            legacy,
            pin(&member.mapping_id)?,
            &hex::decode(&member.mapping)?,
        )?);
        let content = CellContentManifestV2::decode(&hex::decode(&member.content)?)?;
        let claim = ContentClaimV1::decode(&hex::decode(&member.expected_claim)?)?;
        ensure(
            content.legacy_metadata() == legacy
                && content.payload_claim().content_len() == spec.bytes
                && content.payload_claim().context()
                    == &content_context(&spec.path, ContentKind::ModelPayload)?
                && claim.context() == &content_context(&spec.path, ContentKind::ModelManifest)?
                && claim.content_len() == content.encode().len() as u64,
            "independent per-member content contexts",
        )?;
        contents.push(content);
        claims.push(claim);
    }
    let readback_bytes = PAYLOAD_BYTES
        + contents
            .iter()
            .map(|m| m.encode().len() as u64)
            .sum::<u64>()
        + 6;
    ensure(
        wire.readback_bytes == readback_bytes,
        "one six-read cumulative content budget",
    )?;
    Ok(Plan {
        closure,
        bindings,
        contents,
        claims,
        sha,
        readback_bytes,
    })
}
pub(super) fn load(args: &Args, deadline: Instant) -> Result<Plan> {
    let legacy = original(Path::new(&args["--original-control"]), deadline)?;
    let expected = pin(&args["--plan-sha256"])?;
    let bytes = read_bounded_pinned(Path::new(&args["--plan"]), expected, 65_536, deadline)?;
    let value = decode(serde_json::from_slice(&bytes)?, &legacy, expected)?;
    check(deadline)?;
    Ok(value)
}
pub(super) fn semantics(bytes: &[Vec<u8>]) -> Result<Value> {
    ensure(bytes.len() == 3, "three original semantic inputs")?;
    for (spec, raw) in specs()?.iter().zip(bytes) {
        ensure(
            raw.len() as u64 == spec.bytes && digest(raw) == pin(&spec.sha256)?,
            "original semantic byte identity",
        )?;
    }
    let freeze: Value = serde_json::from_slice(&bytes[0])?;
    let original_plan: Value = serde_json::from_slice(&bytes[1])?;
    let contract: Value = serde_json::from_slice(&bytes[2])?;
    ensure(
        freeze["schema"] == "llm-runtime-registered-freeze-v1"
            && freeze["plan"] == EXPERIMENT
            && freeze["trial"]["plan"] == EXPERIMENT
            && freeze["scope"] == "same-operator-local-freeze-no-independent-release"
            && freeze["frozen_before_candidate_training"] == true
            && freeze["trial"]["state"] == "reserved"
            && freeze["trial"]["spent"] == 2
            && freeze["trial"]["maximum"] == 4
            && freeze["trial"]["statistical_acceptance"] == false,
        "unchanged original freeze and trial semantics",
    )?;
    ensure(
        original_plan["schema"] == "llm-runtime-registered-public-pilot-plan-v2"
            && original_plan["trial_id"] == freeze["trial"]["trial"]
            && original_plan["trial_policy"] == freeze["trial"]["policy"]
            && original_plan["public_network_ready"] == false
            && original_plan["independent_accepted"] == false
            && contract["schema"] == "pon-target-decoder-adapter-contract-v1",
        "original plan and contract schemas",
    )?;
    Ok(
        json!({"experiment_id":EXPERIMENT,"contract_id_expected_from_original_controller":CONTRACT,
        "artifact_id":ARTIFACT,"freeze_state":"reserved","spent":2,"maximum":4,
        "statistical_acceptance":false,"model_contract_rederived":false,
        "canonical_python_experiment_id_recomputed_in_this_rust_process":false,
        "experiment_identity_basis":"exact original file pin; canonical Python identity independently checked before context freeze"}),
    )
}
pub(super) fn prepare(args: &Args, deadline: Instant) -> Result<Value> {
    let legacy = original(Path::new(&args["--original-control"]), deadline)?;
    let mut bytes = Vec::new();
    let specs = specs()?;
    for spec in &specs {
        bytes.push(read_pinned(
            &Path::new(&args["--inputs"]).join(&spec.input_name),
            pin(&spec.sha256)?,
            spec.bytes,
            deadline,
        )?);
    }
    let semantic = semantics(&bytes)?;
    let output = Path::new(&args["--output"]);
    fresh_dir(output)?;
    // Context is immutable and published locally before any new manifest or plan.
    write_new(&output.join("context.json"), CONTEXT_BYTES)?;
    fresh_dir(&output.join("inputs"))?;
    let store = CellStoreV1::open(&output.join("source.sqlite"), config())?;
    let mut budget = ContentReadBudget::new(6, PAYLOAD_BYTES + 3 * 1024 + 6)?;
    let mut members = Vec::new();
    let mut files = Vec::new();
    for (spec, raw) in specs.iter().zip(&bytes) {
        let input = output.join("inputs").join(&spec.input_name);
        write_new(&input, raw)?;
        let member = build_member(&store, &input, spec, &legacy, raw, &mut budget, deadline)?;
        files.push(CellClosureFileV1 {
            path: spec.path.clone(),
            role: CellFileRoleV1::Configuration,
            manifest: pin(&member.manifest_id)?,
            payload_sha256: pin(&spec.sha256)?,
            payload_bytes: spec.bytes,
            dependencies: vec![],
        });
        members.push(member);
    }
    let closure = CellReleaseClosureV1::new(
        legacy.clone(),
        1,
        digest(PROFILE.as_bytes()),
        vec![0, 1, 2],
        files,
    )?;
    let readback_bytes = PAYLOAD_BYTES
        + members
            .iter()
            .map(|m| (m.content.len() / 2) as u64)
            .sum::<u64>()
        + 6;
    let wire = PlanWire {
        schema: "original-trial-metadata-supplement-plan-v1".into(),
        context: hex::encode(CONTEXT_BYTES),
        context_sha256: CONTEXT_SHA.into(),
        closure: hex::encode(closure.encode()),
        closure_id: hex::encode(closure.id()),
        members,
        readback_bytes,
    };
    let encoded = serde_json::to_vec(&wire)?;
    ensure(encoded.len() <= 65_536, "bounded complete supplement plan")?;
    let plan = decode(wire, &legacy, digest(&encoded))?;
    check(deadline)?;
    write_new(&output.join("plan.json"), &encoded)?;
    Ok(
        json!({"event":"metadata_supplement_prepared","context_sha256":CONTEXT_SHA,"plan_sha256":hex::encode(plan.sha),
        "plan_bytes":encoded.len(),"closure_id":hex::encode(plan.closure.id()),"payload_bytes":PAYLOAD_BYTES,
        "storage_chunks":3,"bep52_leaves":plan.bindings.iter().map(|b|u64::from(b.leaf_count())).sum::<u64>(),
        "readback_bytes_limit":readback_bytes,"content_reads_reserved":budget.reads_reserved(),
        "content_bytes_reserved":budget.bytes_reserved(),"semantics":semantic,
        "preparation_payload_passes":{"original_input_reads":3,"owned_input_pack_reads":3,"mapping_cache_reads":3,"content_memory_reads":3},
        "original_model_payload_retransferred":false,"original_model_payload_read":false}),
    )
}
