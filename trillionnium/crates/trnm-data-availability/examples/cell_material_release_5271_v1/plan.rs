use super::*;
use std::collections::BTreeSet;

pub(super) const BASE: &[(&str, u64, &str)] = &[
    (
        "base/README.md",
        6772,
        "4f97533ad95b1b2fea15fbc075c01b94578ebdd7c8138888fa43fa3abd530dc4",
    ),
    (
        "base/config.json",
        861,
        "8eb740e8bbe4cff95ea7b4588d17a2432deb16e8075bc5828ff7ba9be94d982a",
    ),
    (
        "base/generation_config.json",
        132,
        "87b916edaaab66b3899b9d0dd0752727dff6666686da0504d89ae0a6e055a013",
    ),
    (
        "base/material-manifest.json",
        1263,
        "6e6a76d478f28906566c1cc8db9ef767922b7a215c9f795da8d845e965c59f0c",
    ),
    ("base/model.safetensors", 269060552, BASE_SHA),
    (
        "base/special_tokens_map.json",
        655,
        "2b7379f3ae813529281a5c602bc5a11c1d4e0a99107aaa597fe936c1e813ca52",
    ),
    (
        "base/tokenizer.json",
        2104556,
        "9ca9acddb6525a194ec8ac7a87f24fbba7232a9a15ffa1af0c1224fcd888e47c",
    ),
    (
        "base/tokenizer_config.json",
        3764,
        "4ec77d44f62efeb38d7e044a1db318f6a939438425312dfa333b8382dbad98df",
    ),
];
pub(super) const ADAPTER: &[(&str, u64, &str)] = &[
    (
        "adapter/artifact.json",
        755,
        "acca909ff83b44b8979f12fd9d6549446005561d38a7c1530290c7f391b0e680",
    ),
    ("adapter/artifact.safetensors", 933544, ADAPTER_SHA),
    (
        "adapter/wrapped-adapter.json",
        20962,
        "e56ee53dab503740a8be6456173511a83d5b81b2c98956bbedf39501ecc1767d",
    ),
];
pub(super) const ENVIRONMENT: &[(&str, u64, &str)] = &[
    (
        "profile.json",
        1739,
        "f70d45e4e8c62718856d1468efcc0b7e3227926e3fae2160c888f26138b2b1fd",
    ),
    (
        "requirements.lock",
        6286,
        "3e7f59a92640308182beca806b0ae5ee7bc6c6bc9dd0fbe33bd1e7a40d9e3453",
    ),
    (
        "source-manifest.json",
        8269,
        "88ed81885e3c1979ae2d299db22e10a4031262fb1c34b83c7524751c5e9578a9",
    ),
];

