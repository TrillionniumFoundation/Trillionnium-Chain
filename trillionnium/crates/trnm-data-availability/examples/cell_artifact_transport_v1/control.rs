//! Canonical, independently pinned test-control metadata; never payload bytes.
use super::*;
use serde::{Deserialize, Serialize};

const CONTROL_MAX: u64 = 65_536;

#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct ContextWire {
    family: String,
    base: [u8; 32],
    parent: [u8; 32],
    tokenizer: [u8; 32],
    layout: [u8; 32],
    runtime: [u8; 32],
}

impl From<&CellContextV1> for ContextWire {
    fn from(value: &CellContextV1) -> Self {
        Self {
            family: value.family.clone(),
            base: value.base,
            parent: value.parent,
            tokenizer: value.tokenizer,
            layout: value.layout,
            runtime: value.runtime,
        }
    }
}

impl ContextWire {
    fn context(&self) -> CellContextV1 {
        CellContextV1 {
            family: self.family.clone(),
            base: self.base,
            parent: self.parent,
            tokenizer: self.tokenizer,
            layout: self.layout,
            runtime: self.runtime,
        }
    }
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Control {
    schema: String,
    artifact_sha256: String,
    artifact_bytes: u64,
    context: ContextWire,
    manifest_pin: String,
    manifest_hex: String,
    mapping_pin: String,
    mapping_hex: String,
}

pub(super) struct Loaded {
    pub control_pin: [u8; 32],
    pub expected: Expected,
    pub binding: CellBep52StorageBindingV2,
}

fn pinned_bytes(path: &Path, pin: [u8; 32], max: u64) -> Result<Vec<u8>> {
    ensure(
        fs::symlink_metadata(path)?.file_type().is_file(),
        "regular control file",
    )?;
    let mut bytes = Vec::new();
    File::open(path)?.take(max + 1).read_to_end(&mut bytes)?;
    ensure(bytes.len() as u64 <= max, "bounded control bytes")?;
    ensure(
        <[u8; 32]>::from(Sha256::digest(&bytes)) == pin,
        "independent control digest",
    )?;
    Ok(bytes)
}

pub(super) fn encode(binding: &CellBep52StorageBindingV2) -> Result<Vec<u8>> {
    let manifest = binding.manifest();
    let value = Control {
        schema: "trnm-single-artifact-controller-v1".into(),
        artifact_sha256: hex::encode(manifest.payload_sha256()),
        artifact_bytes: manifest.size(),
        context: ContextWire::from(manifest.context()),
        manifest_pin: hex::encode(binding.manifest_id()),
        manifest_hex: hex::encode(manifest.encode()),
        mapping_pin: hex::encode(binding.mapping_id()),
        mapping_hex: hex::encode(binding.mapping_bytes()),
    };
    let bytes = serde_json::to_vec(&value)?;
    ensure(
        bytes.len() as u64 <= CONTROL_MAX,
        "controller serialization bound",
    )?;
    Ok(bytes)
}

pub(super) fn load(path: &Path, pin: [u8; 32], independent: Option<Expected>) -> Result<Loaded> {
    let bytes = pinned_bytes(path, pin, CONTROL_MAX)?;
    let value: Control = serde_json::from_slice(&bytes)?;
    ensure(
        serde_json::to_vec(&value)? == bytes,
        "canonical controller bytes",
    )?;
    ensure(
        value.schema == "trnm-single-artifact-controller-v1",
        "controller schema",
    )?;
    let expected = Expected {
        sha: parse_digest(&value.artifact_sha256)?,
        bytes: value.artifact_bytes,
    };
    expected.validate()?;
    if let Some(independent) = independent {
        ensure(independent == expected, "independent payload pins")?;
    }
    let context = value.context.context();
    ensure(
        context == artifact_context(expected),
        "explicit byte-pilot context",
    )?;
    let manifest_bytes = hex::decode(value.manifest_hex)?;
    let manifest = CellManifestV1::decode(&manifest_bytes)?;
    ensure(
        manifest.encode() == manifest_bytes
            && manifest.chunks().len() == 1
            && manifest.chunk_bytes() == MAX_BYTES as u32
            && manifest.size() == expected.bytes
            && manifest.payload_sha256() == expected.sha,
        "one exact declared artifact",
    )?;
    let binding = CellBep52StorageBindingV2::from_pinned_mapping(
        &manifest,
        parse_digest(&value.manifest_pin)?,
        &context,
        parse_digest(&value.mapping_pin)?,
        &hex::decode(value.mapping_hex)?,
    )?;
    Ok(Loaded {
        control_pin: pin,
        expected,
        binding,
    })
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Endpoint {
    pub schema: String,
    pub run_id: String,
    pub control_sha256: String,
    pub artifact_sha256: String,
    pub source_operation: String,
    pub source_pid: u32,
    pub address: String,
}

pub(super) fn endpoint(
    path: &Path,
    pin: [u8; 32],
    loaded: &Loaded,
    run: &str,
    source: Ipv4Addr,
) -> Result<SocketAddr> {
    let bytes = pinned_bytes(path, pin, 4096)?;
    let value: Endpoint = serde_json::from_slice(&bytes)?;
    ensure(
        serde_json::to_vec(&value)? == bytes,
        "canonical endpoint bytes",
    )?;
    ensure(
        value.schema == "trnm-single-artifact-endpoint-v1"
            && value.run_id == run
            && value.control_sha256 == hex::encode(loaded.control_pin)
            && value.artifact_sha256 == hex::encode(loaded.expected.sha)
            && value.source_operation == hex::encode(operation(run, loaded.control_pin, b"source"))
            && value.source_pid > 1,
        "independent endpoint context",
    )?;
    let endpoint: SocketAddr = value.address.parse()?;
    ensure(
        endpoint.ip() == IpAddr::V4(source) && endpoint.port() != 0,
        "one explicit expected source endpoint",
    )?;
    Ok(endpoint)
}
