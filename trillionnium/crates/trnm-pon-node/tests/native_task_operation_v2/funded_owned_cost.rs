//! Independent native validation of retained COST v5 and raw integer wait4 relations.
//!
//! This guard runs before native record_costs in the controlled development
//! consumer. It validates bounded statements, not physical execution provenance.
//! V2 measurement does not retain the caller's raw wait4 timeval. Consequently
//! charged CPU is cross-checked, never claimed to be independently reconstructed.
use super::*;
use serde_json::{json, Map, Number, Value};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};
use std::fs::{self, OpenOptions};
use std::io::Read;
#[cfg(unix)]
use std::os::unix::fs::{MetadataExt, OpenOptionsExt};

const MAX_JSON: usize = 4 * 1024 * 1024;
const MAX_TOTAL: usize = 128 * 1024 * 1024;
const CPU_SCOPE: &str =
    "wait4 owned collector PID plus descendants it reaped; excludes caller preparation and GPU";
const OWNED_FALSE: &str = "execution_authenticated funded_contract_bound cpu_budget_enforced cost_completeness_verified payment_authorized final_use_authorized production_activation may_dispatch_again";
const FUNDED_FALSE: &str = "execution_authenticated payment_signatures_verified native_transition_replayed current_branch_membership_authenticated native_payment_verified settlement_authorized learning_reward_authorized consensus_credit_authorized cost_completeness_verified hard_cpu_quota_enforced production_activation may_dispatch_again";
const BOOTSTRAP: &str = "import os,runpy,sys;os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false',PYTHONDONTWRITEBYTECODE='1');sys.path.insert(0,sys.argv[1]);os.environ['PYTHONPATH']=sys.argv[1];sys.argv=['paired_cold',*sys.argv[2:]];runpy.run_module('cell_experiments.paired_cold',run_name='__main__')";
const RECEIPT: &str = "trnm-funded-owned-native-cost-validation-v2";
type Checked<T> = Result<T, String>;

fn need(ok: bool, code: &str) -> Checked<()> {
    if ok {
        Ok(())
    } else {
        Err(code.to_owned())
    }
}
fn sha(raw: &[u8]) -> String {
    hex::encode(Sha256::digest(raw))
}
fn object(value: &Value) -> Checked<&Map<String, Value>> {
    value
        .as_object()
        .ok_or_else(|| "OWNED_COST_OBJECT".to_owned())
}
fn string(value: &Value) -> Checked<&str> {
    value.as_str().ok_or_else(|| "OWNED_COST_STRING".to_owned())
}
fn uint(value: &Value) -> Checked<u64> {
    value
        .as_u64()
        .ok_or_else(|| "OWNED_COST_INTEGER".to_owned())
}
fn pin(value: &Value) -> Checked<&str> {
    let s = string(value)?;
    need(
        s.len() == 64
            && s != "0".repeat(64)
            && s.bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
        "OWNED_COST_PIN",
    )?;
    Ok(s)
}
fn fields(value: &Value, expected: &str) -> Checked<()> {
    let actual: BTreeSet<&str> = object(value)?.keys().map(String::as_str).collect();
    let expected: BTreeSet<&str> = expected.split_whitespace().collect();
    need(actual == expected, "OWNED_COST_FIELDS")
}
fn false_fields(value: &Value, names: &str) -> Checked<()> {
    for name in names.split_whitespace() {
        need(value[name].as_bool() == Some(false), "OWNED_COST_AUTHORITY")?;
    }
    Ok(())
}
fn bounded(value: &Value, low: u64, high: u64) -> Checked<u64> {
    let number = uint(value)?;
    need((low..=high).contains(&number), "OWNED_COST_RANGE")?;
    Ok(number)
}

fn parse(raw: &[u8]) -> Checked<Value> {
    let mut parser = StrictJson { raw, position: 0 };
    let value = parser.value(0)?;
    parser.space();
    need(parser.position == raw.len(), "OWNED_COST_JSON")?;
    Ok(value)
}

// Frame actual JSON containers before decoding scalars. Under serde_json's
// workspace-unified arbitrary_precision feature, deserialize_any reports some
// numeric tokens through a private map visitor. Treating that callback as a
// real object hides nonfinite numbers; treating a matching object key as a
// number would let supplied JSON objects impersonate numeric COST fields.
struct StrictJson<'a> {
    raw: &'a [u8],
    position: usize,
}
impl StrictJson<'_> {
    fn space(&mut self) {
        while self
            .raw
            .get(self.position)
            .is_some_and(|byte| b" \t\r\n".contains(byte))
        {
            self.position += 1;
        }
    }
    fn take(&mut self, byte: u8) -> Checked<()> {
        self.space();
        need(
            self.raw.get(self.position) == Some(&byte),
            "OWNED_COST_JSON",
        )?;
        self.position += 1;
        Ok(())
    }
    fn string(&mut self) -> Checked<String> {
        self.space();
        let end = string_end(self.raw, self.position).map_err(|_| "OWNED_COST_JSON".to_owned())?;
        let text = serde_json::from_slice(&self.raw[self.position..end])
            .map_err(|_| "OWNED_COST_JSON".to_owned())?;
        self.position = end;
        Ok(text)
    }
    fn number(&mut self) -> Checked<Value> {
        let start = self.position;
        while self
            .raw
            .get(self.position)
            .is_some_and(|byte| !b" \t\r\n,]}".contains(byte))
        {
            self.position += 1;
        }
        let token = &self.raw[start..self.position];
        // Number owns the original JSON numeric grammar. This invocation sees
        // only a literal numeric token, never a caller-supplied object.
        let grammar: Number =
            serde_json::from_slice(token).map_err(|_| "OWNED_COST_JSON".to_owned())?;
        need(grammar.as_f64().is_some(), "OWNED_COST_JSON")?;
        let text = std::str::from_utf8(token).map_err(|_| "OWNED_COST_JSON".to_owned())?;
        if let Ok(value) = text.parse::<u64>() {
            return Ok(Value::Number(value.into()));
        }
        if text != "-0" {
            if let Ok(value) = text.parse::<i64>() {
                return Ok(Value::Number(value.into()));
            }
        }
        // Decimal/exponent tokens and negative zero must remain non-integer
        // values, so uint cannot accept them after Cargo feature unification.
        let value = text
            .parse::<f64>()
            .map_err(|_| "OWNED_COST_JSON".to_owned())?;
        Number::from_f64(value)
            .map(Value::Number)
            .ok_or_else(|| "OWNED_COST_JSON".to_owned())
    }
    fn value(&mut self, depth: usize) -> Checked<Value> {
        self.space();
        match self.raw.get(self.position) {
            Some(b'"') => self.string().map(Value::String),
            Some(b'{') => {
                // Retain serde_json's original maximum of 127 nested containers.
                need(depth < 127, "OWNED_COST_JSON")?;
                self.position += 1;
                let mut values = Map::new();
                self.space();
                if self.raw.get(self.position) == Some(&b'}') {
                    self.position += 1;
                    return Ok(Value::Object(values));
                }
                loop {
                    need(values.len() < 8192, "OWNED_COST_JSON")?;
                    let key = self.string()?;
                    need(!values.contains_key(&key), "OWNED_COST_JSON")?;
                    self.take(b':')?;
                    values.insert(key, self.value(depth + 1)?);
                    self.space();
                    if self.raw.get(self.position) == Some(&b'}') {
                        self.position += 1;
                        return Ok(Value::Object(values));
                    }
                    self.take(b',')?;
                }
            }
            Some(b'[') => {
                need(depth < 127, "OWNED_COST_JSON")?;
                self.position += 1;
                let mut values = Vec::new();
                self.space();
                if self.raw.get(self.position) == Some(&b']') {
                    self.position += 1;
                    return Ok(Value::Array(values));
                }
                loop {
                    need(values.len() < 65_536, "OWNED_COST_JSON")?;
                    values.push(self.value(depth + 1)?);
                    self.space();
                    if self.raw.get(self.position) == Some(&b']') {
                        self.position += 1;
                        return Ok(Value::Array(values));
                    }
                    self.take(b',')?;
                }
            }
            Some(b'-' | b'0'..=b'9') => self.number(),
            _ => {
                for (literal, value) in [
                    (b"true".as_slice(), Value::Bool(true)),
                    (b"false".as_slice(), Value::Bool(false)),
                    (b"null".as_slice(), Value::Null),
                ] {
                    if self.raw[self.position..].starts_with(literal) {
                        self.position += literal.len();
                        return Ok(value);
                    }
                }
                Err("OWNED_COST_JSON".to_owned())
            }
        }
    }
}