pub(super) fn composition(adapter: bool) -> Result<Vec<u8>> {
    Ok(serde_json::to_vec(
        &json!({"schema":"cell-material-composition-5271-v1",
        "model":"HuggingFaceTB/SmolLM2-135M-Instruct","revision":"12fd25f77366fa6b3b4b768ec3050bf629380bac",
        "base":"base/model.safetensors","base_sha256":BASE_SHA,"base_config":"base/config.json",
        "tokenizer":"base/tokenizer.json","material_manifest":"base/material-manifest.json",
        "adapter":if adapter { Some("adapter/artifact.safetensors") } else { None },
        "adapter_sha256":if adapter { Some(ADAPTER_SHA) } else { None },
        "adapter_index":if adapter { Some("adapter/wrapped-adapter.json") } else { None },
        "adapter_semantics":"absolute-candidate-A-B-replacement-on-fixed-base",
        "tensor_codec":"safetensors-dense-bf16-f32","runtime":"explicit-external-CPython3.12-CPU-transformers5.27.1",
        "external_libraries_included_as_payload":false,"execution_or_activation_granted":false}),
    )?)
}
fn context(runtime: [u8; 32], parent: [u8; 32]) -> Result<CellContextV1> {
    Ok(CellContextV1 {
        family: PROFILE.into(),
        base: pin(BASE_SHA)?,
        parent,
        tokenizer: pin(BASE[6].2)?,
        layout: digest(MODEL_PROFILE.as_bytes()),
        runtime,
    })
}
pub(super) fn role(path: &str) -> CellFileRoleV1 {
    match path {
        "base/model.safetensors" => CellFileRoleV1::Base,
        "adapter/artifact.safetensors" => CellFileRoleV1::Adapter,
        "base/tokenizer.json" | "base/tokenizer_config.json" | "base/special_tokens_map.json" => {
            CellFileRoleV1::Tokenizer
        }
        _ => CellFileRoleV1::Configuration,
    }
}
fn owner(closure: &CellReleaseClosureV1, adapter: bool, environment: bool) -> CellLoaderContextV1 {
    let required_roles = if environment {
        vec![CellFileRoleV1::Configuration]
    } else if adapter {
        vec![
            CellFileRoleV1::Base,
            CellFileRoleV1::Adapter,
            CellFileRoleV1::Tokenizer,
            CellFileRoleV1::Configuration,
        ]
    } else {
        vec![
            CellFileRoleV1::Base,
            CellFileRoleV1::Tokenizer,
            CellFileRoleV1::Configuration,
        ]
    };
    CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles,
        max_payload_bytes: MAX_PAYLOAD,
        max_chunks: MAX_CHUNKS,
    }
}
pub(super) struct Release {
    pub snapshot: CellReleaseSnapshotV1,
    pub plan: CellBep52ReleaseContentPlanV3,
    pub model: CellLoaderContextV1,
    pub environment: CellLoaderContextV1,
}
impl Release {
    pub fn expected(&self) -> CellVersionLoaderContextV1<'_> {
        CellVersionLoaderContextV1 {
            commitment: self.snapshot.version().commitment(),
            model: &self.model,
            environment: &self.environment,
        }
    }
    pub fn snapshot_expected(&self) -> CellReleaseSnapshotLoaderContextV1<'_> {
        CellReleaseSnapshotLoaderContextV1 {
            snapshot: self.snapshot.commitment(),
            composition_profile: digest(PROFILE.as_bytes()),
            version: self.expected(),
        }
    }
}
pub(super) struct Control {
    pub baseline: Release,
    pub successor: Release,
    pub sha: [u8; 32],
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct MappingWire {
    manifest: String,
    pin: String,
    wire: String,
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct ReleaseWire {
    snapshot: String,
    snapshot_pin: String,
    content: String,
    plan_pin: String,
    mappings: Vec<MappingWire>,
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct ControlWire {
    schema: String,
    baseline: ReleaseWire,
    successor: ReleaseWire,
}

fn encode_release(release: &Release) -> ReleaseWire {
    ReleaseWire {
        snapshot: hex::encode(release.snapshot.encode()),
        snapshot_pin: hex::encode(release.snapshot.commitment()),
        content: hex::encode(release.plan.content().encode()),
        plan_pin: hex::encode(release.plan.commitment()),
        mappings: release
            .plan
            .transport()
            .bindings()
            .iter()
            .map(|b| MappingWire {
                manifest: hex::encode(b.manifest_id()),
                pin: hex::encode(b.mapping_id()),
                wire: hex::encode(b.mapping_bytes()),
            })
            .collect(),
    }
}
fn decode_release(wire: ReleaseWire, adapter: bool) -> Result<Release> {
    let snapshot = CellReleaseSnapshotV1::decode_pinned(
        &hex::decode(wire.snapshot)?,
        pin(&wire.snapshot_pin)?,
    )?;
    validate_profile(&snapshot, adapter)?;
    let model = owner(snapshot.version().model().closure(), adapter, false);
    let environment = owner(snapshot.version().environment(), false, true);
    let expected = CellVersionLoaderContextV1 {
        commitment: snapshot.version().commitment(),
        model: &model,
        environment: &environment,
    };
    let content = CellVersionContentV2::decode(&hex::decode(wire.content)?)?;
    ensure(
        content.version() == snapshot.version(),
        "same CTS1 and TCV2 complete version",
    )?;
    ensure(
        wire.mappings.len() == snapshot.version().manifests().len(),
        "complete mapping coverage",
    )?;
    let bindings = snapshot
        .version()
        .manifests()
        .iter()
        .zip(wire.mappings)
        .map(|(manifest, map)| -> Result<_> {
            ensure(
                manifest.id() == pin(&map.manifest)?,
                "canonical mapping membership",
            )?;
            Ok(CellBep52StorageBindingV2::from_pinned_mapping(
                manifest,
                manifest.id(),
                manifest.context(),
                pin(&map.pin)?,
                &hex::decode(map.wire)?,
            )?)
        })
        .collect::<Result<Vec<_>>>()?;
    let plan = CellBep52ReleaseContentPlanV3::new(content, &expected, bindings)?;
    ensure(
        plan.commitment() == pin(&wire.plan_pin)?,
        "complete independent V3 plan",
    )?;
    Ok(Release {
        snapshot,
        plan,
        model,
        environment,
    })
}
pub(super) fn load(path: &Path, sha: [u8; 32]) -> Result<Control> {
    let bytes = bytes_pinned(path, sha, 1 << 20)?;
    let wire: ControlWire = serde_json::from_slice(&bytes)?;
    ensure(
        serde_json::to_vec(&wire)? == bytes && wire.schema == PROFILE,
        "canonical explicit material control",
    )?;
    let baseline = decode_release(wire.baseline, false)?;
    let successor = decode_release(wire.successor, true)?;
    ensure(
        baseline.snapshot.version().model().lineage().is_empty(),
        "explicit base origin",
    )?;
    successor
        .snapshot
        .version()
        .model()
        .verify_parent_roots(&[baseline.snapshot.version().model().clone()])?;
    ensure(
        successor.model.context.parent == baseline.snapshot.version().model().id()
            && baseline.snapshot.version().environment()
                == successor.snapshot.version().environment(),
        "exact parent and common external runtime requirements",
    )?;
    Ok(Control {
        baseline,
        successor,
        sha,
    })
}

fn validate_profile(snapshot: &CellReleaseSnapshotV1, adapter: bool) -> Result<()> {
    let model = snapshot.version().model().closure();
    let env = snapshot.version().environment();
    ensure(
        snapshot.composition_profile() == digest(PROFILE.as_bytes())
            && model.loader_profile() == digest(MODEL_PROFILE.as_bytes())
            && model.selected_generation() == if adapter { 2 } else { 1 }
            && env.loader_profile() == digest(ENV_PROFILE.as_bytes())
            && env.selected_generation() == 1,
        "known material generation and profiles",
    )?;
    let expected_context = context(env.id(), model.release().context().parent)?;
    ensure(
        *model.release().context() == expected_context,
        "fixed base tokenizer runtime and layout",
    )?;
    let mut specs: BTreeMap<_, _> = BASE
        .iter()
        .map(|&(p, n, s)| Ok((p, (n, pin::<32>(s)?))))
        .collect::<Result<_>>()?;
    if adapter {
        for &(p, n, s) in ADAPTER {
            specs.insert(p, (n, pin(s)?));
        }
    }
    let rules = composition(adapter)?;
    specs.insert("composition.json", (rules.len() as u64, digest(&rules)));
    ensure(
        model.files().len() == specs.len(),
        "fixed complete model file count",
    )?;
    for (file, (path, (size, sha))) in model.files().iter().zip(specs) {
        ensure(
            file.path == path
                && file.payload_bytes == size
                && file.payload_sha256 == sha
                && file.role == role(path),
            "fixed model file roster",
        )?;
    }
    ensure(
        env.files().len() == ENVIRONMENT.len(),
        "explicit external requirements count",
    )?;
    for (file, &(path, size, sha)) in env.files().iter().zip(ENVIRONMENT) {
        ensure(
            file.path == path && file.payload_bytes == size && file.payload_sha256 == pin(sha)?,
            "fixed external requirement bytes",
        )?;
    }
    ensure(
        model.files()[usize::from(snapshot.composition_file())].path == "composition.json",
        "actual composition member",
    )?;
    let mut found_base = false;
    let mut found_adapter = false;
    for file in snapshot.tensors().contract().files() {
        let member = &model.files()[usize::from(file.file_index)];
        let elements: u64 = file
            .tensors
            .iter()
            .map(|t| t.shape.iter().product::<u64>())
            .sum();
        match member.role {
            CellFileRoleV1::Base => {
                ensure(
                    !found_base
                        && file.tensors.len() == 272
                        && elements == 134515008
                        && file
                            .tensors
                            .iter()
                            .all(|t| t.dtype == CellTensorDTypeV1::Bf16),
                    "complete real BF16 base roster",
                )?;
                found_base = true;
            }
            CellFileRoleV1::Adapter => {
                ensure(
                    !found_adapter
                        && file.tensors.len() == 120
                        && elements == 230400
                        && file
                            .tensors
                            .iter()
                            .all(|t| t.dtype == CellTensorDTypeV1::F32),
                    "complete real F32 adapter roster",
                )?;
                found_adapter = true;
            }
            _ => return Err("unexpected tensor-bearing role".into()),
        }
    }
    ensure(
        found_base && found_adapter == adapter,
        "complete base and requested adapter coverage",
    )
}

pub(super) fn snapshot_inputs(
    materials: &Path,
    runtime: &Path,
    root: &Path,
    adapter: bool,
    deadline: Instant,
) -> Result<()> {
    fresh_dir(root)?;
    fresh_dir(&root.join("base"))?;
    fresh_dir(&root.join("environment"))?;
    if adapter {
        fresh_dir(&root.join("adapter"))?;
    }
    for &(name, size, sha) in BASE.iter().chain(if adapter { ADAPTER } else { &[] }) {
        copy_pinned(
            &materials.join(name),
            &root.join(name),
            size,
            pin(sha)?,
            deadline,
        )?;
    }
    for &(name, size, sha) in ENVIRONMENT {
        copy_pinned(
            &runtime.join(name),
            &root.join("environment").join(name),
            size,
            pin(sha)?,
            deadline,
        )?;
    }
    write_new(
        &root.join("baseline-composition.json"),
        &composition(false)?,
    )?;
    if adapter {
        write_new(
            &root.join("successor-composition.json"),
            &composition(true)?,
        )?;
    }
    Ok(())
}
fn tensor_specs(path: &Path) -> Result<Vec<CellTensorSpecV1>> {
    let (mut file, before) = open_regular(path)?;
    let mut length = [0; 8];
    file.read_exact(&mut length)?;
    let length = u64::from_le_bytes(length);
    ensure(length > 0 && length <= 1 << 20, "dense bounded header")?;
    let mut bytes = vec![0; length as usize];
    file.read_exact(&mut bytes)?;
    unchanged(&file, &before)?;
    // The existing strict reader below validates duplicate keys, offsets and
    // every actual byte before this discovered roster can form a ready plan.
    let header: BTreeMap<String, Value> = serde_json::from_slice(&bytes)?;
    header
        .into_iter()
        .filter(|(name, _)| name != "__metadata__")
        .map(|(name, value)| {
            let dtype = match value["dtype"].as_str() {
                Some("BF16") => CellTensorDTypeV1::Bf16,
                Some("F32") => CellTensorDTypeV1::F32,
                Some("F16") => CellTensorDTypeV1::F16,
                _ => return Err("unsupported dense dtype".into()),
            };
            let shape = value["shape"]
                .as_array()
                .ok_or("tensor shape")?
                .iter()
                .map(|v| v.as_u64().ok_or_else(|| "unsigned dense dimension".into()))
                .collect::<Result<Vec<_>>>()?;
            Ok(CellTensorSpecV1 { name, dtype, shape })
        })
        .collect()
}
fn pack(
    store: &CellStoreV1,
    input: &Path,
    context: &CellContextV1,
    deadline: Instant,
) -> Result<CellManifestV1> {
    Ok(store.pack_file_batched_with_deadline(
        input,
        context.clone(),
        CHUNK_BYTES,
        deadline.min(Instant::now() + Duration::from_secs(60)),
    )?)
}
fn entry(
    path: &str,
    role: CellFileRoleV1,
    manifest: &CellManifestV1,
    dependencies: Vec<u16>,
) -> CellClosureFileV1 {
    CellClosureFileV1 {
        path: path.into(),
        role,
        manifest: manifest.id(),
        payload_sha256: manifest.payload_sha256(),
        payload_bytes: manifest.size(),
        dependencies,
    }
}
fn build_release(
    store: &CellStoreV1,
    inputs: &Path,
    environment: &CellReleaseClosureV1,
    env_manifests: &[CellManifestV1],
    previous: Option<&Release>,
    deadline: Instant,
) -> Result<Release> {
    let adapter = previous.is_some();
    let parent = previous.map_or_else(
        || digest(b"public-upstream:12fd25f77366fa6b3b4b768ec3050bf629380bac"),
        |r| r.snapshot.version().model().id(),
    );
    let ctx = context(environment.id(), parent)?;
    let mut members = BTreeMap::new();
    for &(name, _, _) in BASE.iter().chain(if adapter { ADAPTER } else { &[] }) {
        // Use the public pack owner again for the new parent context. It
        // validates actual bytes and deduplicates existing content; the cost
        // remains in this original source preparation deadline.
        let manifest = pack(store, &inputs.join(name), &ctx, deadline)?;
        members.insert(name.to_owned(), manifest);
    }
    members.insert(
        "composition.json".into(),
        pack(
            store,
            &inputs.join(if adapter {
                "successor-composition.json"
            } else {
                "baseline-composition.json"
            }),
            &ctx,
            deadline,
        )?,
    );
    let names: Vec<_> = members.keys().cloned().collect();
    let composition_index = names
        .iter()
        .position(|p| p == "composition.json")
        .ok_or("composition index")? as u16;
    let base_index = names
        .iter()
        .position(|p| p == "base/model.safetensors")
        .ok_or("base index")? as u16;
    let mut files = Vec::new();
    for (index, (name, manifest)) in members.iter().enumerate() {
        let dependencies = if name == "composition.json" {
            (0..names.len())
                .filter(|&i| i != index)
                .map(|i| i as u16)
                .collect()
        } else if role(name) == CellFileRoleV1::Base {
            names
                .iter()
                .enumerate()
                .filter(|(_, p)| p.starts_with("base/") && **p != *name)
                .map(|(i, _)| i as u16)
                .collect()
        } else if role(name) == CellFileRoleV1::Adapter {
            names
                .iter()
                .enumerate()
                .filter(|(i, p)| {
                    *i == usize::from(base_index) || (p.starts_with("adapter/") && **p != *name)
                })
                .map(|(i, _)| i as u16)
                .collect()
        } else {
            vec![]
        };
        files.push(entry(name, role(name), manifest, dependencies));
    }
    let closure = CellReleaseClosureV1::new(
        ctx,
        if adapter { 2 } else { 1 },
        digest(MODEL_PROFILE.as_bytes()),
        vec![composition_index],
        files,
    )?;
    let model = CellModelReleaseRootV1::new(
        closure,
        previous
            .map(|r| vec![r.snapshot.version().model().id()])
            .unwrap_or_default(),
    )?;
    let tensor_files = model
        .closure()
        .files()
        .iter()
        .enumerate()
        .filter(|(_, f)| matches!(f.role, CellFileRoleV1::Base | CellFileRoleV1::Adapter))
        .map(|(index, file)| {
            Ok(CellTensorFileV1 {
                file_index: index as u16,
                tensors: tensor_specs(&inputs.join(&file.path))?,
            })
        })
        .collect::<Result<Vec<_>>>()?;
    let contract = CellTensorContractV1::new(model.id(), tensor_files)?;
    for file in contract.files() {
        check(deadline)?;
        let (mut input, before) = open_regular(
            &inputs.join(&model.closure().files()[usize::from(file.file_index)].path),
        )?;
        contract.verify_reader(&model, contract.id(), file.file_index, &mut input, deadline)?;
        unchanged(&input, &before)?;
    }
    let tensors = CellTensorModelManifestV1::new(model.clone(), contract)?;
    let mut manifests = env_manifests.to_vec();
    manifests.extend(members.into_values());
    manifests.sort_by_key(CellManifestV1::id);
    let version = CellVersionManifestV1::new(model, environment.clone(), manifests)?;
    let snapshot = CellReleaseSnapshotV1::new(
        version,
        tensors,
        composition_index,
        digest(PROFILE.as_bytes()),
    )?;
    validate_profile(&snapshot, adapter)?;
    let model = owner(snapshot.version().model().closure(), adapter, false);
    let environment_owner = owner(environment, false, true);
    let expected = CellVersionLoaderContextV1 {
        commitment: snapshot.version().commitment(),
        model: &model,
        environment: &environment_owner,
    };
    let mut capture = CellContentReadSessionV2::new(local_limits(deadline), 1)?;
    let content =
        CellVersionContentV2::capture_cached(snapshot.version(), store, &expected, &mut capture)?;
    let bindings = snapshot
        .version()
        .manifests()
        .iter()
        .map(|m| {
            Ok(CellBep52StorageBindingV2::from_pinned_store(
                m,
                m.id(),
                m.context(),
                store,
                local_limits(deadline),
            )?)
        })
        .collect::<Result<Vec<_>>>()?;
    let plan = CellBep52ReleaseContentPlanV3::new(content, &expected, bindings)?;
    Ok(Release {
        snapshot,
        plan,
        model,
        environment: environment_owner,
    })
}
pub(super) fn prepare(args: &BTreeMap<String, String>, deadline: Instant) -> Result<Value> {
    let mut phases = Vec::new();
    let timer = PhaseTimer::start()?;
    let root = Path::new(&args["--output"]);
    fresh_dir(root)?;
    let inputs = root.join("inputs");
    snapshot_inputs(
        Path::new(&args["--materials"]),
        Path::new(&args["--runtime"]),
        &inputs,
        true,
        deadline,
    )?;
    let store = CellStoreV1::open(&root.join("source.sqlite"), config())?;
    let ctx = context(
        digest(ENV_PROFILE.as_bytes()),
        digest(b"external-runtime-requirements-origin-v1"),
    )?;
    let mut manifests = Vec::new();
    let mut files = Vec::new();
    for &(name, _, _) in ENVIRONMENT {
        let manifest = pack(
            &store,
            &inputs.join("environment").join(name),
            &ctx,
            deadline,
        )?;
        files.push(entry(
            name,
            CellFileRoleV1::Configuration,
            &manifest,
            vec![],
        ));
        manifests.push(manifest);
    }
    let environment = CellReleaseClosureV1::new(
        ctx,
        1,
        digest(ENV_PROFILE.as_bytes()),
        (0..files.len() as u16).collect(),
        files,
    )?;
    timer.finish(
        "input_snapshots_and_external_requirements_pack",
        &mut phases,
    )?;
    let timer = PhaseTimer::start()?;
    let baseline = build_release(&store, &inputs, &environment, &manifests, None, deadline)?;
    timer.finish(
        "baseline_pack_strict_tensors_and_content_capture",
        &mut phases,
    )?;
    let timer = PhaseTimer::start()?;
    let successor = build_release(
        &store,
        &inputs,
        &environment,
        &manifests,
        Some(&baseline),
        deadline,
    )?;
    timer.finish(
        "successor_repack_strict_tensors_and_content_capture",
        &mut phases,
    )?;
    let control = ControlWire {
        schema: PROFILE.into(),
        baseline: encode_release(&baseline),
        successor: encode_release(&successor),
    };
    let bytes = serde_json::to_vec(&control)?;
    ensure(bytes.len() <= 1 << 20, "control bound")?;
    write_new(&root.join("control.json"), &bytes)?;
    let checked = load(&root.join("control.json"), digest(&bytes))?;
    let delta = network_members(&checked)?;
    Ok(
        json!({"event":"semantic_release_prepared","control_sha256":hex::encode(digest(&bytes)),
        "baseline_snapshot":hex::encode(baseline.snapshot.commitment()),"successor_snapshot":hex::encode(successor.snapshot.commitment()),
        "successor_plan":hex::encode(successor.plan.commitment()),"baseline_members":baseline.plan.transport().bindings().len(),
        "successor_members":successor.plan.transport().bindings().len(),"delta_members":delta,"tensor_files":2,
        "base_tensors":272,"adapter_tensors":120,"external_python_libraries_included_as_payload":false,
        "separate_base_adapter_members":true,"original_wire_and_storage_formats":true,"phases":phases}),
    )
}
pub(super) fn network_members(control: &Control) -> Result<Vec<usize>> {
    let existing: BTreeSet<_> = control
        .baseline
        .plan
        .transport()
        .bindings()
        .iter()
        .flat_map(|b| b.manifest().chunks().iter().map(|c| c.sha256))
        .collect();
    let mut changed = Vec::new();
    for (index, binding) in control
        .successor
        .plan
        .transport()
        .bindings()
        .iter()
        .enumerate()
    {
        let chunks = binding.manifest().chunks();
        if chunks.iter().any(|c| !existing.contains(&c.sha256)) {
            ensure(
                chunks.iter().all(|c| !existing.contains(&c.sha256)),
                "this fixed delta has no partial member ambiguity",
            )?;
            let file = control
                .successor
                .snapshot
                .version()
                .model()
                .closure()
                .files()
                .iter()
                .find(|f| f.manifest == binding.manifest_id())
                .ok_or("delta model membership")?;
            ensure(
                file.path.starts_with("adapter/") || file.path == "composition.json",
                "only adapter and composition are new",
            )?;
            changed.push(index);
        }
    }
    ensure(
        changed.len() == 4,
        "three adapter files and one composition delta",
    )?;
    Ok(changed)
}
