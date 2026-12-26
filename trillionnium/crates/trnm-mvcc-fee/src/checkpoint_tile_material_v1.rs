//! Independent checkpoint-to-material replay, never ledger or hardness authority.
//! Full checkpoint bytes, bounded original activation bits and all derived A/B
//! values are checked. An observed hook is not proof of a complete model forward.
use serde::{
    de::{self, DeserializeSeed, MapAccess, SeqAccess, Visitor},
    Deserialize, Deserializer, Serialize,
};
use serde_json::Value;
use sha2::{Digest, Sha256};
use std::{
    cell::{Cell, RefCell},
    collections::BTreeMap,
    fmt,
    io::{self, Read, Seek, SeekFrom, Write},
    rc::Rc,
};
use trnm_crypto_primitives::{pon_work, qualified_work_task::DevelopmentTaskAdmission};
use trnm_protocol::{
    pon_wire::{hash, Hash},
    qualified_work_task::QualifiedWorkTask,
};

pub const MAX_CHECKPOINT_BYTES: u64 = 512 * 1024 * 1024;
pub const MAX_HEADER_BYTES: usize = 16 * 1024 * 1024;
pub const MAX_ACTIVATION_BYTES: usize = 1024 * 1024;
pub const MAX_DESCRIPTOR_BYTES: usize = 32 * 1024;
const TENSOR: &str = "model.layers.0.self_attn.q_proj.weight";
const WIDTH: usize = 576;
const SIDE: usize = 64;
const BYTES: usize = 64 * 64 * 4;
const Q: i64 = 4294967291;
const ORIGIN: &str = "actual-layer0-q_proj-prehook-post-RMSNorm";
const SCOPE: &str =
    "observed CPU base-model hook; no independent full-forward proof or source authority";
pub type MaterialResult<T> = std::result::Result<T, &'static str>;
fn require(ok: bool, error: &'static str) -> MaterialResult<()> {
    if ok {
        Ok(())
    } else {
        Err(error)
    }
}

/// Independent caller pinnings. Descriptor fields never select these expectations.
#[derive(Clone, Debug)]
pub struct PinnedTileContextV1 {
    pub network: Hash,
    pub parameters: Hash,
    pub checkpoint_sha256: Hash,
    pub checkpoint_bytes: u64,
    pub activation_sha256: Hash,
    pub model: Hash,
    pub input: Hash,
}
impl PinnedTileContextV1 {
    fn validate(&self) -> MaterialResult<()> {
        require(
            (10..=MAX_CHECKPOINT_BYTES).contains(&self.checkpoint_bytes),
            "CHECKPOINT_LIMIT",
        )?;
        require(
            [
                self.network,
                self.parameters,
                self.checkpoint_sha256,
                self.activation_sha256,
                self.model,
                self.input,
            ]
            .iter()
            .all(|v| *v != [0; 32]),
            "PINNED_CONTEXT",
        )
    }
}
pub fn policy_id() -> Hash {
    hash(b"checkpoint-tile-material-policy-v1", &[b"complete-SHA256-file512MiB/header16MiB/unique-json-depth128-map8192-array65536-name256/Smol-qproj-BF16-576x576-prefix64/F32LE-activation1MiB-T1..64-width576/exact-integer-ties-even-scale14-4-clip32767-128/no-nonfinite/field4294967291-Aoutk-Bktoken-pad-to64/descriptor32KiB/private-checked-no-chain-no-forward-no-hardness"])
}
#[derive(Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct TileMaterialDescriptorV1 {
    pub schema: String,
    pub policy: String,
    pub network: String,
    pub parameters: String,
    pub checkpoint_sha256: String,
    pub checkpoint_bytes: u64,
    pub header_sha256: String,
    pub header_bytes: u64,
    pub tensor_count: usize,
    pub tensor: String,
    pub tensor_dtype: String,
    pub tensor_shape: [u64; 2],
    pub tensor_offsets: [u64; 2],
    pub output_coordinates: [u64; 2],
    pub input_coordinates: [u64; 2],
    pub activation_sha256: String,
    pub activation_width: u64,
    pub real_token_columns: usize,
    pub padded_token_columns: usize,
    pub weight_scale_power: u8,
    pub activation_scale_power: u8,
    pub weight_clip: i64,
    pub activation_clip: i64,
    pub weight_clipped: usize,
    pub activation_clipped: usize,
    pub a_nonzero: usize,
    pub b_nonzero: usize,
    pub a_sha256: String,
    pub b_sha256: String,
    pub model: String,
    pub input: String,
    pub matrix_task: String,
    pub dense_base_product_multiplications: usize,
    pub sparse_b_base_product_multiplications: usize,
    pub chain_authority: bool,
    pub full_forward_verified: bool,
    pub hardness_accepted: bool,
    pub genuine_demand_verified: bool,
    pub marginal_contribution_accepted: bool,
}
/// Only successful original-byte replay constructs this immutable relationship.
#[derive(Debug)]
pub struct CheckedCheckpointTileMaterialV1 {
    descriptor: TileMaterialDescriptorV1,
    canonical_descriptor: Vec<u8>,
    descriptor_id: Hash,
    context: PinnedTileContextV1,
    matrix_task: Hash,
    checkpoint_bytes_read: u64,
}
impl CheckedCheckpointTileMaterialV1 {
    pub fn descriptor(&self) -> &TileMaterialDescriptorV1 {
        &self.descriptor
    }
    pub fn canonical_descriptor(&self) -> &[u8] {
        &self.canonical_descriptor
    }
    pub fn descriptor_id(&self) -> Hash {
        self.descriptor_id
    }
    pub fn checkpoint_bytes_read(&self) -> u64 {
        self.checkpoint_bytes_read
    }
    /// Bind the source-signature/context-checked crypto manifest. This does not
    /// check durable parent eligibility, withdrawal, replay or output consumption;
    /// the original Node owner still decides those facts from actual chain State.
    /// This produces no transaction, source permission, reward or chain weight.
    pub fn bind_admission(&self, admission: &DevelopmentTaskAdmission) -> MaterialResult<Hash> {
        let m = admission.manifest();
        m.validate().map_err(|_| "ADMISSION_MANIFEST")?;
        require(
            m.network == self.context.network && m.parameters == self.context.parameters,
            "ADMISSION_CONTEXT",
        )?;
        require(
            m.model == self.context.model
                && m.input == self.context.input
                && m.matrix_task == self.matrix_task
                && m.layer == QualifiedWorkTask::layer_id(self.context.model)
                && m.recipe == QualifiedWorkTask::recipe_id(),
            "ADMISSION_MATERIAL",
        )?;
        Ok(hash(
            b"checkpoint-tile-admission-binding-v1",
            &[&self.descriptor_id, &admission.manifest_id()],
        ))
    }
}