// Extract an already strictly parsed top-level value without reformatting its
// float spelling. Existing Python policy hashes cover those exact canonical
// bytes; no binary64-to-decimal equivalence or new JSON numeric domain is assumed.
fn whitespace(raw: &[u8], cursor: &mut usize) {
    while *cursor < raw.len() && raw[*cursor].is_ascii_whitespace() {
        *cursor += 1;
    }
}
fn string_end(raw: &[u8], start: usize) -> Checked<usize> {
    need(raw.get(start) == Some(&b'"'), "OWNED_COST_JSON_SPAN")?;
    let mut i = start + 1;
    while i < raw.len() {
        match raw[i] {
            b'"' => return Ok(i + 1),
            b'\\' => i += 2,
            _ => i += 1,
        }
    }
    Err("OWNED_COST_JSON_SPAN".to_owned())
}
fn value_end(raw: &[u8], start: usize) -> Checked<usize> {
    match raw.get(start) {
        Some(b'"') => string_end(raw, start),
        Some(b'{') | Some(b'[') => {
            let mut depth = 1usize;
            let mut i = start + 1;
            while i < raw.len() {
                match raw[i] {
                    b'"' => {
                        i = string_end(raw, i)?;
                        continue;
                    }
                    b'{' | b'[' => depth += 1,
                    b'}' | b']' => {
                        depth -= 1;
                        if depth == 0 {
                            return Ok(i + 1);
                        }
                    }
                    _ => {}
                }
                i += 1;
            }
            Err("OWNED_COST_JSON_SPAN".to_owned())
        }
        Some(_) => {
            let mut i = start;
            while i < raw.len() && !raw[i].is_ascii_whitespace() && !b",}]".contains(&raw[i]) {
                i += 1;
            }
            need(i > start, "OWNED_COST_JSON_SPAN")?;
            Ok(i)
        }
        None => Err("OWNED_COST_JSON_SPAN".to_owned()),
    }
}
fn member<'a>(raw: &'a [u8], name: &str) -> Checked<&'a [u8]> {
    let mut i = 0;
    whitespace(raw, &mut i);
    need(raw.get(i) == Some(&b'{'), "OWNED_COST_JSON_SPAN")?;
    i += 1;
    loop {
        whitespace(raw, &mut i);
        let end = string_end(raw, i)?;
        let key: String =
            serde_json::from_slice(&raw[i..end]).map_err(|_| "OWNED_COST_JSON_SPAN".to_owned())?;
        i = end;
        whitespace(raw, &mut i);
        need(raw.get(i) == Some(&b':'), "OWNED_COST_JSON_SPAN")?;
        i += 1;
        whitespace(raw, &mut i);
        let start = i;
        i = value_end(raw, i)?;
        if key == name {
            return Ok(&raw[start..i]);
        }
        whitespace(raw, &mut i);
        need(raw.get(i) == Some(&b','), "OWNED_COST_JSON_MEMBER")?;
        i += 1;
    }
}

struct Inputs {
    root: std::path::PathBuf,
    total: usize,
    pins: BTreeMap<String, String>,
}
impl Inputs {
    fn read(&mut self, relative: &str, limit: usize, empty: bool) -> Checked<Vec<u8>> {
        let relative_path = Path::new(relative);
        need(
            !relative_path.is_absolute()
                && relative_path
                    .components()
                    .all(|c| matches!(c, std::path::Component::Normal(_))),
            "OWNED_COST_PATH",
        )?;
        let mut path = self.root.clone();
        for component in relative_path.components() {
            path.push(component.as_os_str());
            let meta = fs::symlink_metadata(&path).map_err(|_| "OWNED_COST_FILE".to_owned())?;
            need(!meta.file_type().is_symlink(), "OWNED_COST_FILE")?;
        }
        let mut options = OpenOptions::new();
        options.read(true);
        #[cfg(unix)]
        options.custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK | libc::O_CLOEXEC);
        #[cfg(not(unix))]
        return Err("OWNED_COST_UNSUPPORTED_FILE_PROFILE".to_owned());
        let mut file = options
            .open(&path)
            .map_err(|_| "OWNED_COST_FILE".to_owned())?;
        let before = file.metadata().map_err(|_| "OWNED_COST_FILE".to_owned())?;
        need(
            before.is_file() && (empty || before.len() > 0) && before.len() <= limit as u64,
            "OWNED_COST_FILE_LIMIT",
        )?;
        #[cfg(unix)]
        need(before.nlink() == 1, "OWNED_COST_FILE")?;
        let mut raw = Vec::new();
        file.by_ref()
            .take(limit as u64 + 1)
            .read_to_end(&mut raw)
            .map_err(|_| "OWNED_COST_FILE".to_owned())?;
        let after = file.metadata().map_err(|_| "OWNED_COST_FILE".to_owned())?;
        let named = fs::symlink_metadata(&path).map_err(|_| "OWNED_COST_FILE".to_owned())?;
        need(
            raw.len() as u64 == before.len() && raw.len() <= limit && named.is_file(),
            "OWNED_COST_FILE_CHANGED",
        )?;
        #[cfg(unix)]
        {
            let identity = |m: &fs::Metadata| {
                (
                    m.dev(),
                    m.ino(),
                    m.len(),
                    m.mtime(),
                    m.mtime_nsec(),
                    m.ctime(),
                    m.ctime_nsec(),
                    m.nlink(),
                )
            };
            need(
                identity(&before) == identity(&after) && identity(&before) == identity(&named),
                "OWNED_COST_FILE_CHANGED",
            )?;
        }
        self.total = self
            .total
            .checked_add(raw.len())
            .ok_or("OWNED_COST_TOTAL")?;
        need(self.total <= MAX_TOTAL, "OWNED_COST_TOTAL")?;
        self.pins.insert(relative.to_owned(), sha(&raw));
        Ok(raw)
    }
    fn json(&mut self, name: &str, limit: usize) -> Checked<(Vec<u8>, Value)> {
        let raw = self.read(name, limit, false)?;
        let value = parse(&raw)?;
        Ok((raw, value))
    }
}

