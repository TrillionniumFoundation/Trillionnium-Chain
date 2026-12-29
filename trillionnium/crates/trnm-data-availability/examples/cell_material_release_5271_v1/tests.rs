use super::*;
use std::{ffi::CString, io::Cursor, os::unix::ffi::OsStrExt};

fn deadline() -> Instant {
    Instant::now() + Duration::from_secs(10)
}

#[test]
fn bounded_input_copy_requires_exact_bytes_and_refuses_special_paths() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let input = dir.path().join("input");
    let bytes = b"actual bounded input";
    fs::write(&input, bytes)?;
    let output = dir.path().join("copied");
    copy_pinned(
        &input,
        &output,
        bytes.len() as u64,
        digest(bytes),
        deadline(),
    )?;
    assert_eq!(fs::read(output)?, bytes);
    assert!(copy_pinned(
        &input,
        &dir.path().join("wrong"),
        bytes.len() as u64,
        [3; 32],
        deadline()
    )
    .is_err());
    let link = dir.path().join("link");
    std::os::unix::fs::symlink(&input, &link)?;
    assert!(open_regular(&link).is_err());
    let fifo = dir.path().join("fifo");
    let name = CString::new(fifo.as_os_str().as_bytes())?;
    // No writer exists; this test must never block while inspecting the FIFO.
    assert_eq!(unsafe { libc::mkfifo(name.as_ptr(), 0o600) }, 0);
    assert!(open_regular(&fifo).is_err());
    Ok(())
}

#[test]
fn bounded_metadata_and_descriptor_checks_refuse_changed_input() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("metadata");
    fs::write(&path, b"abcdef")?;
    assert!(bytes_pinned(&path, digest(b"abcdef"), 5).is_err());
    assert!(bytes_pinned(&path, [7; 32], 6).is_err());
    let (file, before) = open_regular(&path)?;
    fs::write(&path, b"changed bytes")?;
    assert!(unchanged(&file, &before).is_err());
    assert!(plan::load(&path, digest(b"changed bytes")).is_err());
    Ok(())
}

#[test]
fn original_deadline_and_create_only_output_remain_refusals() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("fixed");
    write_new(&path, b"first")?;
    assert!(write_new(&path, b"second").is_err());
    assert_eq!(fs::read(&path)?, b"first");
    assert!(copy_pinned(
        &path,
        &dir.path().join("expired"),
        5,
        digest(b"first"),
        Instant::now() - Duration::from_millis(1)
    )
    .is_err());
    assert!(!dir.path().join("expired").exists());
    assert!(operation("../bad", [1; 32], b"receiver").is_err());
    Ok(())
}

struct Tiny {
    _directory: tempfile::TempDir,
    store: CellStoreV1,
    model: CellTensorModelManifestV1,
    expected: CellLoaderContextV1,
    payloads: Vec<Vec<u8>>,
}
fn tiny() -> Result<Tiny> {
    let directory = tempfile::tempdir()?;
    let store = CellStoreV1::open(&directory.path().join("cache.sqlite"), config())?;
    let context = CellContextV1 {
        family: "functional-small-fixture-not-real-model".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime: [5; 32],
    };
    let mut payloads = Vec::new();
    for value in [2.0f32, 1.0f32] {
        let header = br#"{"weight":{"dtype":"F32","shape":[1],"data_offsets":[0,4]}}"#;
        let mut bytes = (header.len() as u64).to_le_bytes().to_vec();
        bytes.extend(header);
        bytes.extend(value.to_le_bytes());
        payloads.push(bytes);
    }
    payloads.push(b"declared composition bytes".to_vec());
    let names = [
        "adapter.safetensors",
        "base.safetensors",
        "composition.json",
    ];
    let roles = [
        CellFileRoleV1::Adapter,
        CellFileRoleV1::Base,
        CellFileRoleV1::Configuration,
    ];
    let mut files = Vec::new();
    for (index, bytes) in payloads.iter().enumerate() {
        let input = directory.path().join(names[index]);
        fs::write(&input, bytes)?;
        let manifest = store.pack_file_batched_with_deadline(
            &input,
            context.clone(),
            CHUNK_BYTES,
            deadline(),
        )?;
        files.push(CellClosureFileV1 {
            path: names[index].into(),
            role: roles[index],
            manifest: manifest.id(),
            payload_sha256: manifest.payload_sha256(),
            payload_bytes: manifest.size(),
            dependencies: if index == 2 { vec![0, 1] } else { vec![] },
        });
    }
    let closure = CellReleaseClosureV1::new(context.clone(), 1, [6; 32], vec![2], files)?;
    let expected = CellLoaderContextV1 {
        closure_id: closure.id(),
        context,
        selected_generation: 1,
        loader_profile: [6; 32],
        required_roles: roles.to_vec(),
        max_payload_bytes: 1 << 20,
        max_chunks: 16,
    };
    let root = CellModelReleaseRootV1::new(closure, vec![])?;
    let specs = (0..2)
        .map(|file_index| CellTensorFileV1 {
            file_index,
            tensors: vec![CellTensorSpecV1 {
                name: "weight".into(),
                dtype: CellTensorDTypeV1::F32,
                shape: vec![1],
            }],
        })
        .collect();
    let contract = CellTensorContractV1::new(root.id(), specs)?;
    let model = CellTensorModelManifestV1::new(root, contract)?;
    Ok(Tiny {
        _directory: directory,
        store,
        model,
        expected,
        payloads,
    })
}

