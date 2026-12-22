//! Existing public materialization/residency/sealed interfaces, with real bytes.
use super::*;

fn read_exact_payload(
    reader: &mut impl Read,
    size: u64,
    digest: [u8; 32],
    deadline: Instant,
    cancelled: &AtomicBool,
) -> Result<Vec<u8>> {
    ensure(size <= LOCAL_BYTES, "bounded local payload read")?;
    let mut bytes = Vec::with_capacity(size as usize);
    let mut buffer = [0u8; 16_384];
    loop {
        check(deadline, cancelled)?;
        let count = reader.read(&mut buffer)?;
        if count == 0 {
            break;
        }
        ensure(
            bytes.len() as u64 + count as u64 <= size,
            "declared payload read length",
        )?;
        bytes.extend_from_slice(&buffer[..count]);
    }
    ensure(
        bytes.len() as u64 == size && <[u8; 32]>::from(Sha256::digest(&bytes)) == digest,
        "all actual payload bytes match declaration",
    )?;
    Ok(bytes)
}

pub(super) fn consume(
    loaded: &control::Loaded,
    store: &CellStoreV1,
    output: &Path,
    task: [u8; 32],
    deadline: Instant,
    cancelled: &AtomicBool,
) -> Result<Value> {
    check(deadline, cancelled)?;
    fs::create_dir(output)?;
    let limits = CellResidencyConfigV1 {
        max_resident_bytes: LOCAL_BYTES,
        max_resident_closures: 2,
        max_chunk_references: LOCAL_CHUNKS as usize,
    };
    let mut pool = CellResidencyV1::new(limits)?;
    let mut materialized = Vec::new();
    for (label, closure, owner) in [
        (
            "model",
            loaded.snapshot.version().model().closure(),
            &loaded.model,
        ),
        (
            "environment",
            loaded.snapshot.version().environment(),
            &loaded.environment,
        ),
    ] {
        check(deadline, cancelled)?;
        let directory = output.join(label);
        fs::create_dir(&directory)?;
        for file in closure.files() {
            check(deadline, cancelled)?;
            let manifest = loaded
                .snapshot
                .version()
                .manifests()
                .iter()
                .find(|manifest| manifest.id() == file.manifest)
                .ok_or_else(|| failure("declared member manifest"))?;
            let path = directory.join(&file.path);
            if let Some(parent) = path.parent() {
                fs::create_dir_all(parent)?;
            }
            store.materialize_until(manifest, &path, deadline)?;
            let bytes = read_exact_payload(
                &mut File::open(&path)?,
                file.payload_bytes,
                file.payload_sha256,
                deadline,
                cancelled,
            )?;
            materialized.push(
                json!({"closure":label, "path":file.path, "bytes":bytes.len(),
                "sha256":hex::encode(Sha256::digest(&bytes))}),
            );
        }
        pool.prepare_cached(store, closure, owner, deadline, cancelled)?;
    }
    ensure(materialized.len() == 4, "all four materialized members")?;
    let expected = loaded.expected();
    let admitted = pool.admit_local_release_snapshot(
        task,
        &loaded.snapshot,
        &expected,
        limits,
        deadline,
        cancelled,
    )?;
    let typed = admitted.with_local(task, &expected, |view| -> Result<Value> {
        ensure(
            view.version().commitment() == loaded.version_pin
                && view.version().model().files().len() == 3
                && view.version().environment().files().len() == 1,
            "complete fixed resident tuple",
        )?;
        let rules: Vec<u8> = view.composition().chunks().flatten().copied().collect();
        let environment: Vec<u8> = view.version().environment().files()[0]
            .chunks()
            .flatten()
            .copied()
            .collect();
        ensure(
            rules == fixture::RULES && environment == fixture::ENVIRONMENT,
            "exact composition and data-only environment bytes",
        )?;
        let tensor = view
            .tensors()
            .tensor(0, "weight")
            .ok_or_else(|| failure("declared F32 tensor"))?;
        ensure(
            tensor.dtype() == CellTensorDTypeV1::F32 && tensor.shape() == [fixture::ELEMENTS],
            "fixed dense F32 schema",
        )?;
        let mut actual = Sha256::new();
        let mut reference = Sha256::new();
        for index in 0..fixture::ELEMENTS {
            if index.is_multiple_of(256) {
                check(deadline, cancelled)?;
            }
            let value = tensor.read_f32(index)?;
            let wanted = index as f32;
            ensure(
                value.to_bits() == wanted.to_bits(),
                "all declared F32 element values",
            )?;
            actual.update(value.to_le_bytes());
            reference.update(wanted.to_le_bytes());
        }
        let actual: [u8; 32] = actual.finalize().into();
        let reference: [u8; 32] = reference.finalize().into();
        ensure(actual == reference, "all-element typed byte reference")?;
        Ok(
            json!({"elements_checked":fixture::ELEMENTS, "dtype":"F32", "shape":[fixture::ELEMENTS],
            "input_sha256":hex::encode(actual), "reference_sha256":hex::encode(reference),
            "reference":"element i has the exact little-endian F32 encoding of integer i",
            "model_semantics_executed":false}),
        )
    })??;
    let mut sealed = Vec::new();
    for (label, owner) in [
        ("model", &loaded.model),
        ("environment", &loaded.environment),
    ] {
        let bundle = pool.seal_declared_loader(
            owner,
            CellSealedLoaderLimitsV1 {
                max_snapshot_bytes: LOCAL_BYTES,
                max_files: 4,
            },
            deadline,
            cancelled,
        )?;
        for declared in bundle.closure().files() {
            let mut file = bundle.file(&declared.path, declared.role)?;
            let bytes = read_exact_payload(
                &mut file,
                declared.payload_bytes,
                declared.payload_sha256,
                deadline,
                cancelled,
            )?;
            sealed.push(
                json!({"closure":label, "path":declared.path, "bytes":bytes.len(),
                "sha256":hex::encode(Sha256::digest(&bytes))}),
            );
        }
    }
    check(deadline, cancelled)?;
    ensure(
        sealed == materialized,
        "all sealed files match materialized file declarations",
    )?;
    ensure(
        pool.selection().is_none(),
        "no local selection or adoption granted",
    )?;
    Ok(
        json!({"materialized":materialized, "sealed":sealed, "typed":typed,
        "snapshot":hex::encode(loaded.snapshot_pin), "resident_closures":pool.usage().resident_closures,
        "resident_bytes":pool.usage().unique_payload_bytes, "complete_snapshot_with_local":true,
        "current_or_final_use_granted":false}),
    )
}
