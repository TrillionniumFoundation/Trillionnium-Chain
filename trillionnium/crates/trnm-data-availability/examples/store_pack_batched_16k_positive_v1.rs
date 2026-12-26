//! Ordinary positive equivalence fixture for the explicit 16-KiB batch API.
//! Three bounded files, two fresh caches, no fault injection or concurrency.
//! Old pack_file runs first. Timing is descriptive, not a causal performance test.
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    error::Error,
    fs::{self, DirBuilder, File, OpenOptions},
    io::{Read, Write},
    os::unix::fs::{DirBuilderExt, MetadataExt, OpenOptionsExt},
    path::{Path, PathBuf},
    time::{Duration, Instant},
};
use trnm_data_availability::cell::{
    CellCacheConfigV4, CellCacheUsageV2, CellContextV1, CellErrorV1, CellManifestV1, CellResultV1,
    CellStoreV1,
};

type Result<T> = std::result::Result<T, Box<dyn Error>>;
type Identity = (u64, u64, u32, u64, u64, i64, i64, i64, i64);
const CHUNK: u32 = 16_384;
const CASES: [(&str, usize, &str, &str); 3] = [
    (
        "tail-37.bin",
        37,
        "ef290f57aa5a7afd640cf7da88a4fa9ec6f65e01625d2b53b22fd312a56258ec",
        "e9ca8cba4020b2057b973208fbf6ace77e9998e5bf9c461f76e5f279b6ce61d0",
    ),
    (
        "one-chunk-16384.bin",
        16_384,
        "f8e1226745f870c1a98bbaba5d2cc8f44aa9a637d6c7c78c1294a3643b18d02c",
        "863639579dd57a201a5f1fdd2d8417907fc7a24adeddc82ae6bd5f4a3306b0b7",
    ),
    (
        "batch-tail-131109.bin",
        131_109,
        "736861d453df6ca1fbab6e689d7bc0649fda4c51ddc4e241467b5aced9718347",
        "3c3e7954994375794a905d6ced0575dd6fa994bea8155cd3b81947d5b3e97e67",
    ),
];