fn source_bytes() -> [(&'static str, &'static [u8]); 11] {
    macro_rules! source {
        ($name:literal) => {
            (
                $name,
                include_bytes!(concat!(
                    env!("CARGO_MANIFEST_DIR"),
                    "/../../../scripts/",
                    $name
                ))
                .as_slice(),
            )
        };
    }
    [
        source!("dev_circuit_evaluation.py"),
        source!("dev_intake_evaluation.py"),
        source!("dev_loop_identity.py"),
        source!("dev_runtime_artifacts.py"),
        source!("dev_evaluation_payment.py"),
        source!("cell_learning_business_economics.py"),
        source!("cell_adoption_readback.py"),
        source!("dev_funded_owned_evaluation.py"),
        source!("dev_owned_evaluation.py"),
        source!("w1_owned_process_collector_v1.py"),
        source!("dev_owned_wait4_timeval.py"),
    ]
}
fn schemas(admission: &Value) -> Checked<(&'static str, &'static str)> {
    match admission["schema"].as_str() {
        Some("trnm-isolated-circuit-evaluation-request-v3") => Ok((
            "trnm-isolated-circuit-evaluation-delivery-v3",
            "trnm-isolated-circuit-evaluation-cost-v5",
        )),
        Some("trnm-isolated-plain-paired-evaluation-request-v3") => Ok((
            "trnm-isolated-plain-paired-evaluation-delivery-v3",
            "trnm-isolated-plain-paired-evaluation-cost-v5",
        )),
        Some("trnm-isolated-bound-paired-evaluation-request-v6") => Ok((
            "trnm-isolated-bound-paired-evaluation-delivery-v6",
            "trnm-isolated-plain-paired-evaluation-cost-v5",
        )),
        Some("trnm-isolated-bound-paired-evaluation-request-v7") => Ok((
            "trnm-isolated-bound-paired-evaluation-delivery-v7",
            "trnm-isolated-plain-paired-evaluation-cost-v5",
        )),
        _ => Err("OWNED_COST_ACTIVE_FAMILY".to_owned()),
    }
}
fn raw_wait4_layout() -> Value {
    json!({
        "c_int_bytes":4,"c_long_bytes":8,"pointer_bytes":8,"timeval_bytes":16,"rusage_bytes":144,
        "timeval_offsets":{"tv_sec":0,"tv_usec":8},
        "rusage_offsets":{"ru_utime":0,"ru_stime":16,"ru_maxrss":32,"ru_ixrss":40,"ru_idrss":48,
            "ru_isrss":56,"ru_minflt":64,"ru_majflt":72,"ru_nswap":80,"ru_inblock":88,"ru_oublock":96,
            "ru_msgsnd":104,"ru_msgrcv":112,"ru_nsignals":120,"ru_nvcsw":128,"ru_nivcsw":136}
    })
}
fn raw_wait4_abi(value: &Value) -> Checked<()> {
    fields(
        value,
        "schema system machine byteorder glibc_version layout",
    )?;
    need(
        value["schema"] == "trnm-linux-glibc-lp64-rusage-v1"
            && value["system"] == "linux"
            && value["machine"] == "x86_64"
            && value["byteorder"] == "little"
            && value["layout"] == raw_wait4_layout(),
        "OWNED_COST_RAW_TIMEVAL_ABI",
    )?;
    let version = string(&value["glibc_version"])?;
    let parts: Vec<_> = version.split('.').collect();
    need(
        (2..=3).contains(&parts.len())
            && parts.iter().all(|part| {
                !part.is_empty()
                    && part.len() <= 3
                    && part.as_bytes().iter().all(u8::is_ascii_digit)
            }),
        "OWNED_COST_RAW_TIMEVAL_ABI",
    )?;
    for item in object(&value["layout"])?.values() {
        if item.is_object() {
            for integer in object(item)?.values() {
                uint(integer)?;
            }
        } else {
            uint(item)?;
        }
    }
    Ok(())
}
fn completed_raw_wait4_cpu(
    value: &Value,
    abi: &Value,
    collector_pid: u64,
    started: u64,
    completed: u64,
) -> Checked<u64> {
    fields(value, "schema abi requested_pid returned_pid options status observed_monotonic_ns user system rusage_wire_hex")?;
    raw_wait4_abi(&value["abi"])?;
    need(
        value["schema"] == "trnm-owned-caller-wait4-timeval-v1"
            && value["abi"] == *abi
            && bounded(&value["requested_pid"], 1, i32::MAX as u64)? == collector_pid
            && uint(&value["returned_pid"])? == collector_pid
            && uint(&value["options"])? == 1
            && uint(&value["status"])? == 0,
        "OWNED_COST_RAW_TIMEVAL_OWNERSHIP",
    )?;
    let observed = uint(&value["observed_monotonic_ns"])?;
    need(
        started <= observed && observed <= completed,
        "OWNED_COST_RAW_TIMEVAL_CLOCK",
    )?;
    let wire = string(&value["rusage_wire_hex"])?;
    need(
        wire.len() == 288
            && wire
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte)),
        "OWNED_COST_RAW_TIMEVAL_WIRE",
    )?;
    let raw = hex::decode(wire).map_err(|_| "OWNED_COST_RAW_TIMEVAL_WIRE".to_owned())?;
    let mut total = 0_u64;
    for (name, offset) in [("user", 0_usize), ("system", 16_usize)] {
        fields(&value[name], "seconds microseconds")?;
        let seconds = uint(&value[name]["seconds"])?;
        let microseconds = uint(&value[name]["microseconds"])?;
        need(
            microseconds < 1_000_000,
            "OWNED_COST_RAW_TIMEVAL_NORMALIZATION",
        )?;
        let seconds_bytes: [u8; 8] = raw[offset..offset + 8]
            .try_into()
            .map_err(|_| "OWNED_COST_RAW_TIMEVAL_WIRE".to_owned())?;
        let microseconds_bytes: [u8; 8] = raw[offset + 8..offset + 16]
            .try_into()
            .map_err(|_| "OWNED_COST_RAW_TIMEVAL_WIRE".to_owned())?;
        let supplied_seconds = u64::try_from(i64::from_le_bytes(seconds_bytes))
            .map_err(|_| "OWNED_COST_RAW_TIMEVAL_WIRE".to_owned())?;
        let supplied_microseconds = u64::try_from(i64::from_le_bytes(microseconds_bytes))
            .map_err(|_| "OWNED_COST_RAW_TIMEVAL_WIRE".to_owned())?;
        need(
            seconds == supplied_seconds && microseconds == supplied_microseconds,
            "OWNED_COST_RAW_TIMEVAL_WIRE",
        )?;
        let part = seconds
            .checked_mul(1_000_000_000)
            .and_then(|ns| {
                microseconds
                    .checked_mul(1_000)
                    .and_then(|us| ns.checked_add(us))
            })
            .ok_or("OWNED_COST_RAW_TIMEVAL_OVERFLOW")?;
        total = total
            .checked_add(part)
            .ok_or("OWNED_COST_RAW_TIMEVAL_OVERFLOW")?;
    }
    // This verifies supplied bytes. It does not authenticate the libc/kernel
    // observation. The collector's already-inclusive child rows are not added.
    Ok(total)
}

fn birth(value: &Value, boot: &str) -> Checked<(u64, u64)> {
    fields(value, "boot_id parent pid start_ticks state")?;
    need(value["boot_id"] == boot, "OWNED_COST_BOOT")?;
    let pid = bounded(&value["pid"], 1, i32::MAX as u64)?;
    bounded(&value["parent"], 0, i32::MAX as u64)?;
    let ticks = bounded(&value["start_ticks"], 1, i64::MAX as u64)?;
    need(
        matches!(
            string(&value["state"])?,
            "R" | "S" | "D" | "Z" | "X" | "T" | "t" | "I" | "W" | "P"
        ),
        "OWNED_COST_BIRTH",
    )?;
    Ok((pid, ticks))
}

