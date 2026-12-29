//! Real bounded safetensors byte streams, including valid-hash hostile files.

use std::{
    fs,
    io::{self, Cursor, Read, Seek, SeekFrom},
    time::{Duration, Instant},
};

use sha2::{Digest, Sha256};

use super::*;

const HEADER: &str = r#"{"__metadata__":{"format":"pt"},"a":{"dtype":"F32","shape":[2],"data_offsets":[0,8]},"b":{"dtype":"F16","shape":[2],"data_offsets":[8,12]},"c":{"dtype":"BF16","shape":[],"data_offsets":[12,14]}}"#;

fn deadline() -> Instant {
    Instant::now() + Duration::from_secs(5)
}

fn specs() -> Vec<CellTensorSpecV1> {
    vec![
        CellTensorSpecV1 {
            name: "a".into(),
            dtype: CellTensorDTypeV1::F32,
            shape: vec![2],
        },
        CellTensorSpecV1 {
            name: "b".into(),
            dtype: CellTensorDTypeV1::F16,
            shape: vec![2],
        },
        CellTensorSpecV1 {
            name: "c".into(),
            dtype: CellTensorDTypeV1::Bf16,
            shape: vec![],
        },
    ]
}

fn data() -> Vec<u8> {
    // F32 [1.0, -2.0], F16 [1.0, -2.0], scalar BF16 0.5.
    [
        1.0f32.to_le_bytes().as_slice(),
        (-2.0f32).to_le_bytes().as_slice(),
        0x3c00u16.to_le_bytes().as_slice(),
        0xc000u16.to_le_bytes().as_slice(),
        0x3f00u16.to_le_bytes().as_slice(),
    ]
    .concat()
}

fn container(header: &str, data: &[u8]) -> Vec<u8> {
    let mut header = header.as_bytes().to_vec();
    header.resize(header.len().next_multiple_of(8), b' ');
    [
        (header.len() as u64).to_le_bytes().as_slice(),
        &header,
        data,
    ]
    .concat()
}

fn root_with_files(files: &[(&str, CellFileRoleV1, &[u8])]) -> CellModelReleaseRootV1 {
    let context = CellContextV1 {
        family: "tensor-container-test".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime: [5; 32],
    };
    let entries = files
        .iter()
        .map(|(path, role, bytes)| {
            let payload_sha256: CellDigestV1 = Sha256::digest(bytes).into();
            let manifest = CellManifestV1::new(
                context.clone(),
                bytes.len() as u64,
                payload_sha256,
                16_384,
                bytes
                    .chunks(16_384)
                    .map(|chunk| CellChunkV1 {
                        size: chunk.len() as u32,
                        sha256: Sha256::digest(chunk).into(),
                    })
                    .collect(),
            )
            .unwrap();
            CellClosureFileV1 {
                path: (*path).into(),
                role: *role,
                manifest: manifest.id(),
                payload_sha256,
                payload_bytes: bytes.len() as u64,
                dependencies: vec![],
            }
        })
        .collect();
    CellModelReleaseRootV1::new(
        CellReleaseClosureV1::new(
            context,
            7,
            [6; 32],
            (0..files.len() as u16).collect(),
            entries,
        )
        .unwrap(),
        vec![],
    )
    .unwrap()
}

fn admitted(
    bytes: &[u8],
    tensors: Vec<CellTensorSpecV1>,
) -> (CellModelReleaseRootV1, CellTensorContractV1) {
    let root = root_with_files(&[("base.safetensors", CellFileRoleV1::Base, bytes)]);
    let contract = CellTensorContractV1::new(
        root.id(),
        vec![CellTensorFileV1 {
            file_index: 0,
            tensors,
        }],
    )
    .unwrap();
    (root, contract)
}

fn verify_hostile_bytes(bytes: &[u8]) -> CellResultV1<CellTensorReadbackV1> {
    // Rebind the TCM1, TCD1, TMR1 and TMT1 pins to each hostile file. Failure
    // therefore demonstrates parsing/roster protection, not a stale file hash.
    let (root, contract) = admitted(bytes, specs());
    contract.verify_reader(&root, contract.id(), 0, &mut Cursor::new(bytes), deadline())
}

