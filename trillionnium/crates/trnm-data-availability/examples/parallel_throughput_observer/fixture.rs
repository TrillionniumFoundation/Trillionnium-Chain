//! Real, complete synthetic release metadata and a valid dense tensor file.
//! No model accuracy or execution authorization is inferred from this fixture.
use super::*;
use std::{collections::BTreeSet, path::PathBuf};

pub(super) struct Fixture {
    pub(super) _directory: tempfile::TempDir,
    pub(super) source_path: PathBuf,
    pub(super) binding: CellBep52StorageBindingV2,
    pub(super) plan: CellBep52ReleasePlanV2,
    pub(super) model: CellLoaderContextV1,
    pub(super) environment: CellLoaderContextV1,
    pub(super) member_index: usize,
    pub(super) tensor_contract: CellDigestV1,
    pub(super) fixture_preparation_ns: u128,
}

fn context(runtime: CellDigestV1) -> CellContextV1 {
    CellContextV1 {
        family: "bep52-parallel-observer-v1".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime,
    }
}

fn owner(closure: &CellReleaseClosureV1, roles: Vec<CellFileRoleV1>) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles: roles,
        max_payload_bytes: 64 << 20,
        max_chunks: 32,
    }
}

pub(super) fn create(payload_bytes: usize) -> Result<Fixture, Box<dyn Error>> {
    let start = Instant::now();
    let directory = tempfile::tempdir()?;
    let source_path = directory.path().join("source.sqlite");
    let store = CellStoreV1::open(&source_path, config())?;
    let deadline = Instant::now() + Duration::from_secs(30);
    let tensor_count = (payload_bytes - 4104) / 4;
    assert_eq!(tensor_count * 4 + 4104, payload_bytes);
    let mut header = serde_json::to_vec(&json!({"weight":{
        "dtype":"F32", "shape":[tensor_count], "data_offsets":[0,tensor_count*4]
    }}))?;
    assert!(header.len() <= 4096);
    header.resize(4096, b' ');
    let mut dense = Vec::with_capacity(payload_bytes);
    dense.extend_from_slice(&4096_u64.to_le_bytes());
    dense.extend_from_slice(&header);
    for index in 0..tensor_count {
        dense.extend_from_slice(&(index as f32).to_le_bytes());
    }
    assert_eq!(dense.len(), payload_bytes);
    let mut manifests = Vec::new();
    let mut file = |ctx: CellContextV1,
                    bytes: &[u8],
                    path: &str,
                    role: CellFileRoleV1,
                    dependencies: Vec<u16>|
     -> CellResultV1<CellClosureFileV1> {
        let input = directory.path().join(path);
        fs::write(&input, bytes)?;
        let manifest = store.pack_file(&input, ctx, MAX_CHUNK_BYTES)?;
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
    };
    let environment_context = context([5; 32]);
    let environment_file = file(
        environment_context.clone(),
        b"explicit-loopback-observer-runtime",
        "runtime.bin",
        CellFileRoleV1::Configuration,
        vec![],
    )?;
    let environment = CellReleaseClosureV1::new(
        environment_context,
        1,
        [6; 32],
        vec![0],
        vec![environment_file],
    )?;
    let model_context = context(environment.id());
    let model_files = vec![
        file(
            model_context.clone(),
            &dense,
            "base.safetensors",
            CellFileRoleV1::Base,
            vec![1, 2],
        )?,
        file(
            model_context.clone(),
            b"{\"format\":\"dense-observer-v1\",\"weights\":\"base.safetensors\"}",
            "rules.json",
            CellFileRoleV1::Configuration,
            vec![],
        )?,
        file(
            model_context.clone(),
            b"{\"vocabulary\":[\"yes\",\"no\"]}",
            "tokenizer.json",
            CellFileRoleV1::Tokenizer,
            vec![],
        )?,
    ];
    let member_id = model_files[0].manifest;
    let model = CellReleaseClosureV1::new(model_context, 2, [7; 32], vec![0], model_files)?;
    let model_root = CellModelReleaseRootV1::new(model, vec![])?;
    let tensor_contract = CellTensorContractV1::new(
        model_root.id(),
        vec![CellTensorFileV1 {
            file_index: 0,
            tensors: vec![CellTensorSpecV1 {
                name: "weight".into(),
                dtype: CellTensorDTypeV1::F32,
                shape: vec![tensor_count as u64],
            }],
        }],
    )?;
    tensor_contract.verify_reader(
        &model_root,
        tensor_contract.id(),
        0,
        &mut fs::File::open(directory.path().join("base.safetensors"))?,
        deadline,
    )?;
    manifests.sort_by_key(CellManifestV1::id);
    let version = CellVersionManifestV1::new(model_root, environment, manifests)?;
    let model = owner(
        version.model().closure(),
        vec![
            CellFileRoleV1::Base,
            CellFileRoleV1::Configuration,
            CellFileRoleV1::Tokenizer,
        ],
    );
    let environment = owner(version.environment(), vec![CellFileRoleV1::Configuration]);
    let expected = CellVersionLoaderContextV1 {
        commitment: version.commitment(),
        model: &model,
        environment: &environment,
    };
    version.verify_cached(
        &store,
        &expected,
        CellReleaseLimitsV1 {
            max_payload_bytes: 64 << 20,
            max_chunks: 32,
            deadline,
        },
    )?;
    let bindings = version
        .manifests()
        .iter()
        .map(|manifest| {
            CellBep52StorageBindingV2::from_pinned_store(
                manifest,
                manifest.id(),
                manifest.context(),
                &store,
                CellReleaseLimitsV1 {
                    max_payload_bytes: manifest.size(),
                    max_chunks: manifest.chunks().len() as u64,
                    deadline,
                },
            )
        })
        .collect::<CellResultV1<Vec<_>>>()?;
    let plan = CellBep52ReleasePlanV2::new(version.clone(), &expected, bindings)?;
    let member_index = plan
        .bindings()
        .iter()
        .position(|binding| binding.manifest_id() == member_id)
        .ok_or("fixture member missing")?;
    let binding = plan.bindings()[member_index].clone();
    assert_eq!(binding.manifest().size(), payload_bytes as u64);
    assert_eq!(
        binding
            .manifest()
            .chunks()
            .iter()
            .map(|chunk| chunk.sha256)
            .collect::<BTreeSet<_>>()
            .len(),
        binding.manifest().chunks().len()
    );
    Ok(Fixture {
        _directory: directory,
        source_path,
        binding,
        plan,
        model,
        environment,
        member_index,
        tensor_contract: tensor_contract.id(),
        fixture_preparation_ns: start.elapsed().as_nanos(),
    })
}