pub(super) struct Verified {
    pub cpu_ns: u64,
    pub receipt: Value,
}
pub(super) fn validate(
    job: &Path,
    admission_before: &Value,
    terms: &FundedServiceContractV1,
    binding: &NativeTaskOperationBindingV2,
    evaluator_pid: u32,
) -> Checked<Verified> {
    let mut inputs = Inputs {
        root: job.to_path_buf(),
        total: 0,
        pins: BTreeMap::new(),
    };
    let (admission_raw, admission) = inputs.json("ADMISSION.json", MAX_JSON)?;
    need(
        admission == *admission_before && sha(&admission_raw) == hex::encode(terms.request),
        "OWNED_COST_SIGNED_ADMISSION",
    )?;
    let (delivery_schema, cost_schema) = schemas(&admission)?;
    need(
        admission["output_schema"] == delivery_schema
            && admission["pins"]["candidate"] == hex::encode(terms.model)
            && admission["pins"]["request"] == hex::encode(terms.input)
            && admission["source_listing_sha256"] == hex::encode(terms.evaluation_protocol),
        "OWNED_COST_NATIVE_IDENTITY",
    )?;
    let cpu_cap = bounded(&admission["cpu_limit_ns"], 1, u64::MAX)?;
    let examples = bounded(&admission["evaluated_examples"], 1, u64::MAX)?;
    need(
        binding.target_scope == terms.evaluation_protocol
            && binding.resource_cap
                == NativeBudgetResourcesV1::Evaluation {
                    evaluation_cpu_ns: cpu_cap,
                    evaluated_examples: examples,
                },
        "OWNED_COST_NATIVE_BUDGET",
    )?;
    for (name, field) in [
        ("SOURCE.json", "source_listing_sha256"),
        ("FROZEN.json", "freeze_file_sha256"),
        ("PAIRED_INPUT.json", "request_file_sha256"),
    ] {
        need(
            sha(&inputs.read(name, 16 * 1024 * 1024, false)?) == pin(&admission[field])?,
            "OWNED_COST_INPUT_PIN",
        )?;
    }
    let policy = &admission["owned_execution_policy"];
    fields(policy, "schema command cwd materials request_path python_executable python_elf pyvenv_config_sha256 payload_interpreter_binding unshare_executable wall_limit_ns cleanup_grace_ms max_processes max_log_bytes source_sha256 executable_sha256 supervisor_executable_sha256 original_per_arm_timeout_seconds caller_wait4_abi")?;
    let policy_raw = member(&admission_raw, "owned_execution_policy")?;
    need(
        policy["schema"] == "trnm-funded-paired-owned-policy-v2"
            && sha(policy_raw) == pin(&admission["owned_execution_policy_sha256"])?,
        "OWNED_COST_POLICY",
    )?;
    raw_wait4_abi(&policy["caller_wait4_abi"])?;
    let cwd = string(&policy["cwd"])?;
    need(
        Path::new(cwd).is_absolute()
            && !Path::new(cwd)
                .components()
                .any(|c| c == std::path::Component::ParentDir),
        "OWNED_COST_PATH",
    )?;
    let wall_cap = bounded(&policy["wall_limit_ns"], 1, 86_400_000_000_000)?;
    let max_processes = bounded(&policy["max_processes"], 4, 4096)?;
    let max_log = bounded(&policy["max_log_bytes"], 1024, 16 * 1024 * 1024)? as usize;
    let cleanup = bounded(&policy["cleanup_grace_ms"], 100, 30_000)?;
    let sources = object(&policy["source_sha256"])?;
    need(sources.len() == 11, "OWNED_COST_SOURCE_ROSTER")?;
    for (name, compiled) in source_bytes() {
        let expected = sha(compiled);
        need(
            policy["source_sha256"][name] == expected
                && sha(&inputs.read(
                    &format!("funded-evaluator-sources/{name}"),
                    MAX_JSON,
                    false,
                )?) == expected,
            "OWNED_COST_COMPILED_SOURCE",
        )?;
    }
    if !policy["pyvenv_config_sha256"].is_null() {
        need(
            sha(&inputs.read(
                "funded-evaluator-sources/payload-pyvenv.cfg",
                1024 * 1024,
                false,
            )?) == pin(&policy["pyvenv_config_sha256"])?,
            "OWNED_COST_VENV_PIN",
        )?;
    }
    for name in [
        "python_elf",
        "python_executable",
        "materials",
        "request_path",
        "unshare_executable",
    ] {
        let path = Path::new(string(&policy[name])?);
        need(
            path.is_absolute()
                && !path
                    .components()
                    .any(|c| c == std::path::Component::ParentDir),
            "OWNED_COST_PATH",
        )?;
    }
    for name in ["executable_sha256", "supervisor_executable_sha256"] {
        pin(&policy[name])?;
    }
    let frozen_raw = inputs.read("FROZEN.json", 16 * 1024 * 1024, false)?;
    need(
        sha(&frozen_raw) == pin(&admission["freeze_file_sha256"])?,
        "OWNED_COST_INPUT_PIN",
    )?;
    let frozen = parse(&frozen_raw)?;
    let (expected_family, manifest_schema) = if cost_schema.contains("-circuit-") {
        (
            "hepta-local-routed-circuit-v1",
            "hepta.frozen-circuit-bundle.v1",
        )
    } else {
        ("hepta-smollm2-coding-sft-v1", "hepta.experimental-model.v1")
    };
    need(
        frozen["schema"] == "hepta.paired-cold.freeze.v1"
            && sha(frozen_raw.trim_ascii()) == pin(&admission["pins"]["freeze"])?
            && frozen["candidate"]["schema"] == manifest_schema
            && frozen["parent"]["schema"] == manifest_schema
            && frozen["candidate"]["family"] == expected_family
            && frozen["parent"]["family"] == expected_family
            && sha(member(&frozen_raw, "candidate")?) == hex::encode(terms.model)
            && sha(member(&frozen_raw, "parent")?) == pin(&admission["parent"])?,
        "OWNED_COST_FROZEN_MODEL_IDENTITY",
    )?;
    let request_raw = inputs.read("PAIRED_INPUT.json", 16 * 1024 * 1024, false)?;
    parse(&request_raw)?;
    need(
        sha(&request_raw) == pin(&admission["request_file_sha256"])?
            && sha(request_raw.trim_ascii()) == hex::encode(terms.input),
        "OWNED_COST_PAIRED_REQUEST_IDENTITY",
    )?;
    let arm_timeout = policy["original_per_arm_timeout_seconds"]
        .as_f64()
        .ok_or("OWNED_COST_ARM_TIMEOUT")?;
    need(
        arm_timeout.is_finite()
            && arm_timeout > 0.0
            && arm_timeout <= 86400.0
            && policy["original_per_arm_timeout_seconds"] == frozen["timeout_seconds"],
        "OWNED_COST_ARM_TIMEOUT",
    )?;
    let command = json!([
        policy["unshare_executable"],
        "-Urn",
        "--",
        policy["python_executable"],
        "-I",
        "-B",
        "-c",
        BOOTSTRAP,
        format!("{cwd}/runtime"),
        format!("{cwd}/PAIRED_INPUT.json"),
        hex::encode(terms.input),
        policy["materials"],
        format!("{cwd}/evaluation")
    ]);
    need(
        policy["command"] == command
            && policy["request_path"] == format!("{cwd}/PAIRED_INPUT.json")
            && policy["payload_interpreter_binding"]
                == "invocation path and ELF revalidated; secondary exec is not descriptor-bound",
        "OWNED_COST_COMMAND",
    )?;
    let command_pin = sha(member(policy_raw, "command")?);
    let (reservation_raw, reservation) = inputs.json("RESERVATION.json", MAX_JSON)?;
    need(
        reservation["terms"] == serde_json::to_value(terms).map_err(|_| "OWNED_COST_TERMS")?
            && reservation["request"] == hex::encode(terms.request)
            && reservation["task"] == hex::encode(binding.task)
            && reservation["claim"] == hex::encode(binding.claim)
            && reservation["operation"] == hex::encode(binding.operation)
            && uint(&reservation["reserved_units"])? == terms.budget,
        "OWNED_COST_RESERVATION",
    )?;
    let contract = json!({
        "admission_sha256": hex::encode(terms.request), "reservation_sha256": sha(&reservation_raw),
        "native_terms_sha256": sha(member(&reservation_raw, "terms")?),
        "task":hex::encode(binding.task), "claim":hex::encode(binding.claim),
        "operation":hex::encode(binding.operation), "candidate_sha256":hex::encode(terms.model),
        "paired_request_sha256":hex::encode(terms.input), "source_listing_sha256":hex::encode(terms.evaluation_protocol),
        "freeze_file_sha256":admission["freeze_file_sha256"], "request_file_sha256":admission["request_file_sha256"],
        "cpu_limit_ns":cpu_cap, "evaluated_examples":examples, "reserved_units":terms.budget });
    let (cost_raw, cost) = inputs.json("COST.json", 64 * 1024)?;
    let cost_fields = if cost_schema.contains("-circuit-") {
        "schema cpu_ns wall_ns cpu_scope evaluated_examples evaluation_attempt_sha256 cost_completeness_verified circuit_work"
    } else {
        "schema cpu_ns wall_ns cpu_scope evaluated_examples evaluation_attempt_sha256 cost_completeness_verified"
    };
    fields(&cost, cost_fields)?;
    need(
        cost["schema"] == cost_schema
            && cost["cpu_scope"] == CPU_SCOPE
            && cost["cost_completeness_verified"] == false
            && uint(&cost["evaluated_examples"])? == examples,
        "OWNED_COST_COST_SCHEMA",
    )?;
    let cpu_ns = bounded(&cost["cpu_ns"], 1, cpu_cap)?;
    let wall_ns = bounded(&cost["wall_ns"], 1, wall_cap - 1)?;
    let (funded_intent_raw, funded_intent) = inputs.json("EVALUATION_STARTED.json", MAX_JSON)?;
    fields(&funded_intent, &format!("schema contract policy_sha256 measurement_profile measurement_profile_sha256 {FUNDED_FALSE}"))?;
    false_fields(&funded_intent, FUNDED_FALSE)?;
    need(
        funded_intent["schema"] == "trnm-funded-paired-owned-intent-v2"
            && funded_intent["contract"] == contract
            && funded_intent["policy_sha256"] == admission["owned_execution_policy_sha256"],
        "OWNED_COST_FUNDED_INTENT",
    )?;
    let expected_env =
        json!({"PATH":"/usr/bin:/bin","LANG":"C","LC_ALL":"C","PYTHONDONTWRITEBYTECODE":"1"});
    let profile = json!({
        "schema":"trnm-development-owned-evaluation-profile-v3","scope":"local-operator-execution-only",
        "request_sha256":hex::encode(terms.request),"wall_limit_ns":wall_cap,"cleanup_grace_ms":cleanup,
        "max_processes":max_processes,"max_log_bytes":max_log,"command_sha256":command_pin,"cwd":cwd,"environment":{},
        "executable_sha256":policy["executable_sha256"],"supervisor_executable_sha256":policy["supervisor_executable_sha256"],
        "collector_source_sha256":policy["source_sha256"]["w1_owned_process_collector_v1.py"],
        "measurement_source_sha256":policy["source_sha256"]["dev_owned_evaluation.py"],
        "caller_wait4_abi":policy["caller_wait4_abi"],
        "caller_wait4_source_sha256":policy["source_sha256"]["dev_owned_wait4_timeval.py"],
        "supervisor_environment":expected_env,"supervisor_isolation_flags":["-I","-S","-B"]});
    let profile_pin = sha(member(&funded_intent_raw, "measurement_profile")?);
    need(
        funded_intent["measurement_profile"] == profile
            && funded_intent["measurement_profile_sha256"] == profile_pin,
        "OWNED_COST_PROFILE",
    )?;
    let (attempt_raw, attempt) = inputs.json("EVALUATION_ATTEMPT.json", MAX_JSON)?;
    fields(&attempt, &format!("schema intent_sha256 contract measurement_profile_sha256 measurement_result_sha256 status error_type cpu_ns wall_ns cpu_scope live_handoff_observed collector_wait_domain_reaped original_cpu_cap_satisfied input_and_source_stable {FUNDED_FALSE}"))?;
    false_fields(&attempt, FUNDED_FALSE)?;
    need(
        cost["evaluation_attempt_sha256"] == sha(&attempt_raw)
            && attempt["schema"] == "trnm-funded-paired-owned-attempt-v2"
            && attempt["intent_sha256"] == sha(&funded_intent_raw)
            && attempt["contract"] == contract
            && attempt["measurement_profile_sha256"] == profile_pin
            && attempt["status"] == "COMPLETED"
            && attempt["error_type"].is_null()
            && attempt["cpu_scope"] == CPU_SCOPE,
        "OWNED_COST_ATTEMPT",
    )?;
    for name in [
        "live_handoff_observed",
        "collector_wait_domain_reaped",
        "original_cpu_cap_satisfied",
        "input_and_source_stable",
    ] {
        need(attempt[name] == true, "OWNED_COST_TERMINAL")?;
    }
    need(
        uint(&attempt["cpu_ns"])? == cpu_ns && uint(&attempt["wall_ns"])? == wall_ns,
        "OWNED_COST_COUNTERS",
    )?;
    let (operator_raw, operator) =
        inputs.json("owned-evaluation/OPERATOR_INTENT.json", MAX_JSON)?;
    fields(&operator, &format!("schema scope profile profile_sha256 command started_monotonic_ns deadline_monotonic_ns boot_id owner_identity {OWNED_FALSE}"))?;
    false_fields(&operator, OWNED_FALSE)?;
    need(
        operator["schema"] == "trnm-development-owned-evaluation-intent-v3"
            && operator["scope"] == "local-operator-execution-only"
            && operator["profile"] == profile
            && operator["profile_sha256"] == profile_pin
            && operator["command"] == command,
        "OWNED_COST_OPERATOR",
    )?;
    let boot = string(&operator["boot_id"])?;
    let owner = birth(&operator["owner_identity"], boot)?;
    need(
        owner.0 == u64::from(evaluator_pid)
            && uint(&operator["owner_identity"]["parent"])? == u64::from(std::process::id()),
        "OWNED_COST_ACTUAL_CALLER_PID",
    )?;
    let started = bounded(&operator["started_monotonic_ns"], 1, i64::MAX as u64)?;
    let deadline = started.checked_add(wall_cap).ok_or("OWNED_COST_CLOCK")?;
    need(
        uint(&operator["deadline_monotonic_ns"])? == deadline,
        "OWNED_COST_CLOCK",
    )?;
    let (measurement_raw, measurement) =
        inputs.json("owned-evaluation/MEASUREMENT_RESULT.json", MAX_JSON)?;
    fields(&measurement, &format!("schema scope status profile_sha256 operator_intent_sha256 collector_returncode collector_pid collector_identity caller_completed_monotonic_ns error_type cpu_ns wall_ns cpu_scope collector_wait_domain_reaped collector_command_success collector_result_sha256 gpu_ns result_is_pre_handoff_snapshot caller_wait4 {OWNED_FALSE}"))?;
    false_fields(&measurement, OWNED_FALSE)?;
    let completed = uint(&measurement["caller_completed_monotonic_ns"])?;
    need(
        attempt["measurement_result_sha256"] == sha(&measurement_raw)
            && measurement["schema"] == "trnm-development-owned-evaluation-result-v3"
            && measurement["scope"] == "local-operator-execution-only"
            && measurement["status"] == "COMPLETED"
            && measurement["profile_sha256"] == profile_pin
            && measurement["operator_intent_sha256"] == sha(&operator_raw)
            && measurement["collector_returncode"] == 0
            && measurement["error_type"].is_null()
            && measurement["gpu_ns"].is_null()
            && measurement["result_is_pre_handoff_snapshot"] == true
            && measurement["collector_wait_domain_reaped"] == true
            && measurement["collector_command_success"] == true
            && measurement["cpu_scope"] == CPU_SCOPE,
        "OWNED_COST_MEASUREMENT",
    )?;
    need(
        uint(&measurement["cpu_ns"])? == cpu_ns && uint(&measurement["wall_ns"])? == wall_ns,
        "OWNED_COST_COUNTERS",
    )?;
    need(
        completed >= started && completed < deadline && completed - started == wall_ns,
        "OWNED_COST_CLOCK",
    )?;
    need(
        !job.join("owned-evaluation/LATE_HANDOFF.json").exists(),
        "OWNED_COST_LATE_HANDOFF",
    )?;
    let collector_birth = birth(&measurement["collector_identity"], boot)?;
    need(
        uint(&measurement["collector_pid"])? == collector_birth.0
            && uint(&measurement["collector_identity"]["parent"])? == owner.0,
        "OWNED_COST_COLLECTOR_IDENTITY",
    )?;
    let raw_cpu_ns = completed_raw_wait4_cpu(
        &measurement["caller_wait4"],
        &policy["caller_wait4_abi"],
        collector_birth.0,
        started,
        completed,
    )?;
    need(raw_cpu_ns == cpu_ns, "OWNED_COST_RAW_TIMEVAL_CPU")?;
    let raw_wait4_pin = sha(member(&measurement_raw, "caller_wait4")?);
    let (collector_raw, collector) =
        inputs.json("owned-evaluation/collector/result.json", MAX_JSON)?;
    let (collector_intent_raw, collector_intent) =
        inputs.json("owned-evaluation/collector/intent.json", MAX_JSON)?;
    fields(&collector, "all_historical_descendant_identities_enumerated can_authorize_payment cancellation cause cgroup_after cgroup_before collector_identity collector_wait_domain_reaped command_success_before_handoff completed_monotonic_ns error events final_echild gpu_ns historical_process_tree_reaping_established intent limitations may_dispatch_again original_boot_id original_deadline_monotonic_ns owner_identity process_discovery_mode process_observations records_truncated resource_billing_complete resource_scope result_is_pre_handoff_snapshot root_exec_released root_identity root_returncode schema scope streams wait4_records wrapper_returncode")?;
    fields(&collector_intent, "can_authorize_payment cgroup_before cleanup_grace_seconds collector_identity command cwd environment executable_sha256 executable_stat gpu_ns initial_wait_domain_empty max_log_bytes_per_stream max_process_records original_boot_id original_deadline_monotonic_ns owner_identity process_discovery_mode schema started_monotonic_ns subreaper_readback")?;
    need(collector["scope"] == "only children owned/adopted by this surviving single-threaded subreaper in this invocation"
        && collector["resource_scope"] == "wait4 records include descendants reaped by each waited child; shared cgroup counters are separate and must not be added"
        && collector["process_discovery_mode"] == "task-children"
        && collector_intent["process_discovery_mode"] == "task-children",
        "OWNED_COST_COLLECTOR_SCOPE")?;
    for group in [&collector["cgroup_before"], &collector["cgroup_after"]] {
        if group.is_object() {
            need(
                group["billing_qualified"] == false,
                "OWNED_COST_CGROUP_AUTHORITY",
            )?;
        }
    }
    need(
        measurement["collector_result_sha256"] == sha(&collector_raw)
            && collector["schema"] == "TRNM-W1-OWNED-PROCESS-COLLECTOR1/result"
            && collector_intent["schema"] == "TRNM-W1-OWNED-PROCESS-COLLECTOR1/intent"
            && collector["intent"]["sha256"] == sha(&collector_intent_raw)
            && uint(&collector["intent"]["bytes"])? == collector_intent_raw.len() as u64,
        "OWNED_COST_COLLECTOR_PIN",
    )?;
    need(
        birth(&collector["collector_identity"], boot)? == collector_birth
            && birth(&collector_intent["collector_identity"], boot)? == collector_birth
            && birth(&collector["owner_identity"], boot)? == owner
            && birth(&collector_intent["owner_identity"], boot)? == owner,
        "OWNED_COST_COLLECTOR_IDENTITY",
    )?;
    let collector_started = uint(&collector_intent["started_monotonic_ns"])?;
    let collector_completed = uint(&collector["completed_monotonic_ns"])?;
    need(
        started <= collector_started
            && collector_started <= collector_completed
            && collector_completed <= completed
            && collector_completed < deadline
            && collector["original_boot_id"] == boot
            && collector_intent["original_boot_id"] == boot
            && uint(&collector["original_deadline_monotonic_ns"])? == deadline
            && uint(&collector_intent["original_deadline_monotonic_ns"])? == deadline,
        "OWNED_COST_COLLECTOR_CLOCK",
    )?;
    need(
        collector_intent["command"] == command
            && collector_intent["cwd"] == cwd
            && collector_intent["environment"] == expected_env
            && collector_intent["executable_sha256"] == policy["executable_sha256"]
            && uint(&collector_intent["max_process_records"])? == max_processes
            && uint(&collector_intent["max_log_bytes_per_stream"])? == max_log as u64
            && collector_intent["cleanup_grace_seconds"].as_f64() == Some(cleanup as f64 / 1000.0)
            && collector_intent["subreaper_readback"] == true
            && collector_intent["initial_wait_domain_empty"] == true,
        "OWNED_COST_COLLECTOR_POLICY",
    )?;
    false_fields(&collector, "can_authorize_payment may_dispatch_again resource_billing_complete historical_process_tree_reaping_established all_historical_descendant_identities_enumerated records_truncated")?;
    false_fields(&collector_intent, "can_authorize_payment")?;
    need(
        collector["root_returncode"] == 0
            && collector["wrapper_returncode"] == 0
            && collector["root_exec_released"] == true
            && collector["collector_wait_domain_reaped"] == true
            && collector["command_success_before_handoff"] == true
            && collector["result_is_pre_handoff_snapshot"] == true
            && collector["error"].is_null()
            && collector["cause"].is_null()
            && collector["cancellation"].is_null()
            && collector["gpu_ns"].is_null()
            && collector_intent["gpu_ns"].is_null(),
        "OWNED_COST_COLLECTOR_TERMINAL",
    )?;
    let root = birth(&collector["root_identity"], boot)?;
    need(
        uint(&collector["root_identity"]["parent"])? == collector_birth.0,
        "OWNED_COST_ROOT",
    )?;
    let rows = collector["wait4_records"]
        .as_array()
        .ok_or("OWNED_COST_WAIT_ROWS")?;
    need(
        !rows.is_empty() && rows.len() as u64 <= max_processes,
        "OWNED_COST_WAIT_ROWS",
    )?;
    let mut seen = BTreeSet::new();
    let mut root_rows = 0usize;
    let mut last_reaped = collector_started;
    for row in rows {
        fields(row, "identity_before_reap reaped_monotonic_ns returncode rusage wait4_status waitid_si_code waitid_si_status")?;
        let who = birth(&row["identity_before_reap"], boot)?;
        let at = uint(&row["reaped_monotonic_ns"])?;
        need(
            seen.insert(who)
                && uint(&row["identity_before_reap"]["parent"])? == collector_birth.0
                && matches!(
                    row["identity_before_reap"]["state"].as_str(),
                    Some("Z" | "X")
                )
                && at >= last_reaped
                && at <= collector_completed
                && row["returncode"] == 0
                && row["wait4_status"] == 0
                && row["waitid_si_code"] == 1
                && row["waitid_si_status"] == 0,
            "OWNED_COST_WAIT_ROWS",
        )?;
        last_reaped = at;
        if who == root {
            root_rows += 1;
        }
        fields(
            &row["rusage"],
            "max_single_process_rss_bytes system_seconds user_seconds",
        )?;
        uint(&row["rusage"]["max_single_process_rss_bytes"])?;
        for name in ["user_seconds", "system_seconds"] {
            let seconds = row["rusage"][name].as_f64().ok_or("OWNED_COST_RUSAGE")?;
            need(seconds.is_finite() && seconds >= 0.0, "OWNED_COST_RUSAGE")?;
        }
    }
    need(root_rows == 1, "OWNED_COST_ROOT_WAIT")?;
    let echild = &collector["final_echild"];
    fields(echild, "boot_id errno monotonic_ns syscall")?;
    let echild_at = uint(&echild["monotonic_ns"])?;
    need(
        echild["boot_id"] == boot
            && echild["errno"] == 10
            && echild["syscall"] == "wait4(-1, WNOHANG | __WALL)"
            && echild_at >= last_reaped
            && echild_at <= collector_completed,
        "OWNED_COST_ECHILD",
    )?;
    let events_raw = inputs.read("owned-evaluation/collector/events.jsonl", MAX_JSON, false)?;
    need(
        collector["events"]["sha256"] == sha(&events_raw)
            && uint(&collector["events"]["bytes"])? == events_raw.len() as u64,
        "OWNED_COST_EVENTS",
    )?;
    let mut events = Vec::new();
    for line in events_raw
        .split(|b| *b == b'\n')
        .filter(|line| !line.is_empty())
    {
        need(events.len() < 65_536, "OWNED_COST_EVENTS")?;
        events.push(parse(line)?);
    }
    need(
        uint(&collector["events"]["count"])? == events.len() as u64,
        "OWNED_COST_EVENTS",
    )?;
    let mut last_event = collector_started;
    for (i, event) in events.iter().enumerate() {
        fields(event, "kind monotonic_ns sequence value")?;
        let at = uint(&event["monotonic_ns"])?;
        need(
            uint(&event["sequence"])? == i as u64 && at >= last_event && at <= collector_completed,
            "OWNED_COST_EVENTS",
        )?;
        last_event = at;
    }
    let selected = |kind: &str| {
        events
            .iter()
            .filter(|v| v["kind"] == kind)
            .map(|v| v["value"].clone())
            .collect::<Vec<_>>()
    };
    need(
        selected("child-reaped") == *rows
            && selected("root-created") == vec![collector["root_identity"].clone()]
            && selected("wait-domain-empty") == vec![echild.clone()]
            && selected("root-exec-released").len() == 1,
        "OWNED_COST_EVENT_RELATION",
    )?;
    for stream in ["stdout", "stderr"] {
        let value = &collector["streams"][stream];
        fields(value, "eof seen_bytes sha256 stored_bytes truncated")?;
        let bytes = inputs.read(
            &format!("owned-evaluation/collector/{stream}.log"),
            max_log,
            true,
        )?;
        need(
            value["eof"] == true
                && value["truncated"] == false
                && uint(&value["seen_bytes"])? == bytes.len() as u64
                && uint(&value["stored_bytes"])? == bytes.len() as u64
                && value["sha256"] == sha(&bytes),
            "OWNED_COST_STREAM",
        )?;
    }
    let (_, delivery) = inputs.json("DELIVERY.json", MAX_JSON)?;
    need(
        delivery["schema"] == delivery_schema
            && delivery["request"] == hex::encode(terms.request)
            && delivery["task"] == hex::encode(binding.task)
            && delivery["model"] == hex::encode(terms.model)
            && delivery["paired_request"] == hex::encode(terms.input)
            && delivery["reservation_sha256"] == sha(&reservation_raw)
            && delivery["cost_sha256"] == sha(&cost_raw),
        "OWNED_COST_DELIVERY",
    )?;
    let result_raw = inputs.read("evaluation/RESULT.json", MAX_JSON, false)?;
    need(
        delivery["result_sha256"] == sha(&result_raw),
        "OWNED_COST_RESULT",
    )?;
    let result = parse(&result_raw)?;
    need(
        result["schema"] == "hepta.paired-cold.result.v1"
            && result["request_sha256"] == hex::encode(terms.input)
            && result["external_teacher_calls_by_runner"] == 0
            && result["circuit_loaded"] == cost_schema.contains("-circuit-"),
        "OWNED_COST_RESULT_IDENTITY",
    )?;
    need(
        result["model_family"] == expected_family,
        "OWNED_COST_RESULT_FAMILY",
    )?;
    false_fields(
        &result,
        "authenticated_users_established prospective_arrival_authenticated production_adoption settlement",
    )?;
    let cold = result["cold_receipts"]
        .as_array()
        .ok_or("OWNED_COST_COLD")?;
    need(
        cold.len() == 2
            && cold[0]["arm"] == "parent"
            && cold[1]["arm"] == "candidate"
            && cold[0]["model_digest"] == admission["parent"]
            && cold[1]["model_digest"] == hex::encode(terms.model)
            && bounded(&cold[0]["pid"], 1, i32::MAX as u64)?
                != bounded(&cold[1]["pid"], 1, i32::MAX as u64)?,
        "OWNED_COST_COLD",
    )?;
    let mut rows = 0u64;
    for receipt in cold {
        need(
            receipt["request_sha256"] == hex::encode(terms.input),
            "OWNED_COST_COLD",
        )?;
        rows = rows
            .checked_add(
                receipt["row_hashes"]
                    .as_array()
                    .ok_or("OWNED_COST_COLD")?
                    .len() as u64,
            )
            .ok_or("OWNED_COST_COLD")?;
    }
    need(rows == examples, "OWNED_COST_COLD")?;
    if cost_schema.contains("-circuit-") {
        need(
            cost["circuit_work"] == result["measured_circuit_work"],
            "OWNED_COST_CIRCUIT_WORK",
        )?;
    }
    let receipt = json!({
        "schema":RECEIPT,"contract":contract,"cost_sha256":sha(&cost_raw),"profile_sha256":profile_pin,
        "collector_result_sha256":sha(&collector_raw),"cpu_ns":cpu_ns,"wall_ns":wall_ns,
        "cpu_limit_ns":cpu_cap,"wall_limit_ns":wall_cap,"evaluated_examples":examples,
        "validated_input_bytes":inputs.total,"validated_input_sha256":inputs.pins,
        "native_binding_and_owned_statements_checked":true,
        "public_consensus_rule_enforced":false,"guard_receipt_embedded_in_native_ledger":false,
        "raw_caller_wait4_timeval_available":true,"charged_cpu_independently_reconstructed":true,
        "cpu_math_reconstructed_from_supplied_wait4_bytes":true,"raw_wait4_provenance_authenticated":false,
        "caller_wait4_record_sha256":raw_wait4_pin,
        "cpu_math_scope":"exact integer relation to supplied single caller wait4 rusage bytes",
        "execution_authenticated":false,"payment_signatures_verified_by_this_reader":false,
        "dependency_runtime_closure_verified":false,"payload_site_startup_authenticated":false,
        "physical_costs_verified":false,"cost_completeness_verified":false,
        "actual_consumer_use_verified":false,"learning_reward_authorized":false,
        "consensus_credit_authorized":false,"production_activation":false});
    Ok(Verified {
        cpu_ns: raw_cpu_ns,
        receipt,
    })
}

