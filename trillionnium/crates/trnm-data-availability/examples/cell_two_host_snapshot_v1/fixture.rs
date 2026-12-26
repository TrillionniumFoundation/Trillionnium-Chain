//! A declared F32 byte fixture; no Hepta artifact or model adoption is inferred.
use super::*;

pub(super) const ELEMENTS: u64 = 16_384;
pub(super) const RULES: &[u8] =
    br#"{"format":"exact-dense-twohost-bytes-v1","weights":"base.safetensors"}"#;
pub(super) const ENVIRONMENT: &[u8] = b"explicit-data-only-fixture-environment-no-execution-v1";

fn context(runtime: [u8; 32]) -> CellContextV1 {
    CellContextV1 {
        family: "twohost-dense-byte-fixture-v1".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime,
    }
}

fn dense() -> Vec<u8> {
    let header = format!(
        "{{\"weight\":{{\"dtype\":\"F32\",\"shape\":[{ELEMENTS}],\"data_offsets\":[0,{}]}}}}",
        ELEMENTS * 4
    );
    let mut bytes = (header.len() as u64).to_le_bytes().to_vec();
    bytes.extend_from_slice(header.as_bytes());
    for index in 0..ELEMENTS {
        bytes.extend_from_slice(&(index as f32).to_le_bytes());
    }
    bytes
}

fn owner(
    closure: &CellReleaseClosureV1,
    required_roles: Vec<CellFileRoleV1>,
) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles,
        max_payload_bytes: LOCAL_BYTES,
        max_chunks: LOCAL_CHUNKS,
    }
}

pub(super) fn prepare(root: &Path) -> Result<Value> {
    fs::create_dir(root)?;
    let store = CellStoreV1::open(&root.join("source.sqlite"), config())?;
    let deadline = Instant::now() + Duration::from_secs(30);
    let cancelled = AtomicBool::new(false);
    let raw = root.join("prepared-payloads");
    fs::create_dir(&raw)?;
    let mut manifests = Vec::new();
    let mut add = |context: CellContextV1,
                   bytes: &[u8],
                   path: &str,
                   role: CellFileRoleV1,
                   dependencies: Vec<u16>|
     -> Result<CellClosureFileV1> {
        check(deadline, &cancelled)?;
        let source = raw.join(path);
        write_new(&source, bytes)?;
        let manifest = store.pack_file(&source, context, 16_384)?;
        check(deadline, &cancelled)?;
        ensure(
            manifest.size() == bytes.len() as u64
                && manifest.payload_sha256() == <[u8; 32]>::from(Sha256::digest(bytes)),
            "packed exact source fixture bytes",
        )?;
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
    let env_context = context([5; 32]);
    let environment_file = add(
        env_context.clone(),
        ENVIRONMENT,
        "environment.txt",
        CellFileRoleV1::Configuration,
        vec![],
    )?;
    let environment =
        CellReleaseClosureV1::new(env_context, 1, [6; 32], vec![0], vec![environment_file])?;
    let model_context = context(environment.id());
    let files = vec![
        add(
            model_context.clone(),
            &dense(),
            "base.safetensors",
            CellFileRoleV1::Base,
            vec![1, 2],
        )?,
        add(
            model_context.clone(),
            RULES,
            "rules.json",
            CellFileRoleV1::Configuration,
            vec![],
        )?,
        add(
            model_context.clone(),
            br#"{"vocabulary":["yes","no"]}"#,
            "tokenizer.json",
            CellFileRoleV1::Tokenizer,
            vec![],
        )?,
    ];
    let closure = CellReleaseClosureV1::new(model_context, 2, [7; 32], vec![0], files)?;
    let root_manifest = CellModelReleaseRootV1::new(closure, vec![])?;
    let tensors = CellTensorModelManifestV1::new(
        root_manifest.clone(),
        CellTensorContractV1::new(
            root_manifest.id(),
            vec![CellTensorFileV1 {
                file_index: 0,
                tensors: vec![CellTensorSpecV1 {
                    name: "weight".into(),
                    dtype: CellTensorDTypeV1::F32,
                    shape: vec![ELEMENTS],
                }],
            }],
        )?,
    )?;
    manifests.sort_by_key(CellManifestV1::id);
    let version = CellVersionManifestV1::new(root_manifest, environment, manifests)?;
    let snapshot = CellReleaseSnapshotV1::new(version, tensors, 1, [8; 32])?;
    let model = owner(
        snapshot.version().model().closure(),
        vec![
            CellFileRoleV1::Base,
            CellFileRoleV1::Configuration,
            CellFileRoleV1::Tokenizer,
        ],
    );
    let environment = owner(
        snapshot.version().environment(),
        vec![CellFileRoleV1::Configuration],
    );
    let expected = CellVersionLoaderContextV1 {
        commitment: snapshot.version().commitment(),
        model: &model,
        environment: &environment,
    };
    let bindings = snapshot
        .version()
        .manifests()
        .iter()
        .map(|manifest| {
            CellBep52StorageBindingV2::from_pinned_store(
                manifest,
                manifest.id(),
                manifest.context(),
                &store,
                CellReleaseLimitsV1 {
                    max_payload_bytes: LOCAL_BYTES,
                    max_chunks: LOCAL_CHUNKS,
                    deadline,
                },
            )
        })
        .collect::<CellResultV1<Vec<_>>>()?;
    let plan = CellBep52ReleasePlanV2::new(snapshot.version().clone(), &expected, bindings)?;
    let control = control::Control {
        schema: "trnm-twohost-dense-controller-v1".into(),
        snapshot_pin: hex::encode(snapshot.commitment()),
        version_pin: hex::encode(snapshot.version().commitment()),
        plan_pin: hex::encode(plan.commitment()),
        composition_profile: [8; 32],
        model: control::OwnerWire::from_owner(&model),
        environment: control::OwnerWire::from_owner(&environment),
        snapshot_hex: hex::encode(snapshot.encode()),
        mappings: plan
            .bindings()
            .iter()
            .map(|binding| control::MappingWire {
                manifest: binding.manifest_id(),
                mapping: binding.mapping_id(),
                bytes_hex: hex::encode(binding.mapping_bytes()),
            })
            .collect(),
    };
    let bytes = serde_json::to_vec(&control)?;
    ensure(
        bytes.len() as u64 <= control::CONTROL_MAX,
        "controller serialization bound",
    )?;
    write_new(&root.join("control.json"), &bytes)?;
    let pin: [u8; 32] = Sha256::digest(&bytes).into();
    let loaded = control::load(&root.join("control.json"), pin)?;
    let readback = loaded.snapshot.version().verify_cached(
        &store,
        &loaded.expected().version,
        CellReleaseLimitsV1 {
            max_payload_bytes: LOCAL_BYTES,
            max_chunks: LOCAL_CHUNKS,
            deadline,
        },
    )?;
    Ok(
        json!({ "event":"prepared", "schema":"trnm-twohost-dense-fixture-v1",
        "control_sha256":hex::encode(pin), "snapshot":hex::encode(snapshot.commitment()),
        "plan":hex::encode(plan.commitment()), "payload_bytes":plan.payload_bytes(), "chunks":plan.chunks(),
        "members":readback.manifests, "typed_elements":ELEMENTS,
        "source_cache_bytes":"actual SQLite chunks; receiver receives metadata only",
        "full_model_or_hepta_adoption":false, "performance_measurement":false }),
    )
}
