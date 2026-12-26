//! Concrete local owner for the compiled native implementation and real collector.
//!
//! Bootstrap approves this running whole ELF, fixed embedded adapter/bridge and
//! current Python image. No caller selects an ELF, command, return code or
//! prediction archive. Same-UID administrator, kernel and dynamic library trust
//! remain explicit; the mutable kernel JSON is not remote attestation.
use super::{
    ActionContract, AdmittedPanelIdentity, PairIdentity, Panel, PanelPrediction, PredictionRow,
};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    fs::{self, File, OpenOptions},
    io::{Read, Write},
    os::{
        fd::AsRawFd,
        unix::fs::{DirBuilderExt, MetadataExt, OpenOptionsExt},
    },
    path::{Path, PathBuf},
    process::{Child, ChildStderr, ChildStdin, ChildStdout, Command, ExitStatus, Stdio},
    sync::Mutex,
    time::{Duration, Instant},
};
use trnm_pon_node::Result;
type Hash = [u8; 32];
const ADAPTER: &str = include_str!(concat!(
    env!("CARGO_MANIFEST_DIR"),
    "/../../../scripts/dev_hepta_head_owned.py"
));
const ADAPTER_PATH: &str = concat!(
    env!("CARGO_MANIFEST_DIR"),
    "/../../../scripts/dev_hepta_head_owned.py"
);
const BRIDGE: &str = include_str!("hepta_head_process_bridge.py");
const READY: &[u8] = b"TRNM_HEAD_OWNER_READY_V1\n";
const MAX_FRAME: usize = 2_097_152;
static UNREAPED: Mutex<Vec<Child>> = Mutex::new(Vec::new());

