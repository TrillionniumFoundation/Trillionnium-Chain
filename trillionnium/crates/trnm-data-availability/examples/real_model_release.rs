//! Finite, ordinary-path public SmolLM2 weight distribution and real inference.
//! This research example uses the existing complete CTS1/TCV1/BEP52 APIs.
//! It supplies no quality gain, independent-operator, FinalUse or durable-lease claim.
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    error::Error,
    fs::{self, File, OpenOptions},
    io::{Read, Write},
    net::{IpAddr, SocketAddr, TcpListener},
    path::{Path, PathBuf},
    process::{Command, Stdio},
    sync::atomic::AtomicBool,
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;

#[path = "real_model_release/consume.rs"]
mod consume;
#[path = "real_model_release/prepare.rs"]
mod prepare;
#[path = "real_model_release/serve.rs"]
mod serve;

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const PROFILE: &str = "smollm2-135m-public-cts1-dense-bf16-inference-v1";
const MODEL_PROFILE: &str = "smollm2-135m-complete-public-files-v1";
const ENV_PROFILE: &str = "smollm2-135m-explicit-worker-and-runtime-abi-v1";
const MAX_PAYLOAD: u64 = 512 << 20;
const MAX_CHUNKS: u64 = 1024;
const OPERATION_SECONDS: u64 = 600;
const WORKER_SHA: &str = "185577c33a069abdea95a4eb5cbdcf3e9f789d3ea22956d82f1f00b8872d9282";
const WEIGHT_SHA: &str = "5af571cbf074e6d21a03528d2330792e532ca608f24ac70a143f6b369968ab8c";
const COMPOSITION: &str = r#"{"architecture":"llama","configuration":"config.json","generation":"generation_config.json","model":"HuggingFaceTB/SmolLM2-135M-Instruct","profile":"smollm2-135m-fp32-eager-greedy8-functional-v1","quantization":"none","revision":"12fd25f77366fa6b3b4b768ec3050bf629380bac","runtime":"explicit-external-cpu-python-prerequisites","special_tokens":"special_tokens_map.json","tokenizer":"tokenizer.json","tokenizer_configuration":"tokenizer_config.json","weights":"model.safetensors"}"#;

