use super::*;
use std::collections::BTreeSet;

const PUBLIC: &[(&str, u64, &str)] = &[
    (
        "README.md",
        6772,
        "4f97533ad95b1b2fea15fbc075c01b94578ebdd7c8138888fa43fa3abd530dc4",
    ),
    (
        "config.json",
        861,
        "8eb740e8bbe4cff95ea7b4588d17a2432deb16e8075bc5828ff7ba9be94d982a",
    ),
    (
        "generation_config.json",
        132,
        "87b916edaaab66b3899b9d0dd0752727dff6666686da0504d89ae0a6e055a013",
    ),
    ("model.safetensors", 269060552, WEIGHT_SHA),
    (
        "special_tokens_map.json",
        655,
        "2b7379f3ae813529281a5c602bc5a11c1d4e0a99107aaa597fe936c1e813ca52",
    ),
    (
        "tokenizer.json",
        2104556,
        "9ca9acddb6525a194ec8ac7a87f24fbba7232a9a15ffa1af0c1224fcd888e47c",
    ),
    (
        "tokenizer_config.json",
        3764,
        "4ec77d44f62efeb38d7e044a1db318f6a939438425312dfa333b8382dbad98df",
    ),
];
fn context(runtime: CellDigestV1) -> Result<CellContextV1> {
    Ok(CellContextV1 {
        family: "smollm2-135m-public-inference-v1".into(),
        base: bytes32(WEIGHT_SHA)?,
        parent: digest(b"public-upstream-revision:12fd25f77366fa6b3b4b768ec3050bf629380bac"),
        tokenizer: bytes32("a1883207efeacecee399f4dc699d2b547eb2d6ddb7500522933ed76c1521fb93")?,
        layout: digest(MODEL_PROFILE.as_bytes()),
        runtime,
    })
}
fn pack(
    store: &CellStoreV1,
    manifests: &mut Vec<CellManifestV1>,
    context: &CellContextV1,
    input: &Path,
    path: &str,
    role: CellFileRoleV1,
    dependencies: Vec<u16>,
) -> Result<CellClosureFileV1> {
    let manifest = store.pack_file(input, context.clone(), MAX_CHUNK_BYTES)?;
    let entry = CellClosureFileV1 {
        path: path.into(),
        role,
        manifest: manifest.id(),
        payload_sha256: manifest.payload_sha256(),
        payload_bytes: manifest.size(),
        dependencies,
    };
    manifests.push(manifest);
    Ok(entry)
}
fn tensors(path: &Path) -> Result<Vec<CellTensorSpecV1>> {
    let mut file = File::open(path)?;
    let mut len = [0_u8; 8];
    file.read_exact(&mut len)?;
    let n = u64::from_le_bytes(len);
    check(n > 0 && n <= 1 << 20, "bounded real safetensors header")?;
    let mut raw = vec![0; n as usize];
    file.read_exact(&mut raw)?;
    let header: Value = serde_json::from_slice(&raw)?;
    let mut out = Vec::new();
    for (name, spec) in header.as_object().ok_or("tensor header object")? {
        if name == "__metadata__" {
            continue;
        }
        let dtype = match text(spec, "dtype")? {
            "BF16" => CellTensorDTypeV1::Bf16,
            "F16" => CellTensorDTypeV1::F16,
            "F32" => CellTensorDTypeV1::F32,
            _ => return Err("real model dense dtype not supported".into()),
        };
        let shape = spec["shape"]
            .as_array()
            .ok_or("tensor shape")?
            .iter()
            .map(|v| v.as_u64().ok_or("positive tensor dimension"))
            .collect::<std::result::Result<Vec<_>, _>>()?;
        out.push(CellTensorSpecV1 {
            name: name.clone(),
            dtype,
            shape,
        });
    }
    out.sort_by(|a, b| a.name.cmp(&b.name));
    check(!out.is_empty(), "complete real tensor roster")?;
    Ok(out)
}
pub(super) fn run(args: &BTreeMap<String, String>) -> Result<()> {
    let started = Instant::now();
    let materials = PathBuf::from(arg(args, "--materials")?);
    let env = PathBuf::from(arg(args, "--environment")?);
    let output = PathBuf::from(arg(args, "--output")?);
    check(!output.exists(), "fresh producer output directory")?;
    fs::create_dir(&output)?;
    let deadline = Instant::now() + Duration::from_secs(OPERATION_SECONDS);
    let mut public_files = Vec::new();
    for &(name, size, pin) in PUBLIC {
        let path = materials.join(name);
        check(
            fs::symlink_metadata(&path)?.is_file(),
            "ordinary public model file",
        )?;
        check(
            fs::metadata(&path)?.len() == size && hex::encode(file_sha(&path)?) == pin,
            "all seven actual public pins",
        )?;
        public_files.push(json!({"path":name,"size":size,"sha256":pin}));
    }
    check(
        hex::encode(file_sha(&env.join("inference.py"))?) == WORKER_SHA,
        "reviewed runtime worker source",
    )?;
    let abi = read_json(&env.join("runtime-abi.json"), 1 << 20)?;
    check(
        text(&abi, "profile")? == "smollm2-135m-fp32-eager-greedy8-functional-v1"
            && text(&abi, "device")? == "cpu"
            && text(&abi, "source_sha256")? == WORKER_SHA,
        "explicit CPU runtime ABI",
    )?;
    check(
        abi["packages"]["torch"] == "2.9.1+cpu" && abi["packages"]["transformers"] == "4.57.3",
        "fixed runtime packages",
    )?;
    let full = output.join("producer.sqlite");
    let store = CellStoreV1::open(&full, config())?;
    let mut manifests = Vec::new();
    let environment_context = context(digest(ENV_PROFILE.as_bytes()))?;
    let mut environment_files = Vec::new();
    for name in ["inference.py", "requirements.lock", "runtime-abi.json"] {
        environment_files.push(pack(
            &store,
            &mut manifests,
            &environment_context,
            &env.join(name),
            name,
            CellFileRoleV1::Configuration,
            vec![],
        )?);
    }
    let environment = CellReleaseClosureV1::new(
        environment_context,
        1,
        digest(ENV_PROFILE.as_bytes()),
        vec![0, 1, 2],
        environment_files,
    )?;
    let model_context = context(environment.id())?;
    let composition = output.join("composition.json");
    fs::write(&composition, COMPOSITION.as_bytes())?;
    let mut names: Vec<&str> = PUBLIC.iter().map(|row| row.0).collect();
    names.push("composition.json");
    names.sort_unstable();
    let weight_index = names
        .iter()
        .position(|&name| name == "model.safetensors")
        .ok_or("weight file index")? as u16;
    let composition_index = names
        .iter()
        .position(|&name| name == "composition.json")
        .ok_or("composition file index")? as u16;
    let mut files = Vec::new();
    for (index, &name) in names.iter().enumerate() {
        let role = if name == "model.safetensors" {
            CellFileRoleV1::Base
        } else if [
            "tokenizer.json",
            "tokenizer_config.json",
            "special_tokens_map.json",
        ]
        .contains(&name)
        {
            CellFileRoleV1::Tokenizer
        } else {
            CellFileRoleV1::Configuration
        };
        let dependencies = if index == weight_index as usize {
            (0..names.len())
                .filter(|&other| other != index)
                .map(|other| other as u16)
                .collect()
        } else {
            vec![]
        };
        let path = if name == "composition.json" {
            composition.clone()
        } else {
            materials.join(name)
        };
        files.push(pack(
            &store,
            &mut manifests,
            &model_context,
            &path,
            name,
            role,
            dependencies,
        )?);
    }
    let model = CellModelReleaseRootV1::new(
        CellReleaseClosureV1::new(
            model_context,
            1,
            digest(MODEL_PROFILE.as_bytes()),
            vec![weight_index],
            files,
        )?,
        vec![],
    )?;
    let specs = tensors(&materials.join("model.safetensors"))?;
    let tensor_count = specs.len();
    let tensor_elements: u64 = specs
        .iter()
        .map(|spec| spec.shape.iter().product::<u64>())
        .sum();
    check(
        tensor_elements == 134515008,
        "actual complete pretrained parameter count",
    )?;
    let contract = CellTensorContractV1::new(
        model.id(),
        vec![CellTensorFileV1 {
            file_index: weight_index,
            tensors: specs,
        }],
    )?;
    contract.verify_reader(
        &model,
        contract.id(),
        weight_index,
        &mut File::open(materials.join("model.safetensors"))?,
        deadline,
    )?;
    let tensors = CellTensorModelManifestV1::new(model.clone(), contract)?;
    manifests.sort_by_key(CellManifestV1::id);
    let version = CellVersionManifestV1::new(model, environment, manifests)?;
    let snapshot = CellReleaseSnapshotV1::new(
        version.clone(),
        tensors,
        composition_index,
        digest(PROFILE.as_bytes()),
    )?;
    let (model_owner, environment_owner) = owners(&snapshot);
    let expected = CellVersionLoaderContextV1 {
        commitment: version.commitment(),
        model: &model_owner,
        environment: &environment_owner,
    };
    version.verify_cached(
        &store,
        &expected,
        CellReleaseLimitsV1 {
            max_payload_bytes: MAX_PAYLOAD,
            max_chunks: MAX_CHUNKS,
            deadline,
        },
    )?;
    let mut bindings = Vec::new();
    for manifest in version.manifests() {
        bindings.push(CellBep52StorageBindingV2::from_pinned_store(
            manifest,
            manifest.id(),
            manifest.context(),
            &store,
            CellReleaseLimitsV1 {
                max_payload_bytes: manifest.size(),
                max_chunks: manifest.chunks().len() as u64,
                deadline,
            },
        )?);
    }
    let plan = CellBep52ReleasePlanV2::new(version, &expected, bindings)?;
    let tensor_member = plan
        .bindings()
        .iter()
        .position(|b| hex::encode(b.manifest().payload_sha256()) == WEIGHT_SHA)
        .ok_or("real model member")?;
    let mut partitions = Vec::new();
    for peer in 0..2 {
        let path = output.join(format!("partial-{peer}.sqlite"));
        let partial = CellStoreV1::open(&path, config())?;
        let mut members = Vec::new();
        for (member, binding) in plan.bindings().iter().enumerate() {
            let manifest = binding.manifest();
            partial.put_manifest(manifest.id(), &manifest.encode())?;
            let selected: Vec<u32> = (0..manifest.chunks().len())
                .filter(|index| {
                    if member == tensor_member {
                        index % 2 == peer
                    } else {
                        peer == 0
                    }
                })
                .map(|index| index as u32)
                .collect();
            let mut held = BTreeSet::new();
            for &index in &selected {
                let chunk = &manifest.chunks()[index as usize];
                let bytes = store
                    .chunk(chunk.sha256)?
                    .ok_or("actual source chunk absent")?;
                binding.verify_storage_chunk(index, &bytes)?;
                partial.put_chunk(chunk, &bytes)?;
                held.insert(chunk.sha256);
            }
            let mut missing = Vec::new();
            for (index, chunk) in manifest.chunks().iter().enumerate() {
                let present = partial.chunk(chunk.sha256)?.is_some();
                check(
                    present == held.contains(&chunk.sha256),
                    "actual partial CAS piece identity",
                )?;
                if !present {
                    missing.push(index);
                }
            }
            if member == tensor_member {
                check(
                    !selected.is_empty() && !missing.is_empty(),
                    "each real tensor source is strictly partial",
                )?;
            }
            members.push(json!({"member":member,"manifest":hex::encode(manifest.id()),"selected_storage_pieces":selected,
                                "actual_missing_storage_pieces":missing}));
        }
        let usage = partial.cache_usage()?;
        partitions.push(
            json!({"peer":peer,"store":path,"actual_chunk_rows":usage.chunk_rows,
                              "logical_cache_bytes":usage.logical_bytes,"members":members}),
        );
    }
    let mappings: Vec<Value> = plan.bindings().iter().map(|binding| json!({
        "manifest":hex::encode(binding.manifest_id()),"mapping_pin":hex::encode(binding.mapping_id()),
        "mapping":hex::encode(binding.mapping_bytes()),"info_hash":hex::encode(binding.info_hash()),
        "metainfo":hex::encode(binding.metainfo_bytes())
    })).collect();
    write_json(
        &output.join("metadata.json"),
        &json!({
            "schema":"smollm-complete-bep52-bundle-v1","snapshot":hex::encode(snapshot.encode()),
            "snapshot_pin":hex::encode(snapshot.commitment()),"plan_pin":hex::encode(plan.commitment()),"mappings":mappings
        }),
    )?;
    let report = json!({"schema":"smollm-complete-release-preparation-v1","status":"pass",
        "source_commit":"7d056719c2e906337c65ff17c8c95619ab7cf297","public_files":public_files,
        "snapshot_pin":hex::encode(snapshot.commitment()),"version_pin":hex::encode(plan.version().commitment()),
        "plan_pin":hex::encode(plan.commitment()),"model_root":hex::encode(plan.version().model().id()),
        "environment_closure":hex::encode(plan.version().environment().id()),"tensor_contract":hex::encode(snapshot.tensors().contract().id()),
        "tensor_count":tensor_count,"tensor_elements":tensor_elements,"tensor_member":tensor_member,
        "model_files":plan.version().model().closure().files().len(),"environment_files":plan.version().environment().files().len(),
        "members":plan.bindings().len(),"payload_bytes":plan.payload_bytes(),"chunk_references":plan.chunks(),
        "partitions":partitions,"complete_producer_cas_retained":true,"public_raw_materials_retained":true,
        "source_processes_will_open_only_their_selected_partial_cas":true,
        "external_host_python_libraries_included_as_payload":false,
        "explicit_external_host_package_abi":abi,"preparation_ns":started.elapsed().as_nanos(),
        "hepta_final_use":false,"quality_gain_qualified":false});
    write_json(&output.join("prepare.json"), &report)?;
    println!("{}", serde_json::to_string(&report)?);
    Ok(())
}