/// Local progress only: no signed bytes, material semantics or chain authority.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum MaterialPhase {
    ActivationHash,
    ActivationJson,
    ActivationFields,
    ActivationHex,
    HeaderRead,
    HeaderComplete,
    HeaderJson,
    TensorHeader,
    TensorSpans,
    CheckpointScan,
    WeightQuantization,
    ActivationNonfinite,
    ActivationQuantization,
    MatrixEncoding,
    MatrixBinding,
    TaskHash,
    DescriptorBuild,
    DescriptorJson,
    DescriptorEncoding,
    DescriptorHash,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct MaterialProgress {
    pub phase: MaterialPhase,
    /// Phase-local bytes/items; repeated boundaries may have the same value.
    pub completed: u64,
    pub checkpoint_bytes_read: u64,
}
struct Observer<'a> {
    callback: &'a mut dyn FnMut(MaterialProgress) -> MaterialResult<()>,
    first_error: Option<&'static str>,
    checkpoint_bytes_read: u64,
}
type Observed<'a> = Rc<RefCell<Observer<'a>>>;
fn pulse(o: &Observed<'_>, phase: MaterialPhase, completed: u64) -> MaterialResult<()> {
    let mut o = o.borrow_mut();
    if let Some(error) = o.first_error {
        return Err(error);
    }
    let event = MaterialProgress {
        phase,
        completed,
        checkpoint_bytes_read: o.checkpoint_bytes_read,
    };
    if let Err(error) = (o.callback)(event) {
        o.first_error = Some(error);
        return Err(error);
    }
    Ok(())
}
fn observed_error(o: &Observed<'_>, fallback: &'static str) -> &'static str {
    o.borrow().first_error.unwrap_or(fallback)
}
fn sha_observed(raw: &[u8], phase: MaterialPhase, o: &Observed<'_>) -> MaterialResult<Hash> {
    let mut h = Sha256::new();
    pulse(o, phase, 0)?;
    for (i, chunk) in raw.chunks(65_536).enumerate() {
        h.update(chunk);
        pulse(o, phase, ((i * 65_536) + chunk.len()) as u64)?;
    }
    Ok(h.finalize().into())
}
// serde_json's arbitrary_precision feature represents non-i64/u64 numbers as
// a private map in deserialize_any. Inspect the original numeric token bytes
// before the visitor can confuse that representation with a real JSON object.
// The Serde parser still owns all JSON syntax and UTF-8 validation.
#[derive(Default)]
enum JsonLex {
    #[default]
    Plain,
    String,
    Escape,
    Number {
        negative: bool,
        magnitude: u64,
    },
}
impl JsonLex {
    fn admit(&mut self, b: u8) -> io::Result<()> {
        match self {
            Self::String => {
                match b {
                    b'\\' => *self = Self::Escape,
                    b'"' => *self = Self::Plain,
                    _ => (),
                }
                return Ok(());
            }
            Self::Escape => {
                *self = Self::String;
                return Ok(());
            }
            Self::Number {
                negative,
                magnitude,
            } => {
                if b.is_ascii_digit() {
                    let digit = u64::from(b - b'0');
                    // -0 was a float in the non-arbitrary-precision visitor.
                    if *negative && *magnitude == 0 && digit == 0 {
                        return Err(io::Error::other("JSON_FLOAT"));
                    }
                    *magnitude = magnitude
                        .checked_mul(10)
                        .and_then(|v| v.checked_add(digit))
                        .filter(|v| !*negative || *v <= (1u64 << 63))
                        .ok_or_else(|| io::Error::other("JSON_FLOAT"))?;
                    return Ok(());
                }
                if matches!(b, b'.' | b'e' | b'E') {
                    return Err(io::Error::other("JSON_FLOAT"));
                }
                *self = Self::Plain;
            }
            Self::Plain => (),
        }
        match b {
            b'"' => *self = Self::String,
            b'-' => {
                *self = Self::Number {
                    negative: true,
                    magnitude: 0,
                };
            }
            b'0'..=b'9' => {
                *self = Self::Number {
                    negative: false,
                    magnitude: u64::from(b - b'0'),
                };
            }
            _ => (),
        }
        Ok(())
    }
}
// Reader checkpoints also cover a single long JSON string before Visitor entry.
struct JsonReader<'a, 'b> {
    raw: &'a [u8],
    position: Rc<Cell<u64>>,
    observed: Observed<'b>,
    phase: MaterialPhase,
    lex: JsonLex,
}
impl Read for JsonReader<'_, '_> {
    fn read(&mut self, out: &mut [u8]) -> io::Result<usize> {
        let at = self.position.get() as usize;
        if at.is_multiple_of(65_536) {
            pulse(&self.observed, self.phase, at as u64).map_err(io::Error::other)?;
        }
        let n = out
            .len()
            .min(self.raw.len().saturating_sub(at))
            .min(65_536 - at % 65_536);
        for &b in &self.raw[at..at + n] {
            self.lex.admit(b)?;
        }
        out[..n].copy_from_slice(&self.raw[at..at + n]);
        self.position.set((at + n) as u64);
        Ok(n)
    }
}
// Unique keys, float refusal and the original collection/depth limits stay intact.
#[derive(Clone)]
struct UniqueSeed<'a> {
    observed: Observed<'a>,
    phase: MaterialPhase,
    position: Rc<Cell<u64>>,
    nodes: Rc<Cell<u64>>,
}
impl<'de> DeserializeSeed<'de> for UniqueSeed<'_> {
    type Value = Value;
    fn deserialize<D: Deserializer<'de>>(self, d: D) -> std::result::Result<Value, D::Error> {
        let nodes = self.nodes.get();
        self.nodes.set(nodes + 1);
        if nodes.is_multiple_of(256) {
            pulse(&self.observed, self.phase, self.position.get()).map_err(de::Error::custom)?;
        }
        struct V<'a>(UniqueSeed<'a>);
        impl<'de> Visitor<'de> for V<'_> {
            type Value = Value;
            fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
                f.write_str("bounded unique JSON")
            }
            fn visit_bool<E: de::Error>(self, v: bool) -> std::result::Result<Value, E> {
                Ok(Value::Bool(v))
            }
            fn visit_i64<E: de::Error>(self, v: i64) -> std::result::Result<Value, E> {
                Ok(Value::from(v))
            }
            fn visit_u64<E: de::Error>(self, v: u64) -> std::result::Result<Value, E> {
                Ok(Value::from(v))
            }
            fn visit_f64<E: de::Error>(self, _: f64) -> std::result::Result<Value, E> {
                Err(E::custom("JSON_FLOAT"))
            }
            fn visit_str<E: de::Error>(self, v: &str) -> std::result::Result<Value, E> {
                Ok(Value::String(v.into()))
            }
            fn visit_string<E: de::Error>(self, v: String) -> std::result::Result<Value, E> {
                Ok(Value::String(v))
            }
            fn visit_unit<E: de::Error>(self) -> std::result::Result<Value, E> {
                Ok(Value::Null)
            }
            fn visit_seq<A: SeqAccess<'de>>(
                self,
                mut a: A,
            ) -> std::result::Result<Value, A::Error> {
                let mut rows = Vec::new();
                while let Some(v) = a.next_element_seed(self.0.clone())? {
                    if rows.len() >= 65536 {
                        return Err(de::Error::custom("JSON_ARRAY_LIMIT"));
                    }
                    rows.push(v);
                }
                Ok(Value::Array(rows))
            }
            fn visit_map<A: MapAccess<'de>>(
                self,
                mut a: A,
            ) -> std::result::Result<Value, A::Error> {
                let mut rows = serde_json::Map::new();
                while let Some(k) = a.next_key::<String>()? {
                    if rows.len() >= 8192 {
                        return Err(de::Error::custom("JSON_MAP_LIMIT"));
                    }
                    if rows.contains_key(&k) {
                        return Err(de::Error::custom("JSON_DUPLICATE"));
                    }
                    rows.insert(k, a.next_value_seed(self.0.clone())?);
                }
                Ok(Value::Object(rows))
            }
        }
        d.deserialize_any(V(self))
    }
}
fn parse_observed(
    raw: &[u8],
    limit: usize,
    phase: MaterialPhase,
    o: &Observed<'_>,
) -> MaterialResult<Value> {
    require(raw.len() <= limit, "JSON_BYTE_LIMIT")?;
    let position = Rc::new(Cell::new(0));
    let reader = JsonReader {
        raw,
        position: position.clone(),
        observed: o.clone(),
        phase,
        lex: JsonLex::default(),
    };
    let mut d = serde_json::Deserializer::from_reader(reader);
    let seed = UniqueSeed {
        observed: o.clone(),
        phase,
        position,
        nodes: Rc::new(Cell::new(0)),
    };
    let v = seed
        .deserialize(&mut d)
        .map_err(|_| observed_error(o, "STRICT_JSON"))?;
    d.end().map_err(|_| observed_error(o, "STRICT_JSON"))?;
    pulse(o, phase, raw.len() as u64)?;
    Ok(v)
}
struct DescriptorWriter<'a> {
    raw: Vec<u8>,
    observed: Observed<'a>,
}
impl Write for DescriptorWriter<'_> {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        let at = self.raw.len();
        let n = bytes.len().min(256 - at % 256);
        if at.is_multiple_of(256) {
            pulse(&self.observed, MaterialPhase::DescriptorEncoding, at as u64)
                .map_err(io::Error::other)?;
        }
        if at.checked_add(n).is_none_or(|v| v > MAX_DESCRIPTOR_BYTES) {
            return Err(io::Error::other("DESCRIPTOR_LIMIT"));
        }
        self.raw.extend_from_slice(&bytes[..n]);
        Ok(n)
    }
    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}