fn check(ok: bool, message: &'static str) -> Result<()> {
    if ok {
        Ok(())
    } else {
        Err(message.into())
    }
}
fn bytes32(s: &str) -> Result<[u8; 32]> {
    Ok(hex::decode(s)?
        .try_into()
        .map_err(|_| "32-byte pin required")?)
}
fn bytes64(s: &str) -> Result<[u8; 64]> {
    Ok(hex::decode(s)?
        .try_into()
        .map_err(|_| "64-byte pin required")?)
}
fn text<'a>(v: &'a Value, key: &str) -> Result<&'a str> {
    v[key]
        .as_str()
        .ok_or_else(|| format!("missing string: {key}").into())
}
fn digest(bytes: &[u8]) -> CellDigestV1 {
    Sha256::digest(bytes).into()
}
fn file_sha(path: &Path) -> Result<CellDigestV1> {
    let mut file = File::open(path)?;
    let mut buf = [0_u8; 65536];
    let mut hash = Sha256::new();
    loop {
        let n = file.read(&mut buf)?;
        if n == 0 {
            break;
        }
        hash.update(&buf[..n]);
    }
    Ok(hash.finalize().into())
}
fn read_json(path: &Path, maximum: u64) -> Result<Value> {
    check(
        fs::metadata(path)?.is_file() && fs::metadata(path)?.len() <= maximum,
        "bounded regular JSON",
    )?;
    Ok(serde_json::from_slice(&fs::read(path)?)?)
}
fn write_json(path: &Path, value: &Value) -> Result<()> {
    let mut out = OpenOptions::new().write(true).create_new(true).open(path)?;
    out.write_all(&serde_json::to_vec_pretty(value)?)?;
    out.write_all(b"\n")?;
    Ok(())
}
fn config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 1024 << 20,
        max_logical_bytes: 768 << 20,
        max_chunk_rows: 2048,
        max_manifest_rows: 64,
    }
}
fn owner(closure: &CellReleaseClosureV1, roles: Vec<CellFileRoleV1>) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles: roles,
        max_payload_bytes: MAX_PAYLOAD,
        max_chunks: MAX_CHUNKS,
    }
}
fn owners(snapshot: &CellReleaseSnapshotV1) -> (CellLoaderContextV1, CellLoaderContextV1) {
    (
        owner(
            snapshot.version().model().closure(),
            vec![
                CellFileRoleV1::Base,
                CellFileRoleV1::Tokenizer,
                CellFileRoleV1::Configuration,
            ],
        ),
        owner(
            snapshot.version().environment(),
            vec![CellFileRoleV1::Configuration],
        ),
    )
}
fn limits(plan: &CellBep52ReleasePlanV2, deadline: Instant) -> CellBep52ReleaseLimitsV2 {
    CellBep52ReleaseLimitsV2 {
        deadline,
        request_timeout: Duration::from_secs(20),
        max_connections: 2 * plan.bindings().len() as u64 + 4,
        max_received_bytes: 2 * plan.payload_bytes() + (4 << 20),
        max_sent_bytes: 2 * plan.payload_bytes() + (4 << 20),
        max_messages: 200_000,
        max_readback_bytes: plan.payload_bytes(),
        max_readback_chunks: plan.chunks(),
        max_readback_attempts: 1,
    }
}
fn wire(usage: &CellBep52PeerUsageV1) -> Value {
    json!({"connection_attempts":usage.connection_attempts,
           "received_bytes":usage.received_bytes,"sent_bytes":usage.sent_bytes,
           "received_messages":usage.received_messages,"sent_messages":usage.sent_messages,
           "refused_connections":usage.refused_connections,"completed_fetches":usage.completed_fetches})
}
struct Bundle {
    snapshot: CellReleaseSnapshotV1,
    plan: CellBep52ReleasePlanV2,
    model: CellLoaderContextV1,
    environment: CellLoaderContextV1,
    tensor_member: usize,
}
fn load_bundle(path: &Path, snapshot_pin: &str, plan_pin: &str) -> Result<Bundle> {
    let data = read_json(path, 8 << 20)?;
    check(
        text(&data, "schema")? == "smollm-complete-bep52-bundle-v1",
        "bundle schema",
    )?;
    let snapshot = CellReleaseSnapshotV1::decode_pinned(
        &hex::decode(text(&data, "snapshot")?)?,
        bytes64(snapshot_pin)?,
    )?;
    check(
        snapshot.composition_profile() == digest(PROFILE.as_bytes()),
        "known composition profile",
    )?;
    check(
        snapshot.version().model().closure().loader_profile() == digest(MODEL_PROFILE.as_bytes()),
        "known model profile",
    )?;
    check(
        snapshot.version().environment().loader_profile() == digest(ENV_PROFILE.as_bytes()),
        "known environment profile",
    )?;
    let (model, environment) = owners(&snapshot);
    let expected = CellVersionLoaderContextV1 {
        commitment: snapshot.version().commitment(),
        model: &model,
        environment: &environment,
    };
    let maps = data["mappings"].as_array().ok_or("mapping list")?;
    check(
        maps.len() == snapshot.version().manifests().len(),
        "complete mapping count",
    )?;
    let mut bindings = Vec::new();
    for (manifest, mapping) in snapshot.version().manifests().iter().zip(maps) {
        check(
            hex::encode(manifest.id()) == text(mapping, "manifest")?,
            "mapping manifest order",
        )?;
        bindings.push(CellBep52StorageBindingV2::from_pinned_mapping(
            manifest,
            manifest.id(),
            manifest.context(),
            bytes32(text(mapping, "mapping_pin")?)?,
            &hex::decode(text(mapping, "mapping")?)?,
        )?);
    }
    let plan = CellBep52ReleasePlanV2::new(snapshot.version().clone(), &expected, bindings)?;
    check(
        plan.commitment() == bytes64(plan_pin)?,
        "independent complete plan pin",
    )?;
    let tensor_member = plan
        .bindings()
        .iter()
        .position(|b| hex::encode(b.manifest().payload_sha256()) == WEIGHT_SHA)
        .ok_or("pinned actual model member missing")?;
    Ok(Bundle {
        snapshot,
        plan,
        model,
        environment,
        tensor_member,
    })
}
fn options() -> Result<(String, BTreeMap<String, String>)> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    check(
        !args.is_empty() && (args.len() - 1).is_multiple_of(2),
        "explicit command and paired options required",
    )?;
    let mut values = BTreeMap::new();
    for pair in args[1..].chunks_exact(2) {
        check(
            pair[0].starts_with("--") && values.insert(pair[0].clone(), pair[1].clone()).is_none(),
            "distinct explicit options",
        )?;
    }
    Ok((args[0].clone(), values))
}
fn arg<'a>(args: &'a BTreeMap<String, String>, key: &str) -> Result<&'a str> {
    args.get(key)
        .map(String::as_str)
        .ok_or_else(|| format!("missing option {key}").into())
}
fn main() -> Result<()> {
    let (mode, args) = options()?;
    match mode.as_str() {
        "prepare" => prepare::run(&args),
        "serve" => serve::run(&args),
        "consume" => consume::run(&args),
        _ => Err("only finite prepare, serve and consume modes exist".into()),
    }
}
