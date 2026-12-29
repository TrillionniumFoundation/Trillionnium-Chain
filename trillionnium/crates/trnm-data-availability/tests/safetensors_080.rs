//! Public format witness from safetensors 0.8.0. See fixtures/safetensors_080/generate.py.
//! Exact file and tensor reads only. No inference or release authorization.

use sha2::{Digest, Sha256};
use std::{
    fs,
    sync::atomic::AtomicBool,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;

const FILE: &str = "sample.safetensors";
const SHA256: &str = "fda498db4b4a3683ff5df5116f1302b863bf8d8c6a6a1afd3b3b52c002a3ffc2";

#[test]
fn official_safetensors_080_tmt1_and_resident_readback() {
    let bytes = hex::decode(include_str!("fixtures/safetensors_080/tensors.hex").trim()).unwrap();
    assert_eq!(bytes.len(), 172);
    assert_eq!(hex::encode(Sha256::digest(&bytes)), SHA256);
    let directory = tempfile::tempdir().unwrap();
    let input = directory.path().join(FILE);
    let cache = directory.path().join("cache.sqlite");
    fs::write(&input, &bytes).unwrap();

    let context = CellContextV1 {
        family: "safetensors-interop".into(),
        base: Sha256::digest(&bytes).into(),
        parent: [1; 32],
        tokenizer: [2; 32],
        layout: [3; 32],
        runtime: [4; 32],
    };
    let store = CellStoreV1::open(
        &cache,
        CellCacheConfigV4 {
            max_database_bytes: 8 * 1024 * 1024,
            max_logical_bytes: 1024 * 1024,
            max_chunk_rows: 16,
            max_manifest_rows: 16,
        },
    )
    .unwrap();
    let manifest = store.pack_file(&input, context.clone(), 16384).unwrap();
    assert_eq!(manifest.size(), bytes.len() as u64);
    assert_eq!(manifest.payload_sha256(), context.base);
    drop(store);

    let closure = CellReleaseClosureV1::new(
        context.clone(),
        1,
        [5; 32],
        vec![0],
        vec![CellClosureFileV1 {
            path: FILE.into(),
            role: CellFileRoleV1::Base,
            manifest: manifest.id(),
            payload_sha256: manifest.payload_sha256(),
            payload_bytes: manifest.size(),
            dependencies: vec![],
        }],
    )
    .unwrap();
    let expected = CellLoaderContextV1 {
        closure_id: closure.id(),
        context,
        selected_generation: 1,
        loader_profile: closure.loader_profile(),
        required_roles: vec![CellFileRoleV1::Base],
        max_payload_bytes: manifest.size(),
        max_chunks: 1,
    };
    let root = CellModelReleaseRootV1::new(closure, vec![]).unwrap();
    // The expected axes and C-order values are independent of the wire header.
    let tensors: [(&str, &[u64], &[f32]); 2] = [
        ("a_vector", &[3], &[3.75, -1.0, 0.0]),
        ("z_matrix", &[2, 3], &[-2.25, 0.5, 7.25, 1.125, -4.5, -0.0]),
    ];
    let contract = CellTensorContractV1::new(
        root.id(),
        vec![CellTensorFileV1 {
            file_index: 0,
            tensors: tensors
                .iter()
                .map(|&(name, shape, _)| CellTensorSpecV1 {
                    name: name.into(),
                    dtype: CellTensorDTypeV1::F32,
                    shape: shape.to_vec(),
                })
                .collect(),
        }],
    )
    .unwrap();
    let pin = contract.id();
    let deadline = Instant::now() + Duration::from_secs(10);
    let readback = contract
        .verify_reader(
            &root,
            pin,
            0,
            &mut fs::File::open(&input).unwrap(),
            deadline,
        )
        .unwrap();
    assert_eq!(readback.contract_id, pin);
    assert_eq!(readback.model_root, root.id());
    assert_eq!(readback.file_index, 0);
    assert_eq!(readback.tensor_count, tensors.len());
    assert_eq!(readback.payload_bytes, manifest.size());
    assert_eq!(hex::encode(readback.payload_sha256), SHA256);
    fs::remove_file(input).unwrap();

    let model = CellTensorModelManifestV1::new(root, contract).unwrap();
    let model_pin = model.id();
    let mut pool = CellResidencyV1::new(CellResidencyConfigV1 {
        max_resident_bytes: manifest.size(),
        max_resident_closures: 1,
        max_chunk_references: 1,
    })
    .unwrap();
    let stop = AtomicBool::new(false);
    let reopened = CellStoreV1::open_read_only(&cache).unwrap();
    pool.prepare_cached(
        &reopened,
        model.root().closure(),
        &expected,
        deadline,
        &stop,
    )
    .unwrap();
    drop(reopened);
    let resident = pool
        .admit_local_tensor_model(&model, model_pin, &expected, deadline, &stop)
        .unwrap();
    assert_eq!(resident.manifest_id(), model_pin);
    assert_eq!(resident.files().len(), 1);
    assert_eq!(resident.files()[0].readback(), &readback);
    for (name, shape, values) in tensors {
        let actual = resident.tensor(0, name).unwrap();
        assert_eq!(actual.name(), name);
        assert_eq!(actual.shape(), shape);
        assert_eq!(actual.dtype(), CellTensorDTypeV1::F32);
        let raw: Vec<u8> = values.iter().flat_map(|v| v.to_le_bytes()).collect();
        assert_eq!(actual.byte_length(), raw.len() as u64);
        let mut copied = vec![0; raw.len()];
        actual.copy_bytes(0, &mut copied).unwrap();
        assert_eq!(copied, raw);
        for (i, expected_value) in values.iter().enumerate() {
            assert_eq!(
                actual.read_f32(i as u64).unwrap().to_bits(),
                expected_value.to_bits()
            );
        }
    }
}