fn canonical_descriptor_observed(
    d: &TileMaterialDescriptorV1,
    o: &Observed<'_>,
) -> MaterialResult<Vec<u8>> {
    pulse(o, MaterialPhase::DescriptorBuild, 0)?;
    let v = serde_json::to_value(d).map_err(|_| "DESCRIPTOR_ENCODING")?;
    let sorted: BTreeMap<_, _> = v
        .as_object()
        .ok_or("DESCRIPTOR_ENCODING")?
        .iter()
        .map(|(k, v)| (k.clone(), v.clone()))
        .collect();
    pulse(o, MaterialPhase::DescriptorBuild, sorted.len() as u64)?;
    let mut writer = DescriptorWriter {
        raw: Vec::new(),
        observed: o.clone(),
    };
    serde_json::to_writer(&mut writer, &sorted)
        .map_err(|_| observed_error(o, "DESCRIPTOR_ENCODING"))?;
    pulse(
        o,
        MaterialPhase::DescriptorEncoding,
        writer.raw.len() as u64,
    )?;
    Ok(writer.raw)
}
fn sha(bytes: &[u8]) -> Hash {
    Sha256::digest(bytes).into()
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Tensor {
    dtype: String,
    shape: Vec<u64>,
    data_offsets: [u64; 2],
}
fn tensor_header(raw: &[u8], payload: u64, o: &Observed<'_>) -> MaterialResult<([u64; 2], usize)> {
    let v = parse_observed(raw, MAX_HEADER_BYTES, MaterialPhase::HeaderJson, o)?;
    let map = v.as_object().ok_or("HEADER_OBJECT")?;
    let mut spans = Vec::new();
    let mut target = None;
    for (index, (name, item)) in map.iter().enumerate() {
        if index.is_multiple_of(64) {
            pulse(o, MaterialPhase::TensorHeader, index as u64)?;
        }
        require(!name.is_empty() && name.len() <= 256, "TENSOR_NAME")?;
        if name == "__metadata__" {
            require(
                item.as_object().is_some_and(|m| {
                    m.iter()
                        .all(|(k, v)| k.len() <= 256 && v.as_str().is_some_and(|s| s.len() <= 4096))
                }),
                "METADATA",
            )?;
            continue;
        }
        let t: Tensor = serde_json::from_value(item.clone()).map_err(|_| "TENSOR_FIELDS")?;
        require(
            (1..=8).contains(&t.shape.len()) && t.shape.iter().all(|d| *d > 0 && *d < (1 << 31)),
            "TENSOR_SHAPE",
        )?;
        let width = match t.dtype.as_str() {
            "BOOL" | "U8" | "I8" => 1,
            "U16" | "I16" | "F16" | "BF16" => 2,
            "U32" | "I32" | "F32" => 4,
            "U64" | "I64" | "F64" => 8,
            _ => return Err("TENSOR_DTYPE"),
        };
        let bytes = t
            .shape
            .iter()
            .try_fold(width, |a: u64, b| a.checked_mul(*b))
            .ok_or("TENSOR_EXTENT")?;
        require(
            t.data_offsets[1].checked_sub(t.data_offsets[0]) == Some(bytes)
                && t.data_offsets[1] <= payload,
            "TENSOR_EXTENT",
        )?;
        if name == TENSOR {
            require(
                t.dtype == "BF16" && t.shape == [WIDTH as u64; 2],
                "TARGET_TENSOR",
            )?;
            target = Some(t.data_offsets);
        }
        spans.push(t.data_offsets);
    }
    pulse(o, MaterialPhase::TensorSpans, 0)?;
    spans.sort_unstable();
    let mut end = 0;
    for (index, [start, next]) in spans.iter().enumerate() {
        if index.is_multiple_of(64) {
            pulse(o, MaterialPhase::TensorSpans, index as u64)?;
        }
        require(*start == end, "TENSOR_COVERAGE")?;
        end = *next;
    }
    require(!spans.is_empty() && end == payload, "TENSOR_COVERAGE")?;
    Ok((target.ok_or("TARGET_TENSOR")?, spans.len()))
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Runtime {
    device: String,
    python: String,
    torch: String,
    transformers: String,
    safetensors: String,
    numpy: String,
    threads: u64,
    base_only: bool,
    training: bool,
    local_files_only: bool,
    trust_remote_code: bool,
    forward_calls: u64,
    hook_calls: u64,
    parameter_count: u64,
    storage_dtype: String,
    material_manifest_sha256: String,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Activation {
    schema: String,
    checkpoint_sha256: String,
    dtype: String,
    shape: [u64; 3],
    token_ids: Vec<u64>,
    attention_mask: Vec<u64>,
    positions: Vec<u64>,
    hidden_hex: String,
    producer_script_sha256: String,
    prompt_utf8_sha256: String,
    runtime: Runtime,
    activation_origin: String,
    scope: String,
}
fn hex_hash(v: &str) -> MaterialResult<Hash> {
    require(
        v.len() == 64
            && v.bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
        "HASH_ENCODING",
    )?;
    hex::decode(v)
        .map_err(|_| "HASH_ENCODING")?
        .try_into()
        .map_err(|_| "HASH_ENCODING")
}
fn activation(
    raw: &[u8],
    ctx: &PinnedTileContextV1,
    o: &Observed<'_>,
) -> MaterialResult<(usize, Vec<u8>)> {
    require(
        sha_observed(raw, MaterialPhase::ActivationHash, o)? == ctx.activation_sha256,
        "ACTIVATION_PIN",
    )?;
    let a: Activation = serde_json::from_value(parse_observed(
        raw,
        MAX_ACTIVATION_BYTES,
        MaterialPhase::ActivationJson,
        o,
    )?)
    .map_err(|_| "ACTIVATION_FIELDS")?;
    pulse(o, MaterialPhase::ActivationFields, 0)?;
    require(
        a.schema == "checkpoint-qproj-postnorm-activation-v1"
            && hex_hash(&a.checkpoint_sha256)? == ctx.checkpoint_sha256
            && a.dtype == "F32LE"
            && a.activation_origin == ORIGIN
            && a.scope == SCOPE,
        "ACTIVATION_PROFILE",
    )?;
    require(
        a.shape[0] == 1 && a.shape[2] == WIDTH as u64 && (1..=64).contains(&a.shape[1]),
        "ACTIVATION_SHAPE",
    )?;
    let t = a.shape[1] as usize;
    require(
        a.token_ids.len() == t
            && a.token_ids.iter().all(|v| *v < 49152)
            && a.attention_mask == vec![1; t]
            && a.positions == (0..t as u64).collect::<Vec<_>>(),
        "TOKEN_FIELDS",
    )?;
    hex_hash(&a.producer_script_sha256)?;
    hex_hash(&a.prompt_utf8_sha256)?;
    let r = a.runtime;
    hex_hash(&r.material_manifest_sha256)?;
    require(
        r.device == "cpu"
            && r.storage_dtype == "float32"
            && r.base_only
            && !r.training
            && r.local_files_only
            && !r.trust_remote_code
            && r.threads == 2
            && r.forward_calls == 1
            && r.hook_calls == 1
            && r.parameter_count == 134515008
            && [
                &r.python,
                &r.torch,
                &r.transformers,
                &r.safetensors,
                &r.numpy,
            ]
            .iter()
            .all(|s| !s.is_empty() && s.len() <= 128),
        "ACTIVATION_OBSERVATION_SCOPE",
    )?;
    require(a.hidden_hex.len() == t * WIDTH * 8, "ACTIVATION_BITS")?;
    let mut hidden = Vec::with_capacity(t * WIDTH * 4);
    for (index, chunk) in a.hidden_hex.as_bytes().chunks(512).enumerate() {
        pulse(o, MaterialPhase::ActivationHex, (index * 512) as u64)?;
        require(
            chunk
                .iter()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(b)),
            "ACTIVATION_BITS",
        )?;
        hidden.extend(hex::decode(chunk).map_err(|_| "ACTIVATION_BITS")?);
    }
    pulse(o, MaterialPhase::ActivationHex, a.hidden_hex.len() as u64)?;
    Ok((t, hidden))
}
/// Integer-only IEEE decoding, exact nearest/even before clipping. Large finite
/// exponents saturate before a shift; subnormals and signed zeros remain exact.
fn quantize(bits: u32, mantissa: u32, scale: i32, clip: i64) -> MaterialResult<(i64, bool)> {
    let exponent = (bits >> mantissa) & 255;
    require(exponent != 255, "NONFINITE")?;
    let negative = bits >> (mantissa + 8) != 0;
    let fraction = bits & ((1 << mantissa) - 1);
    let significand = if exponent == 0 {
        fraction as u64
    } else {
        (fraction | (1 << mantissa)) as u64
    };
    let power = if exponent == 0 {
        1 - 127 - mantissa as i32 + scale
    } else {
        exponent as i32 - 127 - mantissa as i32 + scale
    };
    let rounded = if power >= 0 {
        if power >= 63 || significand > (clip as u64 >> power) {
            clip as u64 + 1
        } else {
            significand << power
        }
    } else {
        let n = (-power) as u32;
        if n >= 64 {
            0
        } else {
            let whole = significand >> n;
            let rem = significand & ((1u64 << n) - 1);
            let half = 1u64 << (n - 1);
            whole + u64::from(rem > half || (rem == half && whole & 1 == 1))
        }
    };
    let clipped = rounded > clip as u64;
    let value = rounded.min(clip as u64) as i64;
    Ok((if negative { -value } else { value }, clipped))
}
fn encode_matrix(values: &[i64]) -> Vec<u8> {
    values
        .iter()
        .flat_map(|v| (v.rem_euclid(Q) as u32).to_le_bytes())
        .collect()
}

/// Derive and check all original material bytes. The full hash and tile use the
/// same second streaming read, with parsed header bytes compared against that
/// stream. No later un-hashed tile read can race the original-file commitment.
pub fn derive_checkpoint_tile_material_v1<R: Read + Seek, F: FnMut(u64) -> MaterialResult<()>>(
    checkpoint: &mut R,
    activation_raw: &[u8],
    expected_a: &[u8],
    expected_b: &[u8],
    ctx: &PinnedTileContextV1,
    mut progress: F,
) -> MaterialResult<CheckedCheckpointTileMaterialV1> {
    derive_checkpoint_tile_material_v1_with_progress(
        checkpoint,
        activation_raw,
        expected_a,
        expected_b,
        ctx,
        |event| {
            if event.phase == MaterialPhase::HeaderComplete
                || (event.phase == MaterialPhase::CheckpointScan
                    && event.completed > 0
                    && (event.completed.is_multiple_of(1024 * 1024)
                        || event.completed == ctx.checkpoint_bytes))
            {
                progress(event.checkpoint_bytes_read)
            } else {
                Ok(())
            }
        },
    )
}
pub fn derive_checkpoint_tile_material_v1_with_progress<
    R: Read + Seek,
    F: FnMut(MaterialProgress) -> MaterialResult<()>,
>(
    checkpoint: &mut R,
    activation_raw: &[u8],
    expected_a: &[u8],
    expected_b: &[u8],
    ctx: &PinnedTileContextV1,
    mut progress: F,
) -> MaterialResult<CheckedCheckpointTileMaterialV1> {
    let observed = Rc::new(RefCell::new(Observer {
        callback: &mut progress,
        first_error: None,
        checkpoint_bytes_read: 0,
    }));
    derive_observed(
        checkpoint,
        activation_raw,
        expected_a,
        expected_b,
        ctx,
        &observed,
    )
}
fn derive_observed<R: Read + Seek>(
    checkpoint: &mut R,
    activation_raw: &[u8],
    expected_a: &[u8],
    expected_b: &[u8],
    ctx: &PinnedTileContextV1,
    o: &Observed<'_>,
) -> MaterialResult<CheckedCheckpointTileMaterialV1> {
    ctx.validate()?;
    require(
        activation_raw.len() <= MAX_ACTIVATION_BYTES
            && expected_a.len() == BYTES
            && expected_b.len() == BYTES,
        "MATERIAL_LIMIT",
    )?;
    let (tokens, hidden) = activation(activation_raw, ctx, o)?;
    require(
        checkpoint
            .seek(SeekFrom::End(0))
            .map_err(|_| "CHECKPOINT_IO")?
            == ctx.checkpoint_bytes,
        "CHECKPOINT_SIZE",
    )?;
    checkpoint
        .seek(SeekFrom::Start(0))
        .map_err(|_| "CHECKPOINT_IO")?;
    pulse(o, MaterialPhase::HeaderRead, 0)?;
    let mut length = [0; 8];
    checkpoint
        .read_exact(&mut length)
        .map_err(|_| "CHECKPOINT_IO")?;
    let n = u64::from_le_bytes(length);
    require(
        (2..=MAX_HEADER_BYTES as u64).contains(&n) && n + 8 <= ctx.checkpoint_bytes,
        "HEADER_LIMIT",
    )?;
    let mut header = vec![0; n as usize];
    for (i, chunk) in header.chunks_mut(65_536).enumerate() {
        checkpoint.read_exact(chunk).map_err(|_| "CHECKPOINT_IO")?;
        o.borrow_mut().checkpoint_bytes_read = (i * 65_536 + chunk.len()) as u64 + 8;
        let bytes_read = o.borrow().checkpoint_bytes_read;
        pulse(o, MaterialPhase::HeaderRead, bytes_read)?;
    }
    pulse(o, MaterialPhase::HeaderComplete, n + 8)?;
    let (offsets, tensor_count) = tensor_header(&header, ctx.checkpoint_bytes - 8 - n, o)?;
    let payload = 8 + n;
    checkpoint
        .seek(SeekFrom::Start(0))
        .map_err(|_| "CHECKPOINT_IO")?;
    let mut tile = vec![0; SIDE * SIDE * 2];
    let mut hasher = Sha256::new();
    let mut buffer = vec![0; 65_536];
    let mut pos = 0u64;
    pulse(o, MaterialPhase::CheckpointScan, 0)?;
    while pos < ctx.checkpoint_bytes {
        let amount = (ctx.checkpoint_bytes - pos).min(buffer.len() as u64) as usize;
        checkpoint
            .read_exact(&mut buffer[..amount])
            .map_err(|_| "CHECKPOINT_IO")?;
        let chunk = &buffer[..amount];
        hasher.update(chunk);
        if pos < 8 {
            let last = 8.min(pos + amount as u64);
            require(
                chunk[..(last - pos) as usize] == length[pos as usize..last as usize],
                "CHECKPOINT_CHANGED",
            )?;
        }
        let lo = pos.max(8);
        let hi = (pos + amount as u64).min(payload);
        if lo < hi {
            require(
                chunk[(lo - pos) as usize..(hi - pos) as usize]
                    == header[(lo - 8) as usize..(hi - 8) as usize],
                "CHECKPOINT_CHANGED",
            )?;
        }
        for row in 0..SIDE {
            let start = payload + offsets[0] + (row * WIDTH * 2) as u64;
            let lo = pos.max(start);
            let hi = (pos + amount as u64).min(start + (SIDE * 2) as u64);
            if lo < hi {
                tile[row * SIDE * 2 + (lo - start) as usize
                    ..row * SIDE * 2 + (hi - start) as usize]
                    .copy_from_slice(&chunk[(lo - pos) as usize..(hi - pos) as usize]);
            }
        }
        pos += amount as u64;
        o.borrow_mut().checkpoint_bytes_read = n + 8 + pos;
        pulse(o, MaterialPhase::CheckpointScan, pos)?;
    }
    let mut extra = [0];
    require(
        checkpoint.read(&mut extra).map_err(|_| "CHECKPOINT_IO")? == 0,
        "CHECKPOINT_CHANGED",
    )?;
    require(
        Hash::from(hasher.finalize()) == ctx.checkpoint_sha256,
        "CHECKPOINT_PIN",
    )?;
    let mut a = Vec::with_capacity(4096);
    let mut b = vec![0; 4096];
    let (mut ca, mut cb) = (0, 0);
    for (i, bytes) in tile.chunks_exact(2).enumerate() {
        if i.is_multiple_of(256) {
            pulse(o, MaterialPhase::WeightQuantization, i as u64)?;
        }
        let (v, clipped) = quantize(
            u16::from_le_bytes(bytes.try_into().map_err(|_| "TILE_BITS")?) as u32,
            7,
            14,
            32767,
        )?;
        a.push(v);
        ca += usize::from(clipped);
    }
    // Reject every original activation nonfinite, including unselected coordinates.
    for (i, bytes) in hidden.chunks_exact(4).enumerate() {
        if i.is_multiple_of(256) {
            pulse(o, MaterialPhase::ActivationNonfinite, i as u64)?;
        }
        require(
            (u32::from_le_bytes(bytes.try_into().map_err(|_| "ACTIVATION_BITS")?) >> 23) & 255
                != 255,
            "NONFINITE",
        )?;
    }
    for k in 0..SIDE {
        pulse(
            o,
            MaterialPhase::ActivationQuantization,
            (k * tokens) as u64,
        )?;
        for token in 0..tokens {
            let at = (token * WIDTH + k) * 4;
            let (v, clipped) = quantize(
                u32::from_le_bytes(
                    hidden[at..at + 4]
                        .try_into()
                        .map_err(|_| "ACTIVATION_BITS")?,
                ),
                23,
                4,
                128,
            )?;
            b[k * SIDE + token] = v;
            cb += usize::from(clipped);
        }
    }
    pulse(o, MaterialPhase::MatrixEncoding, 0)?;
    let aa = encode_matrix(&a);
    pulse(o, MaterialPhase::MatrixEncoding, a.len() as u64)?;
    let bb = encode_matrix(&b);
    pulse(o, MaterialPhase::MatrixBinding, (a.len() + b.len()) as u64)?;
    require(aa == expected_a && bb == expected_b, "MATRIX_REPLAY")?;
    require(
        hash(b"artifact", &[&aa]) == ctx.model
            && hash(b"qualified-task-input-v1", &[&bb]) == ctx.input,
        "MATERIAL_PIN",
    )?;
    let av: Vec<_> = a.iter().map(|v| v.rem_euclid(Q) as u32).collect();
    let bv: Vec<_> = b.iter().map(|v| v.rem_euclid(Q) as u32).collect();
    let task = pon_work::task_id_with_progress(&av, &bv, &mut |completed| {
        pulse(o, MaterialPhase::TaskHash, completed)
    })
    .map_err(|error| match error {
        pon_work::VerificationError::Relation(_) => "MATRIX_TASK",
        pon_work::VerificationError::Cancelled(error) => error,
    })?;
    pulse(o, MaterialPhase::DescriptorBuild, 0)?;
    let nz = b.iter().filter(|v| **v != 0).count();
    let d = TileMaterialDescriptorV1 {
        schema: "checkpoint-tile-material-v1".into(),
        policy: hex::encode(policy_id()),
        network: hex::encode(ctx.network),
        parameters: hex::encode(ctx.parameters),
        checkpoint_sha256: hex::encode(ctx.checkpoint_sha256),
        checkpoint_bytes: ctx.checkpoint_bytes,
        header_sha256: hex::encode(sha(&header)),
        header_bytes: n,
        tensor_count,
        tensor: TENSOR.into(),
        tensor_dtype: "BF16LE".into(),
        tensor_shape: [576, 576],
        tensor_offsets: offsets,
        output_coordinates: [0, 64],
        input_coordinates: [0, 64],
        activation_sha256: hex::encode(ctx.activation_sha256),
        activation_width: 576,
        real_token_columns: tokens,
        padded_token_columns: 64 - tokens,
        weight_scale_power: 14,
        activation_scale_power: 4,
        weight_clip: 32767,
        activation_clip: 128,
        weight_clipped: ca,
        activation_clipped: cb,
        a_nonzero: a.iter().filter(|v| **v != 0).count(),
        b_nonzero: nz,
        a_sha256: hex::encode(sha(&aa)),
        b_sha256: hex::encode(sha(&bb)),
        model: hex::encode(ctx.model),
        input: hex::encode(ctx.input),
        matrix_task: hex::encode(task),
        dense_base_product_multiplications: 262144,
        sparse_b_base_product_multiplications: 64 * nz,
        chain_authority: false,
        full_forward_verified: false,
        hardness_accepted: false,
        genuine_demand_verified: false,
        marginal_contribution_accepted: false,
    };
    let canonical = canonical_descriptor_observed(&d, o)?;
    require(canonical.len() <= MAX_DESCRIPTOR_BYTES, "DESCRIPTOR_LIMIT")?;
    pulse(o, MaterialPhase::DescriptorHash, 0)?;
    let id = hash(b"checkpoint-tile-material-receipt-v1", &[&canonical]);
    pulse(o, MaterialPhase::DescriptorHash, canonical.len() as u64)?;
    Ok(CheckedCheckpointTileMaterialV1 {
        descriptor: d,
        canonical_descriptor: canonical,
        descriptor_id: id,
        context: ctx.clone(),
        matrix_task: task,
        checkpoint_bytes_read: n + 8 + pos,
    })
}
/// Closed canonical descriptor replay; descriptor claims cannot alter pinnings.
pub fn verify_checkpoint_tile_material_v1<R: Read + Seek, F: FnMut(u64) -> MaterialResult<()>>(
    checkpoint: &mut R,
    activation_raw: &[u8],
    descriptor_raw: &[u8],
    expected_a: &[u8],
    expected_b: &[u8],
    ctx: &PinnedTileContextV1,
    progress: F,
) -> MaterialResult<CheckedCheckpointTileMaterialV1> {
    let mut progress = progress;
    verify_checkpoint_tile_material_v1_with_progress(
        checkpoint,
        activation_raw,
        descriptor_raw,
        expected_a,
        expected_b,
        ctx,
        |event| {
            if event.phase == MaterialPhase::HeaderComplete
                || (event.phase == MaterialPhase::CheckpointScan
                    && event.completed > 0
                    && (event.completed.is_multiple_of(1024 * 1024)
                        || event.completed == ctx.checkpoint_bytes))
            {
                progress(event.checkpoint_bytes_read)
            } else {
                Ok(())
            }
        },
    )
}
pub fn verify_checkpoint_tile_material_v1_with_progress<
    R: Read + Seek,
    F: FnMut(MaterialProgress) -> MaterialResult<()>,
>(
    checkpoint: &mut R,
    activation_raw: &[u8],
    descriptor_raw: &[u8],
    expected_a: &[u8],
    expected_b: &[u8],
    ctx: &PinnedTileContextV1,
    mut progress: F,
) -> MaterialResult<CheckedCheckpointTileMaterialV1> {
    let o = Rc::new(RefCell::new(Observer {
        callback: &mut progress,
        first_error: None,
        checkpoint_bytes_read: 0,
    }));
    let claimed: TileMaterialDescriptorV1 = serde_json::from_value(parse_observed(
        descriptor_raw,
        MAX_DESCRIPTOR_BYTES,
        MaterialPhase::DescriptorJson,
        &o,
    )?)
    .map_err(|_| "DESCRIPTOR_FIELDS")?;
    require(
        canonical_descriptor_observed(&claimed, &o)? == descriptor_raw,
        "DESCRIPTOR_CANONICAL",
    )?;
    let checked = derive_observed(checkpoint, activation_raw, expected_a, expected_b, ctx, &o)?;
    require(claimed == checked.descriptor, "DESCRIPTOR_REPLAY")?;
    Ok(checked)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn parse_fixture(raw: &[u8]) -> MaterialResult<Value> {
        let mut callback = |_| Ok(());
        let o = Rc::new(RefCell::new(Observer {
            callback: &mut callback,
            first_error: None,
            checkpoint_bytes_read: 0,
        }));
        parse_observed(raw, MAX_HEADER_BYTES, MaterialPhase::HeaderJson, &o)
    }

    #[test]
    fn strict_numeric_tokens_reject_noninteger_and_overflow() {
        for raw in [
            "1.5", "1.0", "1e0", "1E+5", "-0", "-0.0", "-0e0",
            "18446744073709551616", "-9223372036854775809",
            r#"{"outer":[{"value":1.5}]}"#,
            r#"{"__metadata__":1.5}"#,
        ] {
            assert_eq!(parse_fixture(raw.as_bytes()), Err("STRICT_JSON"), "{raw}");
        }
    }

    #[test]
    fn strict_numeric_tokens_accept_integer_boundaries_and_escaped_strings() {
        let raw = br#"{"items":[0,-1,18446744073709551615,-9223372036854775808,true,null],"text":"1e98 escaped quote \" backslash \\ -0.0","$serde_json::private::Number":"1.5"}"#;
        let value = parse_fixture(raw).unwrap();
        assert_eq!(value["items"][2].as_u64(), Some(u64::MAX));
        assert_eq!(value["items"][3].as_i64(), Some(i64::MIN));
        assert_eq!(value["text"].as_str(), Some(r#"1e98 escaped quote " backslash \ -0.0"#));
        assert_eq!(value["$serde_json::private::Number"].as_str(), Some("1.5"));
        assert_eq!(parse_fixture(br#"{"same":1,"same":2}"#), Err("STRICT_JSON"));
    }

    #[test]
    fn strict_numeric_tokens_metadata_rejects_synthetic_number_map() {
        let mut callback = |_| Ok(());
        let o = Rc::new(RefCell::new(Observer {
            callback: &mut callback,
            first_error: None,
            checkpoint_bytes_read: 0,
        }));
        let bytes = 576u64 * 576 * 2;
        let valid = format!(r#"{{"__metadata__":{{"notes":"1.5"}},"{TENSOR}":{{"dtype":"BF16","shape":[576,576],"data_offsets":[0,{bytes}]}}}}"#);
        assert_eq!(tensor_header(valid.as_bytes(), bytes, &o), Ok(([0, bytes], 1)));
        let invalid = valid.replace(r#"{"notes":"1.5"}"#, "1.5");
        assert_eq!(tensor_header(invalid.as_bytes(), bytes, &o), Err("STRICT_JSON"));
    }

    #[test]
    fn strict_numeric_tokens_cross_reader_progress_boundary() {
        let raw = format!("[{}1.5]", " ".repeat(65_534));
        assert_eq!(parse_fixture(raw.as_bytes()), Err("STRICT_JSON"));
        let good = format!("[{}18446744073709551615]", " ".repeat(65_534));
        assert_eq!(parse_fixture(good.as_bytes()).unwrap()[0].as_u64(), Some(u64::MAX));
    }

    #[test]
    fn strict_numeric_tokens_preserve_progress_cancellation() {
        let raw = format!("[{}1.5]", " ".repeat(65_534));
        let mut reached = false;
        let mut callback = |progress: MaterialProgress| {
            if progress.completed >= 65_536 {
                reached = true;
                Err("CANCEL_ORIGINAL")
            } else {
                Ok(())
            }
        };
        let o = Rc::new(RefCell::new(Observer {
            callback: &mut callback,
            first_error: None,
            checkpoint_bytes_read: 0,
        }));
        assert_eq!(
            parse_observed(raw.as_bytes(), MAX_HEADER_BYTES, MaterialPhase::HeaderJson, &o),
            Err("CANCEL_ORIGINAL")
        );
        drop(o);
        assert!(reached);
    }

    #[test]
    fn all_finite_bf16_patterns_match_independent_exact_f64_powers_and_even_rounding() {
        // BF16 significands and the fixed power-of-two scale are exactly
        // representable in f64, including largest finite/subnormal patterns.
        for bits in 0..=u16::MAX {
            let raw = u32::from(bits) << 16;
            let value = f32::from_bits(raw) as f64;
            if value.is_finite() {
                let rounded = (value * 16384.0).round_ties_even();
                let clipped = rounded.clamp(-32767.0, 32767.0);
                assert_eq!(
                    quantize(u32::from(bits), 7, 14, 32767).unwrap(),
                    (clipped as i64, clipped != rounded),
                    "{bits:04x}"
                );
            } else {
                assert_eq!(quantize(u32::from(bits), 7, 14, 32767), Err("NONFINITE"));
            }
        }
    }
    #[test]
    fn ieee_integer_rounding_zero_subnormal_ties_clips_and_nonfinite() {
        for (value, expected) in [
            (0f32, 0),
            (-0f32, 0),
            (0.03125, 0),
            (0.09375, 2),
            (-0.09375, -2),
            (0.15625, 2),
            (8.0, 128),
            (8.03125, 128),
            (8.09375, 128),
        ] {
            assert_eq!(quantize(value.to_bits(), 23, 4, 128).unwrap().0, expected);
        }
        assert!(!quantize(8.03125f32.to_bits(), 23, 4, 128).unwrap().1);
        assert!(quantize(8.09375f32.to_bits(), 23, 4, 128).unwrap().1);
        for bits in [1, 0x80000001, 0x007fffff] {
            assert_eq!(quantize(bits, 23, 4, 128).unwrap(), (0, false));
        }
        assert_eq!(
            quantize(f32::MAX.to_bits(), 23, 4, 128).unwrap(),
            (128, true)
        );
        assert_eq!(quantize(0xff7fffff, 23, 4, 128).unwrap(), (-128, true));
        for bits in [0x7f800000, 0xff800000, 0x7fc00001] {
            assert_eq!(quantize(bits, 23, 4, 128), Err("NONFINITE"));
        }
        assert_eq!(quantize(0x3f80, 7, 14, 32767).unwrap(), (16384, false));
        assert_eq!(quantize(0x4000, 7, 14, 32767).unwrap(), (32767, true));
        assert_eq!(quantize(0x8000, 7, 14, 32767).unwrap(), (0, false));
        assert_eq!(quantize(0x7f7f, 7, 14, 32767).unwrap(), (32767, true));
        assert_eq!(quantize(0x7f80, 7, 14, 32767), Err("NONFINITE"));
    }
}