fn ensure(ok: bool, code: &'static str) -> Result<()> {
    if ok {
        Ok(())
    } else {
        Err(code.into())
    }
}
fn sha(raw: &[u8]) -> Hash {
    Sha256::digest(raw).into()
}
fn hex_pin(raw: &str) -> Result<Hash> {
    let value = trnm_pon_node::digest(raw)?;
    ensure(
        value != [0; 32] && hex::encode(value) == raw,
        "HEAD_LIVE_PIN",
    )?;
    Ok(value)
}
fn canonical<T: Serialize>(value: &T) -> Result<Vec<u8>> {
    // Map ordering matches the original Python owner's canonical JSON.
    Ok(serde_json::to_vec(&serde_json::to_value(value)?)?)
}
fn sync(path: &Path) -> Result<()> {
    File::open(path)?.sync_all()?;
    Ok(())
}
fn write_new(path: &Path, raw: &[u8]) -> Result<()> {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW)
        .open(path)?;
    file.write_all(raw)?;
    file.sync_all()?;
    sync(path.parent().ok_or("HEAD_LIVE_PATH")?)
}
fn private_directory(path: &Path, create: bool) -> Result<()> {
    ensure(
        path.is_absolute()
            && fs::canonicalize(path.parent().ok_or("HEAD_LIVE_PATH")?)?
                == path.parent().ok_or("HEAD_LIVE_PATH")?,
        "HEAD_LIVE_PATH",
    )?;
    if create {
        fs::DirBuilder::new().mode(0o700).create(path)?;
        sync(path.parent().unwrap())?;
    }
    let m = fs::symlink_metadata(path)?;
    ensure(
        m.is_dir() && !m.file_type().is_symlink() && m.mode() & 0o077 == 0,
        "HEAD_LIVE_PRIVATE_ROOT",
    )
}
fn read_stable(path: &Path, maximum: usize, kernel_exe: bool) -> Result<(Vec<u8>, fs::Metadata)> {
    let mut options = OpenOptions::new();
    options.read(true).custom_flags(
        libc::O_CLOEXEC | libc::O_NONBLOCK | if kernel_exe { 0 } else { libc::O_NOFOLLOW },
    );
    let mut file = options.open(path)?;
    let before = file.metadata()?;
    ensure(
        before.is_file() && before.len() > 0 && before.len() <= maximum as u64,
        "HEAD_LIVE_FILE_BOUND",
    )?;
    if !kernel_exe {
        ensure(before.nlink() == 1, "HEAD_LIVE_FILE_ALIAS")?;
    }
    let mut raw = Vec::new();
    std::io::Read::by_ref(&mut file)
        .take(maximum as u64 + 1)
        .read_to_end(&mut raw)?;
    let after = file.metadata()?;
    let id = |m: &fs::Metadata| {
        (
            m.dev(),
            m.ino(),
            m.len(),
            m.mtime(),
            m.mtime_nsec(),
            m.ctime(),
            m.ctime_nsec(),
        )
    };
    ensure(
        id(&before) == id(&after) && raw.len() as u64 == before.len(),
        "HEAD_LIVE_FILE_CHANGED",
    )?;
    Ok((raw, after))
}
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
struct Image {
    path: PathBuf,
    sha256: Hash,
    bytes: u64,
}
fn image(path: &Path) -> Result<(Image, fs::Metadata)> {
    ensure(fs::canonicalize(path)? == path, "HEAD_LIVE_IMAGE_PATH")?;
    let (raw, m) = read_stable(path, 512 * 1024 * 1024, false)?;
    ensure(
        raw.starts_with(b"\x7fELF") && m.mode() & 0o111 != 0 && m.mode() & 0o6000 == 0,
        "HEAD_LIVE_IMAGE",
    )?;
    Ok((
        Image {
            path: path.to_owned(),
            sha256: sha(&raw),
            bytes: raw.len() as u64,
        },
        m,
    ))
}
fn current_image() -> Result<Image> {
    let path = std::env::current_exe()?;
    let (disk, dm) = image(&path)?;
    let (running, rm) = read_stable(Path::new("/proc/self/exe"), 512 * 1024 * 1024, true)?;
    ensure(
        dm.dev() == rm.dev() && dm.ino() == rm.ino() && sha(&running) == disk.sha256,
        "HEAD_LIVE_RUNNING_IMAGE",
    )?;
    Ok(disk)
}
fn program() -> Result<String> {
    let path = fs::canonicalize(ADAPTER_PATH)?;
    Ok(format!(
        "ADAPTER_SOURCE={}\nADAPTER_PATH={}\n{}",
        serde_json::to_string(ADAPTER)?,
        serde_json::to_string(&path)?,
        BRIDGE
    ))
}
/// A local seconds/wall envelope, not the signed nanosecond task-tree budget.
#[derive(Clone, Copy, Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct ProcessLimits {
    cpu_seconds: u64,
    wall_ns: u64,
}
impl ProcessLimits {
    pub fn new(cpu_seconds: u64, wall_ns: u64) -> Result<Self> {
        ensure(
            (1..=30).contains(&cpu_seconds) && (1_000_000_000..=120_000_000_000).contains(&wall_ns),
            "HEAD_LIVE_LIMITS",
        )?;
        Ok(Self {
            cpu_seconds,
            wall_ns,
        })
    }
    fn check(&self) -> Result<()> {
        Self::new(self.cpu_seconds, self.wall_ns).map(|_| ())
    }
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Configuration {
    schema: String,
    owner_id: Hash,
    target_id: Hash,
    root: PathBuf,
    native: Image,
    python: Image,
    adapter_sha256: Hash,
    bridge_sha256: Hash,
    limits: ProcessLimits,
}
/// Kept inside the target path; no public executable-selection constructor.
pub(crate) struct FixedProcessOwner {
    root: PathBuf,
    configuration: Configuration,
}
impl FixedProcessOwner {
    pub(crate) fn create(root: &Path, target_id: Hash, limits: ProcessLimits) -> Result<Self> {
        ensure(
            cfg!(target_os = "linux") && target_id != [0; 32],
            "HEAD_LIVE_PLATFORM_TARGET",
        )?;
        limits.check()?;
        let native = current_image()?;
        let python = image(&fs::canonicalize("/usr/bin/python3")?)?.0;
        let mut owner_id = [0; 32];
        getrandom::getrandom(&mut owner_id).map_err(|_| "HEAD_LIVE_RANDOM")?;
        let configuration = Configuration {
            schema: "trnm-hepta-head-fixed-process-owner-v1".into(),
            owner_id,
            target_id,
            root: root.to_owned(),
            native,
            python,
            adapter_sha256: sha(ADAPTER.as_bytes()),
            bridge_sha256: sha(program()?.as_bytes()),
            limits,
        };
        private_directory(root, true)?;
        private_directory(&root.join("attempts"), true)?;
        write_new(&root.join("OWNER.json"), &canonical(&configuration)?)?;
        let result = Self {
            root: root.to_owned(),
            configuration,
        };
        result.verify(target_id)?;
        Ok(result)
    }
    pub(crate) fn open(root: &Path, target_id: Hash) -> Result<Self> {
        private_directory(root, false)?;
        private_directory(&root.join("attempts"), false)?;
        let (raw, _) = read_stable(&root.join("OWNER.json"), 65_536, false)?;
        let configuration: Configuration = serde_json::from_slice(&raw)?;
        ensure(
            canonical(&configuration)? == raw,
            "HEAD_LIVE_OWNER_CANONICAL",
        )?;
        let result = Self {
            root: root.to_owned(),
            configuration,
        };
        result.verify(target_id)?;
        Ok(result)
    }
    /// Exact installed policy data, not a permission or attestation.
    pub(crate) fn policy_digest(&self) -> Result<Hash> {
        Ok(sha(&canonical(&self.configuration)?))
    }
    fn verify(&self, target_id: Hash) -> Result<()> {
        let c = &self.configuration;
        ensure(
            c.schema == "trnm-hepta-head-fixed-process-owner-v1"
                && c.owner_id != [0; 32]
                && c.target_id == target_id
                && target_id != [0; 32]
                && c.root == self.root
                && c.native == current_image()?
                && c.python == image(&fs::canonicalize("/usr/bin/python3")?)?.0
                && c.adapter_sha256 == sha(ADAPTER.as_bytes())
                && c.bridge_sha256 == sha(program()?.as_bytes()),
            "HEAD_LIVE_OWNER_BINDING",
        )?;
        let (actual, _) = read_stable(&fs::canonicalize(ADAPTER_PATH)?, 1_048_576, false)?;
        ensure(actual == ADAPTER.as_bytes(), "HEAD_LIVE_ADAPTER_CHANGED")?;
        c.limits.check()
    }
    pub(crate) fn execute(
        self,
        operation: Hash,
        inputs: [&[u8]; 4],
        identity: AdmittedPanelIdentity,
    ) -> Result<LiveOwnedComputation> {
        let c = &self.configuration;
        self.verify(c.target_id)?;
        ensure(
            operation != [0; 32]
                && sha(inputs[0]) == identity.worker_request_sha256
                && sha(inputs[1]) == identity.pair.pair_contract_sha256
                && sha(inputs[2]) == identity.pair.parent_sha256
                && sha(inputs[3]) == identity.pair.candidate_sha256,
            "HEAD_LIVE_INPUT_BINDING",
        )?;
        let attempt = self.root.join("attempts").join(hex::encode(operation));
        private_directory(&attempt, true)?;
        let sources = attempt.join("sources");
        private_directory(&sources, true)?;
        let names = ["worker", "pair", "parent", "candidate"];
        let mut pins = serde_json::Map::new();
        for (name, raw) in names.iter().zip(inputs) {
            ensure(
                !raw.is_empty() && raw.len() <= 1_048_576,
                "HEAD_LIVE_INPUT_BOUND",
            )?;
            let path = sources.join(format!("{name}.json"));
            write_new(&path, raw)?;
            pins.insert(
                (*name).into(),
                serde_json::json!({"path":path,"sha256":hex::encode(sha(raw))}),
            );
        }
        let request = serde_json::json!({
            "schema":"trnm-hepta-head-owned-request-v1",
            "cpu_ceiling_seconds":c.limits.cpu_seconds,"wall_limit_ns":c.limits.wall_ns,
            "native_executable":{"path":c.native.path,"sha256":hex::encode(c.native.sha256)},
            "inputs":pins,
        });
        let request_sha256 = sha(&canonical(&request)?);
        let job = attempt.join("owned");
        let argv = vec![
            c.native
                .path
                .to_str()
                .ok_or("HEAD_LIVE_UTF8_PATH")?
                .to_owned(),
            c.limits.cpu_seconds.to_string(),
            job.join("inputs/worker.json")
                .to_str()
                .ok_or("HEAD_LIVE_UTF8_PATH")?
                .into(),
            hex::encode(identity.worker_request_sha256),
            job.join("inputs/pair.json")
                .to_str()
                .ok_or("HEAD_LIVE_UTF8_PATH")?
                .into(),
            job.join("inputs/parent.json")
                .to_str()
                .ok_or("HEAD_LIVE_UTF8_PATH")?
                .into(),
            job.join("inputs/candidate.json")
                .to_str()
                .ok_or("HEAD_LIVE_UTF8_PATH")?
                .into(),
        ];
        let mut nonce = [0; 32];
        getrandom::getrandom(&mut nonce).map_err(|_| "HEAD_LIVE_RANDOM")?;
        let binding = Binding {
            schema: "trnm-hepta-head-live-binding-v1".into(),
            target_id: hex::encode(c.target_id),
            owner_id: hex::encode(c.owner_id),
            operation: hex::encode(operation),
            nonce: hex::encode(nonce),
            request_sha256: hex::encode(request_sha256),
            native_sha256: hex::encode(c.native.sha256),
            python_sha256: hex::encode(c.python.sha256),
            bridge_sha256: hex::encode(c.bridge_sha256),
            native_argv_sha256: hex::encode(sha(&canonical(&argv)?)),
        };
        let envelope = serde_json::json!({"schema":"trnm-hepta-head-live-dispatch-v1",
            "binding":binding,"request":request,"job":job});
        let wire = canonical(&envelope)?;
        ensure(wire.len() <= 65_536, "HEAD_LIVE_ENVELOPE_BOUND")?;
        write_new(&attempt.join("DISPATCH.json"), &wire)?;
        let mut bridge = OwnedBridge::launch(&c.python.path, &program()?, &attempt)?;
        let actual_bridge_pid = bridge.pid();
        let exchanged = bridge.exchange(&wire, &c.python, c.limits.wall_ns);
        write_new(&attempt.join("bridge.stdout"), &bridge.stdout)?;
        write_new(&attempt.join("bridge.stderr"), &bridge.stderr)?;
        let frame_bytes = exchanged?;
        let frame: Frame = serde_json::from_slice(&frame_bytes)?;
        ensure(
            canonical(&frame)? == frame_bytes
                && frame.schema == "trnm-hepta-head-live-return-v1"
                && frame.binding == binding
                && frame.native_argv == argv,
            "HEAD_LIVE_RETURN_BINDING",
        )?;
        frame.observation.check()?;
        let profile_sha256 = hex_pin(&frame.profile_sha256)?;
        let command_sha256 = hex_pin(&frame.profile_command_sha256)?;
        let kernel_preexec_sha256 = frame
            .kernel_preexec_sha256
            .as_deref()
            .map(hex_pin)
            .transpose()?;
        let cost = ProcessObservation {
            schema: "trnm-hepta-head-live-owned-observation-v1",
            target_id: c.target_id,
            owner_id: c.owner_id,
            operation,
            nonce,
            request_sha256,
            native_elf_sha256: c.native.sha256,
            python_elf_sha256: c.python.sha256,
            adapter_sha256: c.adapter_sha256,
            bridge_sha256: c.bridge_sha256,
            native_argv_sha256: sha(&canonical(&argv)?),
            profile_sha256,
            command_sha256,
            kernel_preexec_sha256,
            bridge_process_id: actual_bridge_pid,
            cpu_ns: frame.observation.cpu_ns.ok_or("HEAD_LIVE_CPU_UNKNOWN")?,
            wall_ns: frame.observation.wall_ns,
            requested_process_cpu_seconds: c.limits.cpu_seconds,
            scope:
                "owned collector wait4 plus reaped descendants; excludes caller preparation and GPU",
        };
        let (prediction, refusal_sha256) = if frame.status == "COMPLETED_OUTPUT_SHAPE" {
            ensure(
                frame.observation.status == "COMPLETED"
                    && frame.observation.command_success
                    && frame.observation.caller_handoff_within_wall_cap
                    && frame.output_error.is_none(),
                "HEAD_LIVE_HANDOFF",
            )?;
            let raw = frame
                .native_output
                .as_deref()
                .ok_or("HEAD_LIVE_OUTPUT_MISSING")?
                .as_bytes();
            ensure(
                frame
                    .native_output_sha256
                    .as_deref()
                    .map(hex_pin)
                    .transpose()?
                    == Some(sha(raw)),
                "HEAD_LIVE_OUTPUT_PIN",
            )?;
            (
                Some(prediction_from_live_output(
                    identity,
                    raw,
                    c.limits.cpu_seconds,
                )?),
                None,
            )
        } else {
            ensure(
                matches!(
                    frame.status.as_str(),
                    "FAILED" | "OUTPUT_REFUSED" | "HANDOFF_REFUSED"
                ) && frame.native_output.is_none()
                    && frame.native_output_sha256.is_none(),
                "HEAD_LIVE_UNKNOWN_OUTCOME",
            )?;
            (None, Some(sha(&frame_bytes)))
        };
        write_new(&attempt.join("LIVE_OBSERVATION.json"), &canonical(&cost)?)?;
        Ok(LiveOwnedComputation {
            prediction,
            refusal_sha256,
            observation: cost,
        })
    }
}
#[derive(Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
struct Binding {
    schema: String,
    target_id: String,
    owner_id: String,
    operation: String,
    nonce: String,
    request_sha256: String,
    native_sha256: String,
    python_sha256: String,
    bridge_sha256: String,
    native_argv_sha256: String,
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct OwnedObservation {
    schema: String,
    status: String,
    scope: String,
    collector_wait_domain_reaped: bool,
    command_success: bool,
    caller_handoff_within_wall_cap: bool,
    cpu_ns: Option<u64>,
    wall_ns: u64,
    gpu_ns: Option<u64>,
    execution_authenticated: bool,
    funded_contract_bound: bool,
    cpu_budget_enforced: bool,
    cost_completeness_verified: bool,
    payment_authorized: bool,
    final_use_authorized: bool,
    production_activation: bool,
    may_dispatch_again: bool,
}
impl OwnedObservation {
    fn check(&self) -> Result<()> {
        ensure(
            self.schema == "trnm-development-owned-evaluation-result-v3/readback"
                && self.scope == "local-operator-execution-only"
                && matches!(self.status.as_str(), "COMPLETED" | "FAILED")
                && self.collector_wait_domain_reaped
                && self.cpu_ns.is_some()
                && self.gpu_ns.is_none()
                && self.wall_ns > 0
                && ![
                    self.execution_authenticated,
                    self.funded_contract_bound,
                    self.cpu_budget_enforced,
                    self.cost_completeness_verified,
                    self.payment_authorized,
                    self.final_use_authorized,
                    self.production_activation,
                    self.may_dispatch_again,
                ]
                .contains(&true),
            "HEAD_LIVE_OWNER_OBSERVATION",
        )
    }
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Frame {
    schema: String,
    binding: Binding,
    status: String,
    profile_sha256: String,
    profile_command_sha256: String,
    kernel_preexec_sha256: Option<String>,
    native_argv: Vec<String>,
    native_output: Option<String>,
    native_output_sha256: Option<String>,
    output_error: Option<String>,
    observation: OwnedObservation,
}
/// Observation only; no Deserialize, budget-completeness or permission flags.
#[derive(Debug, Serialize)]
pub struct ProcessObservation {
    schema: &'static str,
    target_id: Hash,
    owner_id: Hash,
    operation: Hash,
    nonce: Hash,
    request_sha256: Hash,
    native_elf_sha256: Hash,
    python_elf_sha256: Hash,
    adapter_sha256: Hash,
    bridge_sha256: Hash,
    native_argv_sha256: Hash,
    profile_sha256: Hash,
    command_sha256: Hash,
    kernel_preexec_sha256: Option<Hash>,
    bridge_process_id: u32,
    cpu_ns: u64,
    wall_ns: u64,
    requested_process_cpu_seconds: u64,
    scope: &'static str,
}
/// No Clone, Deserialize or historical constructor. Only execute can make one.
pub(crate) struct LiveOwnedComputation {
    prediction: Option<PanelPrediction>,
    refusal_sha256: Option<Hash>,
    observation: ProcessObservation,
}
impl LiveOwnedComputation {
    pub(crate) fn bytes(&self) -> Result<Option<Vec<u8>>> {
        self.prediction
            .as_ref()
            .map(serde_json::to_vec)
            .transpose()
            .map_err(Into::into)
    }
    pub(crate) fn refusal_sha256(&self) -> Option<Hash> {
        self.refusal_sha256
    }
    pub(crate) fn consume(self) -> (Option<PanelPrediction>, Option<Hash>, ProcessObservation) {
        (self.prediction, self.refusal_sha256, self.observation)
    }
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct WireRow {
    panel: Panel,
    request_id: String,
    input_digest: Hash,
    parent_action_id: Option<String>,
    candidate_action_id: Option<String>,
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct WirePrediction {
    profile: String,
    worker_request_sha256: Hash,
    pair: PairIdentity,
    action_rule: String,
    rows: Vec<WireRow>,
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct WireOutput {
    profile: String,
    process_id: u32,
    kernel_process_cpu_seconds: u64,
    process_cpu_before_input_ns: u64,
    prediction: WirePrediction,
}
fn prediction_from_live_output(
    identity: AdmittedPanelIdentity,
    raw: &[u8],
    seconds: u64,
) -> Result<PanelPrediction> {
    let contract = ActionContract::for_identity(identity.profile, identity.action_rule)?;
    ensure(
        !raw.is_empty() && raw.len() <= 1_048_576 && raw.last() == Some(&b'\n'),
        "HEAD_LIVE_NATIVE_BYTES",
    )?;
    let output: WireOutput = serde_json::from_slice(raw)?;
    ensure(
        serde_json::to_vec(&output)? == raw[..raw.len() - 1]
            && output.profile == "trnm-hepta-head-process-output-v1"
            && output.process_id > 0
            && (1..=seconds).contains(&output.kernel_process_cpu_seconds)
            && output.process_cpu_before_input_ns
                < output.kernel_process_cpu_seconds * 1_000_000_000,
        "HEAD_LIVE_NATIVE_CANONICAL",
    )?;
    let p = output.prediction;
    ensure(
        p.profile == contract.prediction_profile()
            && p.worker_request_sha256 == identity.worker_request_sha256
            && p.pair == identity.pair
            && p.action_rule == contract.rule()
            && p.rows.len() == identity.rows.len(),
        "HEAD_LIVE_NATIVE_IDENTITY",
    )?;
    let mut rows = Vec::with_capacity(p.rows.len());
    for (expected, observed) in identity.rows.iter().zip(p.rows) {
        ensure(
            expected.panel == observed.panel
                && expected.request_id == observed.request_id
                && expected.input_digest == observed.input_digest,
            "HEAD_LIVE_NATIVE_ROW",
        )?;
        for action in [&observed.parent_action_id, &observed.candidate_action_id] {
            ensure(
                action
                    .as_ref()
                    .is_none_or(|id| p.pair.candidate_ids.contains(id)),
                "HEAD_LIVE_NATIVE_ACTION",
            )?;
        }
        rows.push(PredictionRow {
            panel: observed.panel,
            request_id: observed.request_id,
            input_digest: observed.input_digest,
            parent_action_id: observed.parent_action_id,
            candidate_action_id: observed.candidate_action_id,
        });
    }
    Ok(PanelPrediction {
        profile: contract.prediction_profile(),
        worker_request_sha256: p.worker_request_sha256,
        pair: p.pair,
        action_rule: contract.rule(),
        rows,
    })
}
struct OwnedBridge {
    child: Option<Child>,
    input: Option<ChildStdin>,
    output: ChildStdout,
    error: ChildStderr,
    stdout: Vec<u8>,
    stderr: Vec<u8>,
    output_eof: bool,
    error_eof: bool,
}
fn nonblocking(fd: i32) -> Result<()> {
    // Owned anonymous pipe FDs; flags are changed before any exchange.
    let flags = unsafe { libc::fcntl(fd, libc::F_GETFL) };
    ensure(
        flags >= 0 && unsafe { libc::fcntl(fd, libc::F_SETFL, flags | libc::O_NONBLOCK) } >= 0,
        "HEAD_LIVE_PIPE_FLAGS",
    )
}
fn drain(
    stream: &mut impl Read,
    bytes: &mut Vec<u8>,
    maximum: usize,
    eof: &mut bool,
) -> Result<()> {
    loop {
        let mut block = [0u8; 4096];
        match stream.read(&mut block) {
            Ok(0) => {
                *eof = true;
                return Ok(());
            }
            Ok(n) => {
                ensure(bytes.len() + n <= maximum, "HEAD_LIVE_PIPE_BOUND")?;
                bytes.extend_from_slice(&block[..n]);
            }
            Err(e) if e.kind() == std::io::ErrorKind::WouldBlock => return Ok(()),
            Err(e) if e.kind() == std::io::ErrorKind::Interrupted => continue,
            Err(e) => return Err(e.into()),
        }
    }
}
impl OwnedBridge {
    fn launch(python: &Path, source: &str, cwd: &Path) -> Result<Self> {
        let mut child = Command::new(python)
            .args(["-I", "-S", "-B", "-c", source])
            .current_dir(cwd)
            .env_clear()
            .env("PATH", "/usr/bin:/bin")
            .env("LANG", "C")
            .env("LC_ALL", "C")
            .env("PYTHONDONTWRITEBYTECODE", "1")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()?;
        let input = child.stdin.take().ok_or("HEAD_LIVE_PIPE")?;
        let output = child.stdout.take().ok_or("HEAD_LIVE_PIPE")?;
        let error = child.stderr.take().ok_or("HEAD_LIVE_PIPE")?;
        let result = Self {
            child: Some(child),
            input: Some(input),
            output,
            error,
            stdout: Vec::new(),
            stderr: Vec::new(),
            output_eof: false,
            error_eof: false,
        };
        for fd in [
            result.input.as_ref().unwrap().as_raw_fd(),
            result.output.as_raw_fd(),
            result.error.as_raw_fd(),
        ] {
            nonblocking(fd)?;
        }
        Ok(result)
    }
    fn pid(&self) -> u32 {
        self.child.as_ref().unwrap().id()
    }
    fn status(&mut self) -> Result<Option<ExitStatus>> {
        Ok(self.child.as_mut().unwrap().try_wait()?)
    }
    fn pump(&mut self) -> Result<()> {
        drain(
            &mut self.output,
            &mut self.stdout,
            MAX_FRAME + READY.len(),
            &mut self.output_eof,
        )?;
        drain(
            &mut self.error,
            &mut self.stderr,
            65_536,
            &mut self.error_eof,
        )
    }
    fn tick(&self) -> Result<()> {
        let mut fds = [
            libc::pollfd {
                fd: self.output.as_raw_fd(),
                events: libc::POLLIN,
                revents: 0,
            },
            libc::pollfd {
                fd: self.error.as_raw_fd(),
                events: libc::POLLIN,
                revents: 0,
            },
        ];
        let result = unsafe { libc::poll(fds.as_mut_ptr(), fds.len() as libc::nfds_t, 20) };
        if result < 0 && std::io::Error::last_os_error().kind() != std::io::ErrorKind::Interrupted {
            return Err(std::io::Error::last_os_error().into());
        }
        Ok(())
    }
    fn exchange(&mut self, input: &[u8], python: &Image, wall_ns: u64) -> Result<Vec<u8>> {
        let start = Instant::now();
        loop {
            self.pump()?;
            ensure(
                self.stdout.len() <= READY.len() && READY.starts_with(&self.stdout),
                "HEAD_LIVE_READY",
            )?;
            if self.stdout == READY {
                break;
            }
            ensure(
                self.status()?.is_none() && start.elapsed() < Duration::from_secs(5),
                "HEAD_LIVE_READY_UNKNOWN",
            )?;
            self.tick()?;
        }
        // This is the real unreaped child, blocked in the fixed ready handshake.
        // No request, workload pathname or nonce has reached it yet.
        let proc = PathBuf::from(format!("/proc/{}/exe", self.pid()));
        let (actual, _) = read_stable(&proc, 512 * 1024 * 1024, true)?;
        ensure(
            sha(&actual) == python.sha256
                && actual.len() as u64 == python.bytes
                && self.status()?.is_none(),
            "HEAD_LIVE_CHILD_IMAGE",
        )?;
        let mut sent = 0;
        while sent < input.len() {
            match self.input.as_mut().unwrap().write(&input[sent..]) {
                Ok(0) => return Err("HEAD_LIVE_INPUT_CLOSED".into()),
                Ok(n) => sent += n,
                Err(e) if e.kind() == std::io::ErrorKind::WouldBlock => self.tick()?,
                Err(e) if e.kind() == std::io::ErrorKind::Interrupted => {}
                Err(e) => return Err(e.into()),
            }
            ensure(
                start.elapsed() < Duration::from_secs(5),
                "HEAD_LIVE_INPUT_UNKNOWN",
            )?;
        }
        drop(self.input.take());
        let deadline = Instant::now() + Duration::from_nanos(wall_ns) + Duration::from_secs(15);
        loop {
            self.pump()?;
            if let Some(status) = self.status()? {
                if self.output_eof && self.error_eof {
                    ensure(
                        status.success()
                            && self.stderr.is_empty()
                            && self.stdout.starts_with(READY)
                            && self.stdout.last() == Some(&b'\n'),
                        "HEAD_LIVE_BRIDGE_TERMINAL",
                    )?;
                    return Ok(self.stdout[READY.len()..self.stdout.len() - 1].to_vec());
                }
            }
            ensure(Instant::now() < deadline, "HEAD_LIVE_BRIDGE_UNKNOWN")?;
            self.tick()?;
        }
    }
}
impl Drop for OwnedBridge {
    fn drop(&mut self) {
        if let Some(mut child) = self.child.take() {
            if matches!(child.try_wait(), Ok(Some(_))) {
                return;
            }
            let _ = child.kill();
            let deadline = Instant::now() + Duration::from_secs(3);
            while Instant::now() < deadline {
                if matches!(child.try_wait(), Ok(Some(_))) {
                    return;
                }
                std::thread::sleep(Duration::from_millis(10));
            }
            // Unknown cleanup never becomes a successful empty observation.
            // Keep the actual Child handle; do not signal a guessed/recycled PID.
            if let Ok(mut retained) = UNREAPED.lock() {
                retained.push(child);
            }
        }
    }
}

#[cfg(test)]
#[path = "hepta_head_process_owner_current_security_tests.rs"]
mod current_security_tests;