#[test]
fn named_f32_view_selects_only_the_dense_f32_values() {
    let bytes = container(HEADER, &data());
    let (root, contract) = admitted(&bytes, specs());
    let model = CellTensorModelManifestV1::new(root, contract).unwrap();
    let pinned = model.id();
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("weights.safetensors");
    fs::write(&path, bytes).unwrap();
    let mut file = fs::File::open(&path).unwrap();
    let batch = model
        .verified_f32_batch(pinned, 0, "a", 1..2, &mut file, deadline())
        .unwrap();
    assert!(batch.map(f32::to_bits).eq([(-2.0f32).to_bits()]));
    let payload = fs::read(path).unwrap();
    let values = model
        .verified_f32_values(pinned, 0, "a", &payload, deadline())
        .unwrap();
    assert_eq!(values.len(), 2);
    assert!(values
        .map(f32::to_bits)
        .eq([1.0f32, -2.0].map(f32::to_bits)));
}

#[test]
fn tensor_real_file_all_supported_dtypes_scalar_and_metadata_hash_are_verified() {
    let raw = container(HEADER, &data());
    let (root, contract) = admitted(&raw, specs());
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("weights.safetensors");
    fs::write(&path, &raw).unwrap();
    let report = contract
        .verify_reader(
            &root,
            contract.id(),
            0,
            &mut fs::File::open(path).unwrap(),
            deadline(),
        )
        .unwrap();
    assert_eq!(report.contract_id, contract.id());
    assert_eq!(report.model_root, root.id());
    assert_eq!(report.tensor_count, 3);
    assert_eq!(report.file_index, 0);
    assert_eq!(report.payload_bytes, raw.len() as u64);
    assert_eq!(
        report.payload_sha256,
        <CellDigestV1>::from(Sha256::digest(&raw))
    );

    // Correct container metadata cannot excuse different actual tensor bytes.
    let mut changed = raw.clone();
    *changed.last_mut().unwrap() ^= 1;
    assert!(matches!(
        contract.verify_reader(
            &root,
            contract.id(),
            0,
            &mut Cursor::new(changed),
            deadline()
        ),
        Err(CellErrorV1::Invalid("tensor payload digest"))
    ));
    for changed in [
        raw[..raw.len() - 1].to_vec(),
        [raw.as_slice(), &[0]].concat(),
    ] {
        assert!(matches!(
            contract.verify_reader(
                &root,
                contract.id(),
                0,
                &mut Cursor::new(changed),
                deadline()
            ),
            Err(CellErrorV1::Invalid("tensor actual file length"))
        ));
    }
}

#[test]
fn tensor_correct_hash_garbage_and_oversized_or_invalid_header_are_refused() {
    assert!(verify_hostile_bytes(&[7; 64]).is_err());
    let raw = container(HEADER, &data());
    for length in [0u64, 1, 1_048_577, u64::MAX] {
        let mut changed = raw.clone();
        changed[..8].copy_from_slice(&length.to_le_bytes());
        assert!(matches!(
            verify_hostile_bytes(&changed),
            Err(CellErrorV1::Invalid("tensor header length"))
        ));
    }
    for header in [
        format!(" {HEADER}"),
        format!("{HEADER}\n"),
        format!("{HEADER}{{}}"),
        "{}".into(),
    ] {
        assert!(verify_hostile_bytes(&container(&header, &data())).is_err());
    }
}

#[test]
fn tensor_entry_sequence_cannot_replace_required_named_object() {
    let payload = data();
    for header in [
        HEADER.to_owned(),
        HEADER.replacen(
            r#"{"dtype":"F32","shape":[2],"data_offsets":[0,8]}"#,
            r#"{"data_offsets":[0,8],"shape":[2],"dtype":"F32"}"#,
            1,
        ),
    ] {
        let raw = container(&header, &payload);
        let report = verify_hostile_bytes(&raw).unwrap();
        assert_eq!(report.tensor_count, 3);
        assert_eq!(report.payload_bytes, raw.len() as u64);
        assert_eq!(
            report.payload_sha256,
            <CellDigestV1>::from(Sha256::digest(&raw))
        );
    }

    // Each array has the original field values and identical tensor data. The
    // pins cover its actual bytes, so rejection must come from the object rule.
    for (object, sequence) in [
        (
            r#"{"dtype":"F32","shape":[2],"data_offsets":[0,8]}"#,
            r#"["F32",[2],[0,8]]"#,
        ),
        (
            r#"{"dtype":"F16","shape":[2],"data_offsets":[8,12]}"#,
            r#"["F16",[2],[8,12]]"#,
        ),
        (
            r#"{"dtype":"BF16","shape":[],"data_offsets":[12,14]}"#,
            r#"["BF16",[],[12,14]]"#,
        ),
    ] {
        let header = HEADER.replacen(object, sequence, 1);
        assert!(
            matches!(
                verify_hostile_bytes(&container(&header, &payload)),
                Err(CellErrorV1::Invalid("tensor header JSON"))
            ),
            "expected a tensor header JSON error for: {header}"
        );
    }
}