#[test]
fn strict_json_and_integer_control_refuse_ambiguous_costs() {
    for raw in [
        br#"{"x":1,"x":2}"#.as_slice(),
        br#"{"a":{"x":1,"x":2}}"#,
        br#"{"x":NaN}"#,
        br#"{"x":1e999}"#,
    ] {
        assert!(
            parse(raw).is_err(),
            "accepted {:?}",
            String::from_utf8_lossy(raw)
        );
    }
    for value in [json!(true), json!(-1), json!(1.0), json!("1")] {
        assert!(uint(&value).is_err());
    }
    assert_eq!(uint(&json!(u64::MAX)).unwrap(), u64::MAX);
}

#[test]
fn strict_numeric_tokens_keep_their_types_with_unified_features() {
    for raw in [b"1.0".as_slice(), b"1e0", b"-0", b"0.0", b"-0.0"] {
        let value = parse(raw).unwrap();
        assert!(value.is_number(), "numeric token became an object: {raw:?}");
        assert!(
            uint(&value).is_err(),
            "non-unsigned token became a cost: {raw:?}"
        );
    }
    for (raw, expected) in [(b"0".as_slice(), 0), (b"18446744073709551615", u64::MAX)] {
        assert_eq!(uint(&parse(raw).unwrap()).unwrap(), expected);
    }
    for raw in [
        b"18446744073709551616".as_slice(),
        b"-1",
        b"-9223372036854775809",
    ] {
        assert!(
            uint(&parse(raw).unwrap()).is_err(),
            "out-of-range cost: {raw:?}"
        );
    }
    assert_eq!(parse(b"1e-07").unwrap().as_f64(), Some(1e-7));
}