fn ensure(ok: bool, label: &'static str) -> CellResultV1<()> {
    if ok {
        Ok(())
    } else {
        Err(CellErrorV1::Invalid(label))
    }
}
fn digest(bytes: &[u8]) -> [u8; 32] {
    Sha256::digest(bytes).into()
}
fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}
fn identity(m: &fs::Metadata) -> Identity {
    (
        m.dev(),
        m.ino(),
        m.mode(),
        m.nlink(),
        m.len(),
        m.mtime(),
        m.mtime_nsec(),
        m.ctime(),
        m.ctime_nsec(),
    )
}
fn directory(path: &Path) -> Result<()> {
    DirBuilder::new().mode(0o700).create(path)?;
    Ok(())
}
fn write_new(path: &Path, bytes: &[u8]) -> Result<Value> {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    Ok(json!({"path":path,"bytes":bytes.len(),"sha256":hex(&digest(bytes))}))
}
fn write_json(path: &Path, value: &Value) -> Result<Value> {
    let mut bytes = serde_json::to_vec_pretty(value)?;
    bytes.push(b'\n');
    write_new(path, &bytes)
}
fn read_pinned(path: &Path, size: usize, hash: &str) -> Result<(Vec<u8>, Identity)> {
    let path_before = fs::symlink_metadata(path)?;
    ensure(
        path_before.is_file() && path_before.nlink() == 1 && path_before.len() == size as u64,
        "normal private input file",
    )?;
    let mut file = File::open(path)?;
    let before = identity(&file.metadata()?);
    ensure(
        before == identity(&path_before),
        "input path and FD identity",
    )?;
    let mut bytes = Vec::with_capacity(size);
    Read::by_ref(&mut file)
        .take(size as u64 + 1)
        .read_to_end(&mut bytes)?;
    ensure(
        bytes.len() == size && hex(&digest(&bytes)) == hash,
        "complete pinned file bytes",
    )?;
    ensure(
        before == identity(&file.metadata()?) && before == identity(&fs::symlink_metadata(path)?),
        "stable input FD and path",
    )?;
    Ok((bytes, before))
}
fn context() -> CellContextV1 {
    CellContextV1 {
        family: "trnm-store-batch16k-positive-v1".to_owned(),
        base: digest(b"pack16k/base"),
        parent: digest(b"pack16k/origin"),
        tokenizer: digest(b"pack16k/no-tokenizer"),
        layout: digest(b"pack16k/byte-layout"),
        runtime: digest(b"pack16k/research-runtime-not-attested"),
    }
}
fn checkpoint(deadline: Instant) -> CellResultV1<()> {
    ensure(
        Instant::now() <= deadline,
        "one shared positive fixture deadline",
    )
}
fn validate(manifest: &CellManifestV1, bytes: &[u8], expected_id: &str) -> CellResultV1<()> {
    manifest.validate()?;
    ensure(
        manifest.context() == &context()
            && manifest.size() == bytes.len() as u64
            && manifest.chunk_bytes() == CHUNK
            && manifest.payload_sha256() == digest(bytes)
            && hex(&manifest.id()) == expected_id,
        "canonical manifest identity",
    )?;
    ensure(
        manifest.chunks().len() == bytes.len().div_ceil(CHUNK as usize),
        "chunk coverage",
    )?;
    for (chunk, part) in manifest.chunks().iter().zip(bytes.chunks(CHUNK as usize)) {
        ensure(
            chunk.size as usize == part.len() && chunk.sha256 == digest(part),
            "complete normal chunk",
        )?;
    }
    let wire = manifest.encode();
    ensure(
        CellManifestV1::decode(&wire)?.encode() == wire,
        "TCM1 canonical roundtrip",
    )
}
fn usage_value(usage: CellCacheUsageV2) -> Value {
    json!({"logical_bytes":usage.logical_bytes,"chunk_rows":usage.chunk_rows,
           "manifest_rows":usage.manifest_rows})
}
fn arm(
    input_root: &Path,
    out: &Path,
    inputs: &[Vec<u8>],
    batched: bool,
    deadline: Instant,
) -> Result<(Vec<CellManifestV1>, Value)> {
    checkpoint(deadline)?;
    directory(out)?;
    let config = CellCacheConfigV4 {
        max_database_bytes: 8 * 1024 * 1024,
        max_logical_bytes: 4 * 1024 * 1024,
        max_chunk_rows: 32,
        max_manifest_rows: 8,
    };
    let cache = out.join("cache.sqlite");
    let store = CellStoreV1::open(&cache, config)?;
    let started = Instant::now();
    let mut manifests = Vec::new();
    for (index, (name, _, _, expected_id)) in CASES.iter().enumerate() {
        checkpoint(deadline)?;
        let manifest = if batched {
            store.pack_file_batched_16k_until(&input_root.join(name), context(), deadline)?
        } else {
            store.pack_file(&input_root.join(name), context(), CHUNK)?
        };
        checkpoint(deadline)?;
        validate(&manifest, &inputs[index], expected_id)?;
        write_new(&out.join(format!("{index:02}.tcm")), &manifest.encode())?;
        manifests.push(manifest);
    }
    let packing_wall_seconds = started.elapsed().as_secs_f64();
    let usage_before_close = store.cache_usage()?;
    // Close and reopen this normal disposable cache; this is not a separate
    // failure domain, crash-recovery experiment or persistent owner restart.
    drop(store);
    checkpoint(deadline)?;
    let resident = CellStoreV1::open_read_only(&cache)?;
    let mut chunks = BTreeMap::new();
    let mut expected_logical = 0_u64;
    let mut rows = Vec::new();
    for (index, manifest) in manifests.iter().enumerate() {
        checkpoint(deadline)?;
        let (name, size, input_hash, _) = CASES[index];
        let retained = resident
            .manifest(manifest.id())?
            .ok_or(CellErrorV1::Unavailable)?;
        ensure(
            retained.encode() == manifest.encode(),
            "cold cached manifest equality",
        )?;
        let restored = out.join(format!("{index:02}.restored"));
        resident.materialize_until(&retained, &restored, deadline)?;
        let (actual, _) = read_pinned(&restored, size, input_hash)?;
        ensure(actual == inputs[index], "complete cold restored bytes")?;
        for chunk in manifest.chunks() {
            if let Some(old_size) = chunks.insert(chunk.sha256, chunk.size) {
                ensure(
                    old_size == chunk.size,
                    "same digest same normal bytes length",
                )?;
            }
        }
        expected_logical += manifest.encode().len() as u64 + 32;
        rows.push(json!({"input":name,"input_bytes":size,"input_sha256":input_hash,
            "manifest_id":hex(&manifest.id()),"wire_bytes":manifest.encode().len(),
            "wire_sha256":hex(&digest(&manifest.encode())),"chunk_references":manifest.chunks().len(),
            "manifest_file":format!("{index:02}.tcm"),"restored_file":format!("{index:02}.restored")}));
    }
    expected_logical += chunks
        .values()
        .map(|size| u64::from(*size) + 32)
        .sum::<u64>();
    let usage_after_readback = resident.cache_usage()?;
    ensure(
        chunks.len() == 11
            && expected_logical == 149_106
            && usage_before_close == usage_after_readback
            && usage_after_readback.chunk_rows == 11
            && usage_after_readback.manifest_rows == 3
            && usage_after_readback.logical_bytes == expected_logical,
        "complete ordinary cache logical state",
    )?;
    drop(resident);
    checkpoint(deadline)?;
    let report = json!({"api":if batched {"pack_file_batched_16k_until"} else {"pack_file"},
        "success":true,"files":rows,"packing_wall_seconds":packing_wall_seconds,
        "usage_before_close":usage_value(usage_before_close),
        "usage_after_cold_readback":usage_value(usage_after_readback),
        "cold_reopen_same_process":true,"full_payloads_verified":true,
        "physical_SQL_or_fsync_count":Value::Null});
    write_json(&out.join("ARM_RESULT.json"), &report)?;
    Ok((manifests, report))
}
fn run(input_root: &Path, out: &Path) -> Result<Value> {
    let started = Instant::now();
    let deadline = started + Duration::from_secs(30);
    let mut inputs = Vec::new();
    let mut before = Vec::new();
    for (name, size, hash, _) in CASES {
        let (bytes, id) = read_pinned(&input_root.join(name), size, hash)?;
        inputs.push(bytes);
        before.push(id);
    }
    write_json(
        &out.join("INPUTS_BEFORE.json"),
        &json!({"identities":before}),
    )?;
    let (old, old_report) = arm(input_root, &out.join("legacy"), &inputs, false, deadline)?;
    let (new, new_report) = arm(input_root, &out.join("batch8"), &inputs, true, deadline)?;
    ensure(
        old.len() == 3 && new.len() == 3,
        "exact three normal inputs per arm",
    )?;
    for (a, b) in old.iter().zip(&new) {
        ensure(
            a.encode() == b.encode() && a.id() == b.id(),
            "same complete TCM1 and ID",
        )?;
    }
    let mut after = Vec::new();
    for (name, size, hash, _) in CASES {
        let (_, id) = read_pinned(&input_root.join(name), size, hash)?;
        after.push(id);
    }
    ensure(before == after, "all ordinary inputs unchanged")?;
    write_json(&out.join("INPUTS_AFTER.json"), &json!({"identities":after}))?;
    checkpoint(deadline)?;
    let report = json!({"schema":"TRNM-STORE-BATCH16K-POSITIVE-FIXTURE1","success":true,
        "ordinary_positive_only":true,"input_files":3,"input_bytes":147_530,
        "chunks_per_arm":11,"manifests_per_arm":3,"logical_bytes_per_cache":149_106,
        "arm_order":["legacy","batch8"],"arms":[old_report,new_report],
        "all_three_manifest_wires_and_ids_equal":true,"all_six_restored_files_exact":true,
        "input_FD_identity_unchanged":true,"source_derived_expected_chunk_write_calls":{
            "legacy_put_chunk":11,"batch8_put_chunk_batch":4,"runtime_instrumented":false},
        "wall_seconds":started.elapsed().as_secs_f64(),"shared_deadline_seconds":30,
        "causal_speedup_established":false,"failure_prefix_equivalence_tested":false,
        "new_owner_or_release_authority":false,"whole_file_atomicity":false,
        "production_qualification":false,"B09_closed":false,"B12_closed":false});
    write_json(&out.join("RESULT.json"), &report)?;
    Ok(report)
}
fn main() {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.len() != 4 || args[0] != "--inputs" || args[2] != "--out" {
        eprintln!("usage: store_pack_batched_16k_positive_v1 --inputs PINNED_DIRECTORY --out NEW_DIRECTORY");
        std::process::exit(2);
    }
    let input_root = PathBuf::from(&args[1]);
    let out = PathBuf::from(&args[3]);
    if !input_root.is_absolute() || !out.is_absolute() {
        eprintln!("absolute private directories required");
        std::process::exit(2);
    }
    // Only after this create-only ownership step may the fixture save failures.
    if let Err(error) = directory(&out) {
        eprintln!("output creation refused: {error}");
        std::process::exit(1);
    }
    match run(&input_root, &out) {
        Ok(_) => {
            println!("{{\"schema\":\"TRNM-STORE-BATCH16K-POSITIVE-FIXTURE1\",\"success\":true}}")
        }
        Err(error) => {
            eprintln!("positive fixture failed: {error}");
            let _ = write_json(
                &out.join("FAILURE.json"),
                &json!({"success":false,
                "first_error":error.to_string(),"partial_outputs_retained":true,
                "rollback_or_no_commit_claimed":false,"automatic_retry":false}),
            );
            std::process::exit(1);
        }
    }
}