#[test]
fn tensor_duplicate_names_escaped_aliases_fields_and_metadata_are_refused() {
    let entry = r#""a":{"dtype":"F32","shape":[2],"data_offsets":[0,8]}"#;
    for header in [
        HEADER.replacen(entry, &format!("{entry},{entry}"), 1),
        HEADER.replacen(
            entry,
            &format!("{entry},{}", entry.replacen("\"a\"", r#""\u0061""#, 1)),
            1,
        ),
        HEADER.replacen(
            "\"dtype\":\"F32\"",
            "\"dtype\":\"F16\",\"dtype\":\"F32\"",
            1,
        ),
        HEADER.replacen(
            "\"format\":\"pt\"",
            "\"format\":\"pt\",\"format\":\"pt\"",
            1,
        ),
        HEADER.replacen(
            "{\"__metadata__\":",
            "{\"__metadata__\":{},\"__metadata__\":",
            1,
        ),
        HEADER.replacen("\"shape\":[2]", "\"shape\":[2],\"strides\":[1]", 1),
        HEADER.replacen("\"format\":\"pt\"", "\"format\":42", 1),
        HEADER.replacen("\"dtype\":\"F32\"", "\"dtype\":{\"F32\":null}", 1),
        HEADER.replacen("\"dtype\":\"F32\"", "\"dtype\":[\"F32\"]", 1),
        HEADER.replacen("\"shape\":[2]", "\"shape\":[2.0]", 1),
        HEADER.replacen("\"shape\":[2]", "\"shape\":{\"0\":2}", 1),
        HEADER.replacen("\"shape\":[2],", "", 1),
        HEADER.replacen(
            "\"data_offsets\":[0,8]",
            "\"data_offsets\":{\"0\":0,\"1\":8}",
            1,
        ),
        HEADER.replacen("\"data_offsets\":[0,8]", "\"data_offsets\":[0,8,14]", 1),
    ] {
        assert!(
            matches!(
                verify_hostile_bytes(&container(&header, &data())),
                Err(CellErrorV1::Invalid("tensor header JSON"))
            ),
            "accepted malformed header: {header}"
        );
    }
}

#[test]
fn tensor_exact_roster_dtype_and_shape_cannot_be_replaced_by_equal_sized_data() {
    for header in [
        HEADER.replacen("\"F32\"", "\"F16\"", 1),
        HEADER.replacen("\"BF16\"", "\"I16\"", 1),
        HEADER.replacen("\"shape\":[2]", "\"shape\":[1,2]", 1),
        HEADER.replacen("\"a\":", "\"renamed\":", 1),
    ] {
        assert!(matches!(
            verify_hostile_bytes(&container(&header, &data())),
            Err(CellErrorV1::Invalid("tensor roster metadata"))
        ));
    }
    let mut missing: serde_json::Value = serde_json::from_str(HEADER).unwrap();
    missing.as_object_mut().unwrap().remove("c");
    assert!(matches!(
        verify_hostile_bytes(&container(&missing.to_string(), &data())),
        Err(CellErrorV1::Invalid("tensor roster coverage"))
    ));
    let mut extra: serde_json::Value = serde_json::from_str(HEADER).unwrap();
    extra["d"] = serde_json::json!({"dtype":"F32","shape":[],"data_offsets":[14,18]});
    assert!(matches!(
        verify_hostile_bytes(&container(
            &extra.to_string(),
            &[data(), vec![0; 4]].concat()
        )),
        Err(CellErrorV1::Invalid("tensor roster coverage"))
    ));
}

#[test]
fn tensor_offsets_reject_overlap_holes_trailing_and_wrong_element_bytes() {
    for (header, payload, expected) in [
        (
            HEADER
                .replace("[8,12]", "[6,10]")
                .replace("[12,14]", "[10,12]"),
            vec![0; 12],
            "tensor overlap or hole",
        ),
        (
            HEADER
                .replace("[8,12]", "[10,14]")
                .replace("[12,14]", "[14,16]"),
            vec![0; 16],
            "tensor overlap or hole",
        ),
        (HEADER.into(), vec![0; 16], "tensor trailing data"),
        (
            HEADER.replace("[0,8]", "[0,7]"),
            data(),
            "tensor data range",
        ),
        (
            HEADER.replace("[12,14]", "[12,18446744073709551615]"),
            data(),
            "tensor data range",
        ),
    ] {
        assert!(
            matches!(
                verify_hostile_bytes(&container(&header, &payload)),
                Err(CellErrorV1::Invalid(reason)) if reason == expected
            ),
            "wrong outcome for {expected}: {header}"
        );
    }
}

#[test]
fn tensor_contract_rejects_shape_overflow_dimension_rank_and_noncanonical_rosters() {
    for shape in [
        vec![u64::from(u32::MAX); 3],
        vec![u64::MAX],
        vec![0],
        vec![1; 9],
    ] {
        let mut tensors = specs();
        tensors[0].shape = shape;
        assert!(CellTensorContractV1::new(
            [1; 32],
            vec![CellTensorFileV1 {
                file_index: 0,
                tensors
            }]
        )
        .is_err());
    }
    for name in ["", "__metadata__", "a\0"] {
        let mut tensors = specs();
        tensors[0].name = name.into();
        assert!(CellTensorContractV1::new(
            [1; 32],
            vec![CellTensorFileV1 {
                file_index: 0,
                tensors
            }]
        )
        .is_err());
    }
    let mut names = specs();
    names.swap(0, 1);
    let duplicate = CellTensorFileV1 {
        file_index: 0,
        tensors: specs(),
    };
    assert!(CellTensorContractV1::new([1; 32], vec![duplicate.clone(), duplicate]).is_err());
    assert!(CellTensorContractV1::new(
        [1; 32],
        vec![CellTensorFileV1 {
            file_index: 0,
            tensors: names
        }]
    )
    .is_err());
}

#[test]
fn tensor_contract_and_model_wire_reject_downgrades_suffixes_and_source_transplants() {
    let raw = container(HEADER, &data());
    let (root, contract) = admitted(&raw, specs());
    let wire = contract.encode();
    assert_eq!(CellTensorContractV1::decode(&wire).unwrap(), contract);
    for end in 0..wire.len() {
        assert!(CellTensorContractV1::decode(&wire[..end]).is_err());
    }
    for offset in [3, 4, 5] {
        let mut changed = wire.clone();
        changed[offset] = if offset == 3 { b'2' } else { 2 };
        assert!(CellTensorContractV1::decode(&changed).is_err());
    }
    assert!(CellTensorContractV1::decode(&[wire.as_slice(), &[0]].concat()).is_err());
    assert!(contract.verify_for_model(&root, [77; 32]).is_err());
    let unrelated = CellTensorContractV1::new([8; 32], contract.files().to_vec()).unwrap();
    assert!(unrelated.verify_for_model(&root, unrelated.id()).is_err());
    assert!(CellTensorModelManifestV1::new(root.clone(), unrelated).is_err());

    let model = CellTensorModelManifestV1::new(root, contract).unwrap();
    let wire = model.encode();
    assert_eq!(CellTensorModelManifestV1::decode(&wire).unwrap(), model);
    for end in 0..wire.len() {
        assert!(CellTensorModelManifestV1::decode(&wire[..end]).is_err());
    }
    let mut changed = wire.clone();
    changed[..4].copy_from_slice(b"TMA2");
    assert!(CellTensorModelManifestV1::decode(&changed).is_err());
    changed = wire.clone();
    changed[4..8].copy_from_slice(&u32::MAX.to_be_bytes());
    assert!(CellTensorModelManifestV1::decode(&changed).is_err());
    assert!(CellTensorModelManifestV1::decode(&[wire.as_slice(), &[0]].concat()).is_err());
}

#[test]
fn tensor_contract_requires_all_base_and_adapter_files_but_not_tokenizer_bytes() {
    let base = container(HEADER, &data());
    let mut other_data = data();
    other_data[0] ^= 1;
    let adapter = container(HEADER, &other_data);
    let root = root_with_files(&[
        ("a-base.safetensors", CellFileRoleV1::Base, &base),
        ("b-adapter.safetensors", CellFileRoleV1::Adapter, &adapter),
        ("tokenizer.json", CellFileRoleV1::Tokenizer, b"{}"),
    ]);
    for index in [0u16, 1] {
        let contract = CellTensorContractV1::new(
            root.id(),
            vec![CellTensorFileV1 {
                file_index: index,
                tensors: specs(),
            }],
        )
        .unwrap();
        assert!(matches!(
            contract.verify_for_model(&root, contract.id()),
            Err(CellErrorV1::Invalid("tensor missing required file"))
        ));
    }
    let contract = CellTensorContractV1::new(
        root.id(),
        (0..2)
            .map(|index| CellTensorFileV1 {
                file_index: index,
                tensors: specs(),
            })
            .collect(),
    )
    .unwrap();
    contract.verify_for_model(&root, contract.id()).unwrap();
    for (index, bytes) in [&base, &adapter].into_iter().enumerate() {
        contract
            .verify_reader(
                &root,
                contract.id(),
                index as u16,
                &mut Cursor::new(bytes),
                deadline(),
            )
            .unwrap();
    }
    let out_of_bounds = CellTensorContractV1::new(
        root.id(),
        vec![CellTensorFileV1 {
            file_index: 3,
            tensors: specs(),
        }],
    )
    .unwrap();
    assert!(matches!(
        out_of_bounds.verify_for_model(&root, out_of_bounds.id()),
        Err(CellErrorV1::Invalid("tensor closure file index"))
    ));
}

struct FragmentedReader<R> {
    bytes: R,
    largest_request: usize,
    total_read: usize,
}

impl<R: Read> Read for FragmentedReader<R> {
    fn read(&mut self, bytes: &mut [u8]) -> io::Result<usize> {
        self.largest_request = self.largest_request.max(bytes.len());
        let bound = bytes.len().min(1024);
        let read = self.bytes.read(&mut bytes[..bound])?;
        self.total_read += read;
        Ok(read)
    }
}

impl<R: Seek> Seek for FragmentedReader<R> {
    fn seek(&mut self, position: SeekFrom) -> io::Result<u64> {
        self.bytes.seek(position)
    }
}

fn stream_fixture() -> (Vec<u8>, CellModelReleaseRootV1, CellTensorContractV1) {
    let raw = container(
        r#"{"weight":{"dtype":"F32","shape":[100000],"data_offsets":[0,400000]}}"#,
        &vec![0; 400000],
    );
    let (root, contract) = admitted(
        &raw,
        vec![CellTensorSpecV1 {
            name: "weight".into(),
            dtype: CellTensorDTypeV1::F32,
            shape: vec![100000],
        }],
    );
    (raw, root, contract)
}

#[test]
fn adjacent_verified_f32_batches_use_one_file_scan() {
    let (raw, root, contract) = stream_fixture();
    let model = CellTensorModelManifestV1::new(root, contract).unwrap();
    let len = raw.len();
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("weight.safetensors");
    fs::write(&path, raw).unwrap();
    let open = || FragmentedReader {
        bytes: fs::File::open(&path).unwrap(),
        largest_request: 0,
        total_read: 0,
    };
    let count = CellTensorModelManifestV1::MAX_F32_BATCH_ELEMENTS;
    let ranges: [_; CellTensorModelManifestV1::MAX_F32_BATCHES] = std::array::from_fn(|i| {
        let start = count - 1 + i as u64 * count;
        start..start + count
    });
    let mut separate = open();
    let end = deadline();
    for (i, range) in ranges.iter().enumerate() {
        let mut values = model
            .verified_f32_batch(model.id(), 0, "weight", range.clone(), &mut separate, end)
            .unwrap();
        assert_eq!(separate.total_read, (i + 1) * len);
        assert_eq!(values.len(), count as usize);
        assert!(values.all(|v| v.to_bits() == 0));
    }
    let mut reader = open();
    let captured = model
        .verified_f32_batches(model.id(), 0, "weight", &ranges, &mut reader, end)
        .unwrap();
    assert_eq!(reader.total_read, len);
    assert_eq!(reader.stream_position().unwrap(), len as u64);
    assert!(reader.largest_request <= 64 * 1024);
    assert_eq!(captured.retained_bytes(), ranges.len() * count as usize * 4);
    assert_eq!(captured.reserved_bytes(), captured.retained_bytes());
    println!(
        "F32_GROUPS batches={} elements={} separate={} combined={} retained={} capacity={} requested={}",
        ranges.len(), count, separate.total_read, reader.total_read, captured.retained_bytes(),
        captured.reserved_bytes(), reader.largest_request
    );
    drop(reader);
    assert_eq!(captured.batches().len(), ranges.len());
    for mut values in captured.batches() {
        assert_eq!(values.len(), count as usize);
        assert!(values.all(|v| v.to_bits() == 0));
    }
}

#[test]
fn verified_f32_batch_crosses_stream_boundaries_in_one_scan() {
    // Reuse the 100,000 element fixture above. A full-sized batch starts one
    // element before a 64 KiB boundary. The reader returns at most 1 KiB.
    let (raw, root, contract) = stream_fixture();
    let model = CellTensorModelManifestV1::new(root, contract).unwrap();
    let len = raw.len();
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("weight.safetensors");
    // Finish constructing the fixture and release its full allocation before
    // opening a fresh read-only descriptor for the one-pass batch reader.
    fs::write(&path, raw).unwrap();
    let mut reader = FragmentedReader {
        bytes: fs::File::open(&path).unwrap(),
        largest_request: 0,
        total_read: 0,
    };
    let start = 16_383;
    let count = CellTensorModelManifestV1::MAX_F32_BATCH_ELEMENTS;
    let mut values = model
        .verified_f32_batch(
            model.id(),
            0,
            "weight",
            start..start + count,
            &mut reader,
            deadline(),
        )
        .unwrap();
    assert_eq!(reader.total_read, len);
    assert_eq!(reader.stream_position().unwrap(), len as u64);
    assert!(reader.largest_request <= 64 * 1024);
    println!(
        "F32_BATCH source=file file={} requested={} elements={}",
        reader.total_read,
        reader.largest_request,
        values.len()
    );
    drop(reader);
    assert_eq!(values.len(), count as usize);
    assert!(values.all(|x| x.to_bits() == 0));
}

#[test]
fn tensor_streams_whole_payload_in_bounded_chunks_and_expired_calls_read_nothing() {
    let (raw, root, contract) = stream_fixture();
    let mut reader = FragmentedReader {
        bytes: Cursor::new(raw.clone()),
        largest_request: 0,
        total_read: 0,
    };
    contract
        .verify_reader(&root, contract.id(), 0, &mut reader, deadline())
        .unwrap();
    assert!(reader.largest_request <= 64 * 1024);
    assert_eq!(reader.total_read, raw.len());
    reader.total_read = 0;
    assert!(matches!(
        contract.verify_reader(&root, contract.id(), 0, &mut reader, Instant::now()),
        Err(CellErrorV1::Invalid("tensor deadline"))
    ));
    assert_eq!(reader.total_read, 0);
}

#[test]
fn verified_f32_selections_follow_request_order_in_one_scan() {
    // The two-byte scalar puts a F32 value across a 64 KiB block boundary.
    let header = r#"{"a":{"dtype":"F32","shape":[50000],"data_offsets":[200002,400002]},"m":{"dtype":"F16","shape":[],"data_offsets":[200000,200002]},"z":{"dtype":"F32","shape":[50000],"data_offsets":[0,200000]}}"#;
    let z = (0..50_000).flat_map(|i| (i as f32 + 0.25).to_le_bytes());
    let a = (0..50_000).flat_map(|i| (-(i as f32) - 0.5).to_le_bytes());
    let data: Vec<u8> = z.chain([0, 0]).chain(a).collect();
    let raw = container(header, &data);
    let spec = |name: &str, dtype, shape| CellTensorSpecV1 {
        name: name.into(),
        dtype,
        shape,
    };
    let (root, contract) = admitted(
        &raw,
        vec![
            spec("a", CellTensorDTypeV1::F32, vec![50_000]),
            spec("m", CellTensorDTypeV1::F16, vec![]),
            spec("z", CellTensorDTypeV1::F32, vec![50_000]),
        ],
    );
    let model = CellTensorModelManifestV1::new(root, contract).unwrap();
    let size = raw.len();
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("selected.safetensors");
    fs::write(&path, raw).unwrap();
    let open = || FragmentedReader {
        bytes: fs::File::open(&path).unwrap(),
        largest_request: 0,
        total_read: 0,
    };
    let requests = [
        ("a", 15_000..31_384),
        ("z", 33_616..50_000),
        ("a", 0..16_384),
        ("z", 0..16_384),
    ];
    let mut reference = open();
    let end = deadline();
    let mut expected = Vec::new();
    for (name, range) in &requests {
        let bits: Vec<_> = model
            .verified_f32_batch(model.id(), 0, name, range.clone(), &mut reference, end)
            .unwrap()
            .map(f32::to_bits)
            .collect();
        assert!(range.clone().zip(&bits).all(|(i, bits)| {
            let value = if *name == "z" {
                i as f32 + 0.25
            } else {
                -(i as f32) - 0.5
            };
            *bits == value.to_bits()
        }));
        expected.push(bits);
    }
    let mut reader = open();
    let batches = model
        .verified_f32_selections(model.id(), 0, &requests, &mut reader, end)
        .unwrap();
    assert_eq!(reference.total_read, requests.len() * size);
    assert_eq!(reader.total_read, size);
    assert_eq!(reader.stream_position().unwrap(), size as u64);
    assert!(reader.largest_request <= 64 * 1024);
    assert_eq!(batches.retained_bytes(), 256 * 1024);
    assert_eq!(batches.reserved_bytes(), batches.retained_bytes());
    assert_eq!(batches.batches().len(), requests.len());
    println!(
        "F32_SELECT names=2 batches={} separate={} combined={} retained={} reserved={} largest={}",
        requests.len(),
        reference.total_read,
        reader.total_read,
        batches.retained_bytes(),
        batches.reserved_bytes(),
        reader.largest_request
    );
    drop(reader);
    for (values, reference) in batches.batches().zip(expected) {
        assert_eq!(values.len(), reference.len());
        assert!(values.map(f32::to_bits).eq(reference));
    }
}

#[test]
fn verified_f32_selections_preserve_repeated_and_scalar_requests() {
    let raw = container(
        r#"{"p":{"dtype":"F32","shape":[3],"data_offsets":[4,16]},"q":{"dtype":"F32","shape":[],"data_offsets":[0,4]}}"#,
        &[9.5f32, 0.0, -0.0, 1.5]
            .into_iter()
            .flat_map(f32::to_le_bytes)
            .collect::<Vec<_>>(),
    );
    let (root, contract) = admitted(
        &raw,
        vec![
            CellTensorSpecV1 {
                name: "p".into(),
                dtype: CellTensorDTypeV1::F32,
                shape: vec![3],
            },
            CellTensorSpecV1 {
                name: "q".into(),
                dtype: CellTensorDTypeV1::F32,
                shape: vec![],
            },
        ],
    );
    let model = CellTensorModelManifestV1::new(root, contract).unwrap();
    let choices = [("p", 0..1), ("p", 1..3), ("q", 0..1), ("p", 0..3)];
    let mut cases = 0;
    let end = deadline();
    for width in 1..=CellTensorModelManifestV1::MAX_F32_BATCHES {
        for mut code in 0..choices.len().pow(width as u32) {
            let requests: Vec<_> = (0..width)
                .map(|_| {
                    let entry = choices[code % choices.len()].clone();
                    code /= choices.len();
                    entry
                })
                .collect();
            let mut reader = Cursor::new(&raw);
            let batches = model
                .verified_f32_selections(model.id(), 0, &requests, &mut reader, end)
                .unwrap();
            assert_eq!(batches.batches().len(), width);
            let mut size = 0;
            for (values, (name, range)) in batches.batches().zip(requests) {
                let all: &[f32] = if name == "q" {
                    &[9.5]
                } else {
                    &[0.0, -0.0, 1.5]
                };
                let data = &all[range.start as usize..range.end as usize];
                assert!(values
                    .map(f32::to_bits)
                    .eq(data.iter().copied().map(f32::to_bits)));
                size += data.len() * 4;
            }
            assert_eq!(batches.retained_bytes(), size);
            cases += 1;
        }
    }
    assert_eq!(cases, 340);
    println!("F32_SELECT_ORDER cases={cases}");
}