#[test]
fn strict_numeric_private_objects_and_strings_cannot_impersonate_costs() {
    for raw in [
        br#"{"$serde_json::private::Number":"1"}"#.as_slice(),
        br#"{"$serde_json::private::Number":"1e999"}"#,
        br#"{"$serde_json::private::Number":"1","ordinary":2}"#,
    ] {
        let value = parse(raw).unwrap();
        assert!(value.is_object());
        assert!(uint(&value).is_err());
    }
    let value = parse(br#"{"quoted":"1e999","array":["-Infinity",1.25]}"#).unwrap();
    assert_eq!(value["quoted"].as_str(), Some("1e999"));
    assert_eq!(value["array"][0].as_str(), Some("-Infinity"));
    assert_eq!(value["array"][1].as_f64(), Some(1.25));
    assert!(uint(&value["quoted"]).is_err());
}

#[test]
fn strict_numeric_overflow_and_framing_are_refused_at_every_depth() {
    for raw in [
        b"1e999".as_slice(),
        b"-1e999",
        b"[0,{\"x\":1e999}]",
        br#"{"x":1,"\u0078":2}"#,
        br#"{"a":[{"x":1,"x":2}]}"#,
        b"[1,]",
        b"{\"x\":1,}",
        b"{\"x\":1]",
        b"01",
        b"-",
        b"true false",
        b"1true",
        b"1.2.3",
        b"\x0b0",
        b"0\x0c",
        br#""\ud800""#,
        b"\"\xff\"",
    ] {
        assert!(parse(raw).is_err(), "accepted malformed JSON: {raw:?}");
    }
    assert!(parse("9".repeat(400).as_bytes()).is_err());
}

#[test]
fn strict_json_retains_original_container_and_input_bounds() {
    let array = |count| format!("[{}]", vec!["0"; count].join(","));
    assert_eq!(
        parse(array(65_536).as_bytes())
            .unwrap()
            .as_array()
            .unwrap()
            .len(),
        65_536
    );
    assert!(parse(array(65_537).as_bytes()).is_err());
    let object = |count| {
        format!(
            "{{{}}}",
            (0..count)
                .map(|i| format!("\"k{i}\":0"))
                .collect::<Vec<_>>()
                .join(",")
        )
    };
    assert_eq!(
        parse(object(8192).as_bytes())
            .unwrap()
            .as_object()
            .unwrap()
            .len(),
        8192
    );
    assert!(parse(object(8193).as_bytes()).is_err());
    let nested = |count| format!("{}0{}", "[".repeat(count), "]".repeat(count));
    assert!(parse(nested(127).as_bytes()).is_ok());
    assert!(parse(nested(128).as_bytes()).is_err());
    // File limits belong to Inputs::read: FROZEN and PAIRED_INPUT retain their
    // original 16 MiB allowance, while ordinary COST JSON remains at 4 MiB.
    let root = tempfile::tempdir().unwrap();
    let bytes = format!("{}0", " ".repeat(MAX_JSON));
    fs::write(root.path().join("FROZEN.json"), bytes).unwrap();
    let mut inputs = Inputs {
        root: root.path().to_owned(),
        total: 0,
        pins: BTreeMap::new(),
    };
    assert_eq!(
        inputs.read("FROZEN.json", MAX_JSON, false).unwrap_err(),
        "OWNED_COST_FILE_LIMIT"
    );
    let raw = inputs.read("FROZEN.json", 16 * 1024 * 1024, false).unwrap();
    assert_eq!(parse(&raw).unwrap(), json!(0));
}
#[test]
fn raw_policy_member_keeps_original_float_and_escaped_string_bytes() {
    let raw = br#"{"first":{"quoted":"\"}"},"policy":{"t":1e-07,"x":[1,{"k":"v"}]},"z":0}"#;
    parse(raw).unwrap();
    assert_eq!(
        member(raw, "policy").unwrap(),
        br#"{"t":1e-07,"x":[1,{"k":"v"}]}"#
    );
    assert!(member(raw, "missing").is_err());
}
#[test]
fn active_cost_guard_has_no_historical_namespace_fallback() {
    for schema in [
        "trnm-isolated-circuit-evaluation-request-v1",
        "trnm-isolated-circuit-evaluation-request-v2",
        "trnm-isolated-plain-paired-evaluation-request-v2",
        "trnm-isolated-bound-paired-evaluation-request-v4",
        "trnm-isolated-bound-paired-evaluation-request-v5",
        "trnm-isolated-bound-paired-evaluation-request-v2",
        "trnm-isolated-historical-evaluation-request-v1",
        "unknown",
    ] {
        assert!(schemas(&json!({"schema":schema})).is_err());
    }
    // Each still-active request family selects exactly its own delivery and
    // cost namespaces; no old bound-paired namespace can be aliased into these.
    for (request, delivery, cost) in [
        (
            "trnm-isolated-circuit-evaluation-request-v3",
            "trnm-isolated-circuit-evaluation-delivery-v3",
            "trnm-isolated-circuit-evaluation-cost-v5",
        ),
        (
            "trnm-isolated-plain-paired-evaluation-request-v3",
            "trnm-isolated-plain-paired-evaluation-delivery-v3",
            "trnm-isolated-plain-paired-evaluation-cost-v5",
        ),
        (
            "trnm-isolated-bound-paired-evaluation-request-v6",
            "trnm-isolated-bound-paired-evaluation-delivery-v6",
            "trnm-isolated-plain-paired-evaluation-cost-v5",
        ),
        (
            "trnm-isolated-bound-paired-evaluation-request-v7",
            "trnm-isolated-bound-paired-evaluation-delivery-v7",
            "trnm-isolated-plain-paired-evaluation-cost-v5",
        ),
    ] {
        assert_eq!(
            schemas(&json!({"schema":request})).unwrap(),
            (delivery, cost)
        );
    }
}

#[test]
fn raw_timeval_integer_math_refuses_malformed_and_coordinated_counters() {
    let abi = json!({"schema":"trnm-linux-glibc-lp64-rusage-v1","system":"linux",
        "machine":"x86_64","byteorder":"little","glibc_version":"2.35","layout":raw_wait4_layout()});
    let record = |values: [i64; 4]| {
        let mut wire = vec![0_u8; 144];
        for (index, number) in values.iter().enumerate() {
            wire[index * 8..index * 8 + 8].copy_from_slice(&number.to_le_bytes());
        }
        json!({"schema":"trnm-owned-caller-wait4-timeval-v1","abi":abi.clone(),
            "requested_pid":123,"returned_pid":123,"options":1,"status":0,
            "observed_monotonic_ns":15,"rusage_wire_hex":hex::encode(wire),
            "user":{"seconds":values[0],"microseconds":values[1]},
            "system":{"seconds":values[2],"microseconds":values[3]}})
    };
    let good = record([2, 3, 1, 4]);
    assert_eq!(
        completed_raw_wait4_cpu(&good, &abi, 123, 10, 20).unwrap(),
        3_000_007_000
    );
    assert_eq!(
        completed_raw_wait4_cpu(&record([0, 0, 0, 0]), &abi, 123, 10, 20).unwrap(),
        0
    );
    for (field, replacement) in [
        ("seconds", json!(true)),
        ("seconds", json!(2.0)),
        ("seconds", json!(-1)),
        ("microseconds", json!(1_000_000)),
        ("microseconds", json!("3")),
    ] {
        let mut bad = good.clone();
        bad["user"][field] = replacement;
        assert!(completed_raw_wait4_cpu(&bad, &abi, 123, 10, 20).is_err());
    }
    for (field, replacement) in [
        ("returned_pid", json!(124)),
        ("options", json!(0)),
        ("status", json!(1)),
        ("observed_monotonic_ns", json!(21)),
        ("rusage_wire_hex", json!("00")),
    ] {
        let mut bad = good.clone();
        bad[field] = replacement;
        assert!(completed_raw_wait4_cpu(&bad, &abi, 123, 10, 20).is_err());
    }
    let mut changed_number = good.clone();
    changed_number["user"]["microseconds"] = json!(4);
    assert!(completed_raw_wait4_cpu(&changed_number, &abi, 123, 10, 20).is_err());
    let mut changed_wire = good.clone();
    changed_wire["rusage_wire_hex"] = record([2, 4, 1, 4])["rusage_wire_hex"].clone();
    assert!(completed_raw_wait4_cpu(&changed_wire, &abi, 123, 10, 20).is_err());
    for values in [
        [i64::MAX, 0, 0, 0],
        [18_446_744_073, 0, 1, 0],
        [0, 1_000_000, 0, 0],
        [-1, 0, 0, 0],
    ] {
        assert!(completed_raw_wait4_cpu(&record(values), &abi, 123, 10, 20).is_err());
    }
    let mut wrong_abi = abi.clone();
    wrong_abi["layout"]["c_long_bytes"] = json!(4);
    assert!(completed_raw_wait4_cpu(&good, &wrong_abi, 123, 10, 20).is_err());
    let mut wrong_nested = good.clone();
    wrong_nested["abi"]["layout"]["timeval_offsets"]["tv_usec"] = json!(8.0);
    assert!(completed_raw_wait4_cpu(&wrong_nested, &abi, 123, 10, 20).is_err());
    // Coordinated high-level statements cannot alter the original supplied raw sum.
    let forged_all_counters = 3_000_008_000_u64;
    assert_ne!(
        completed_raw_wait4_cpu(&good, &abi, 123, 10, 20).unwrap(),
        forged_all_counters
    );
}