#[test]
fn real_two_container_parser_requires_adapter_coverage_and_actual_metadata() -> Result<()> {
    let f = tiny()?;
    let contract = f.model.contract();
    for index in 0..2 {
        contract.verify_reader(
            f.model.root(),
            contract.id(),
            index,
            &mut Cursor::new(&f.payloads[usize::from(index)]),
            deadline(),
        )?;
    }
    let missing =
        CellTensorContractV1::new(f.model.root().id(), vec![contract.files()[1].clone()])?;
    assert!(CellTensorModelManifestV1::new(f.model.root().clone(), missing).is_err());
    let mut wrong = contract.files().to_vec();
    wrong[0].tensors[0].shape = vec![2];
    let wrong = CellTensorContractV1::new(f.model.root().id(), wrong)?;
    assert!(wrong
        .verify_reader(
            f.model.root(),
            wrong.id(),
            0,
            &mut Cursor::new(&f.payloads[0]),
            deadline()
        )
        .is_err());
    let other = CellModelReleaseRootV1::new(f.model.root().closure().clone(), vec![[9; 32]])?;
    assert!(CellTensorModelManifestV1::new(other, contract.clone()).is_err());
    Ok(())
}

#[test]
fn ordinary_atomic_tma1_marker_requires_full_typed_bytes_and_never_replaces() -> Result<()> {
    let f = tiny()?;
    let output = f._directory.path().join("complete.tma1");
    let limits = CellReleaseFetchLimitsV1 {
        peer: CellPeerLimitsV1 {
            request_timeout: Duration::from_secs(1),
            overall_timeout: Duration::from_secs(10),
            max_cell_bytes: 1 << 20,
            parallelism: 1,
            max_connections: 1,
            max_response_bytes: 0,
        },
        release: CellReleaseLimitsV1 {
            max_payload_bytes: 1 << 20,
            max_chunks: 16,
            deadline: deadline(),
        },
    };
    let observed = fetch_tensor_model_to_file(
        &f.store,
        &f.model,
        (f.model.id(), &f.expected),
        &[],
        limits,
        &output,
    )?;
    assert_eq!(observed.tensor_files, 2);
    assert_eq!(observed.release.connection_attempts, 0);
    assert_eq!(observed.release.downloaded_bytes, 0);
    assert_eq!(fs::read(&output)?, f.model.encode());
    assert!(fetch_tensor_model_to_file(
        &f.store,
        &f.model,
        (f.model.id(), &f.expected),
        &[],
        limits,
        &output
    )
    .is_err());
    assert_eq!(fs::read(output)?, f.model.encode());
    let mut specs = f.model.contract().files().to_vec();
    specs[0].tensors[0].dtype = CellTensorDTypeV1::Bf16;
    let wrong = CellTensorModelManifestV1::new(
        f.model.root().clone(),
        CellTensorContractV1::new(f.model.root().id(), specs)?,
    )?;
    let rejected = f._directory.path().join("must-not-exist.tma1");
    assert!(fetch_tensor_model_to_file(
        &f.store,
        &wrong,
        (wrong.id(), &f.expected),
        &[],
        limits,
        &rejected
    )
    .is_err());
    assert!(!rejected.exists());
    Ok(())
}

#[test]
fn materialization_observation_v2_reports_argument_scope_without_isolation_claim() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let payload = b"ordinary test file";
    fs::write(dir.path().join("file.bin"), payload)?;
    let rows = vec![
        json!({"path":"file.bin","bytes":payload.len(),"sha256":hex::encode(digest(payload))}),
    ];
    let observation = run::materialization_observation(dir.path(), rows.clone());
    let roundtrip: Value = serde_json::from_slice(&serde_json::to_vec(&observation)?)?;
    let object = roundtrip
        .as_object()
        .ok_or("materialization observation object")?;
    let keys: std::collections::BTreeSet<_> = object.keys().map(String::as_str).collect();
    assert_eq!(
        keys,
        std::collections::BTreeSet::from([
            "schema",
            "version",
            "directory",
            "files",
            "only_new_cell_cache_used",
            "original_materials_directory_argument_supplied",
            "filesystem_access_isolation_enforced",
        ])
    );
    assert_eq!(
        roundtrip["schema"],
        "trnm-cell-materialization-observation-v2"
    );
    assert_eq!(roundtrip["version"], 2);
    assert_eq!(roundtrip["files"], json!(rows));
    assert_eq!(roundtrip["directory"], json!(dir.path()));
    assert_eq!(roundtrip["only_new_cell_cache_used"], true);
    assert_eq!(
        roundtrip["original_materials_directory_argument_supplied"],
        false
    );
    assert_eq!(roundtrip["filesystem_access_isolation_enforced"], false);
    assert!(!object.contains_key("original_materials_directory_available_to_consumer"));
    assert_eq!(fs::read(dir.path().join("file.bin"))?, payload);
    Ok(())
}
