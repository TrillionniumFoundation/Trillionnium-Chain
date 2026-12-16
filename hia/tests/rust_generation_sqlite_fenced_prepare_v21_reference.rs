//! Qualification-only transport and independent original public prepare oracle.
//! The actual Node owns funding and durable claims. The clock is an observed
//! Linux CLOCK_MONOTONIC checkpoint. This file makes no HIA prepare decision.
//! The candidate SQLite transaction is owned by HIA. Node remains a real Rust capability.
use borsh::BorshSerialize;
use rusqlite::Connection;
use serde_json::{json, Value};
use std::{
    env, fs,
    ffi::{CStr, CString},
    io::{self, Write},
    os::{fd::{AsRawFd, FromRawFd}, unix::fs::PermissionsExt},
    path::{Path, PathBuf},
};
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_mvcc_fee::continuity_v1;
use trnm_pon_node::{
    development_public, Node, NodeGenerationOwnerV2, OwnedFullGenerationV2,
    OwnedGenerationRuntimeV2, OwnedVerifierRunV2, Settings,
};
use trnm_protocol::pon_wire::{hash, Envelope};
use trnm_service_settlement::native_budget::{
    NativeBudgetErrorV1, NativeFundingObservationV1, NativeFundingOwnerV1,
    NativeFundingSourceV1, NativePaymentObservationV1, NativePaymentQueryV1,
};
use trnm_service_settlement::native_generation_budget_v2::{
    sha256, ClockCheckpointV2, ConfigurationV2, GenerationEvidenceV2,
    GenerationLaneV2, GenerationReadbackV2, GenerationRecoveryCheckpointV3, GenerationResourcesV2,
    GenerationStatementV2, Hash, IndependentFullVerdictV2,
    NativeGenerationOwnerV2, NativeGenerationStoreV2, OriginalDeadlineV2,
    ProviderJobV2, Result as OwnerResult,
};

type AnyResult<T> = Result<T, Box<dyn std::error::Error>>;
type Native = unsafe extern "C" fn(*const u8, usize, *mut u8, usize, *mut u8, usize) -> u64;

fn require(ok: bool, message: &str) -> AnyResult<()> {
    if ok { Ok(()) } else { Err(io::Error::other(message).into()) }
}
fn put<T: BorshSerialize>(v: &T) -> Vec<u8> { borsh::to_vec(v).unwrap() }
fn le64(raw: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(raw[at..at + 8].try_into().unwrap())
}
fn le32(raw: &[u8], at: usize) -> u32 {
    u32::from_le_bytes(raw[at..at + 4].try_into().unwrap())
}
fn identity(raw: &[u8]) -> Value {
    json!({"bytes":raw.len(),"sha256":hex::encode(sha256(raw))})
}
fn save_json(path: &Path, value: &Value) -> AnyResult<()> {
    let mut file = fs::OpenOptions::new().write(true).create_new(true).open(path)?;
    serde_json::to_writer_pretty(&mut file, value)?;
    file.write_all(b"\n")?;
    Ok(())
}
fn clock_now() -> OwnerResult<u64> {
    let mut ts = libc::timespec { tv_sec: 0, tv_nsec: 0 };
    if unsafe { libc::clock_gettime(libc::CLOCK_MONOTONIC, &mut ts) } != 0 {
        return Err(NativeBudgetErrorV1::Owner(io::Error::last_os_error().to_string()));
    }
    let seconds = u64::try_from(ts.tv_sec)
        .map_err(|_| NativeBudgetErrorV1::Invalid("PREPARE_CLOCK_SECONDS"))?;
    let nanos = u64::try_from(ts.tv_nsec)
        .map_err(|_| NativeBudgetErrorV1::Invalid("PREPARE_CLOCK_NANOS"))?;
    if nanos >= 1_000_000_000 {
        return Err(NativeBudgetErrorV1::Invalid("PREPARE_CLOCK_NANOS"));
    }
    seconds.checked_mul(1_000_000_000).and_then(|v| v.checked_add(nanos))
        .ok_or(NativeBudgetErrorV1::Invalid("PREPARE_CLOCK_OVERFLOW"))
}
struct ClockRuntime {
    domain: Hash,
    unexpected_proof_calls: usize,
}
impl ClockRuntime {
    fn new() -> AnyResult<Self> {
        let boot = fs::read("/proc/sys/kernel/random/boot_id")?;
        require(!boot.is_empty() && boot.len() < 128, "actual Linux boot clock identity")?;
        let mut framed = b"trnm-hia-prepare-v10-qualification-CLOCK_MONOTONIC\0".to_vec();
        framed.extend(boot);
        Ok(Self { domain: sha256(&framed), unexpected_proof_calls: 0 })
    }
}
impl OwnedGenerationRuntimeV2 for ClockRuntime {
    fn clock_checkpoint(&mut self) -> OwnerResult<ClockCheckpointV2> {
        Ok(ClockCheckpointV2 { clock_domain: self.domain, now_ns: clock_now()? })
    }
    fn reconcile_fresh_execution(
        &mut self, _: &GenerationStatementV2, _: &ProviderJobV2,
        _: &GenerationEvidenceV2<'_>,
    ) -> OwnerResult<OwnedFullGenerationV2> {
        self.unexpected_proof_calls += 1;
        Err(NativeBudgetErrorV1::Invalid("PREPARE_ONLY_RUNTIME_HAS_NO_PROOF_EXECUTOR"))
    }
    fn run_independent_verifier(
        &mut self, _: &GenerationStatementV2, _: &GenerationEvidenceV2<'_>,
    ) -> OwnerResult<OwnedVerifierRunV2> {
        self.unexpected_proof_calls += 1;
        Err(NativeBudgetErrorV1::Invalid("PREPARE_ONLY_RUNTIME_HAS_NO_PROOF_VERIFIER"))
    }
}

// A mechanical Value representation. No status/key/business interpretation.
// 0=null, 1=bool byte, 2=Number.to_string bytes, 3=String UTF-8,
// 4/5=array/object canonical serde_json bytes when nested in an object field.
fn value_payload(value: &Value) -> (u8, Vec<u8>) {
    match value {
        Value::Null => (0, vec![]),
        Value::Bool(v) => (1, vec![u8::from(*v)]),
        Value::Number(v) => (2, v.to_string().into_bytes()),
        Value::String(v) => (3, v.as_bytes().to_vec()),
        Value::Array(_) => (4, serde_json::to_vec(value).unwrap()),
        Value::Object(_) => (5, serde_json::to_vec(value).unwrap()),
    }
}
fn row_value(value: &Value) -> Vec<u8> {
    if let Value::Object(fields) = value {
        let mut out = vec![5];
        out.extend(u32::try_from(fields.len()).unwrap().to_le_bytes());
        for (key, value) in fields {
            out.extend(u32::try_from(key.len()).unwrap().to_le_bytes());
            out.extend(key.as_bytes());
            let (tag, payload) = value_payload(value);
            out.push(tag);
            out.extend(u32::try_from(payload.len()).unwrap().to_le_bytes());
            out.extend(payload);
        }
        out
    } else {
        let (tag, payload) = value_payload(value);
        let mut out = vec![tag];
        out.extend(u32::try_from(payload.len()).unwrap().to_le_bytes());
        out.extend(payload);
        out
    }
}
fn funding_wire(observed: &NativeFundingObservationV1) -> Vec<u8> {
    let mut out = 0u64.to_le_bytes().to_vec();
    out.extend(put(&observed.anchor));
    out.extend(put(&observed.source));
    let payload = observed.row.as_ref().map(row_value);
    out.push(u8::from(payload.is_some()));
    out.extend(u32::try_from(payload.as_ref().map_or(0, Vec::len)).unwrap().to_le_bytes());
    if let Some(bytes) = payload { out.extend(bytes); }
    out
}
struct TracedOwner<'a> {
    inner: NodeGenerationOwnerV2<'a, ClockRuntime>,
    calls: Vec<Value>,
}
impl NativeFundingOwnerV1 for TracedOwner<'_> {
    fn observe_funding(&mut self, source: NativeFundingSourceV1)
        -> OwnerResult<NativeFundingObservationV1>
    {
        let answer = self.inner.observe_funding(source);
        match &answer {
            Ok(value) => self.calls.push(json!({
                "action":2, "request":hex::encode(put(&source)),
                "response":hex::encode(funding_wire(value)),
                "original_value":value.row,
            })),
            Err(e) => self.calls.push(json!({"action":2,"error":format!("{e:?}")})),
        }
        answer
    }
    fn observe_payment(&mut self, q: &NativePaymentQueryV1)
        -> OwnerResult<NativePaymentObservationV1>
    {
        self.inner.observe_payment(q)
    }
}
impl NativeGenerationOwnerV2 for TracedOwner<'_> {
    fn claim_generation_task(&mut self, s: &GenerationStatementV2, journal: Hash)
        -> OwnerResult<()>
    {
        let answer = self.inner.claim_generation_task(s, journal);
        let mut request = put(s);
        request.extend(journal);
        match &answer {
            Ok(()) => self.calls.push(json!({
                "action":3, "request":hex::encode(request),
                "response":hex::encode(0u64.to_le_bytes()),
            })),
            Err(e) => self.calls.push(json!({"action":3,"request":hex::encode(request),"error":format!("{e:?}")})),
        }
        answer
    }
    fn clock_checkpoint(&mut self) -> OwnerResult<ClockCheckpointV2> {
        let answer = self.inner.clock_checkpoint();
        match &answer {
            Ok(value) => {
                let mut response = 0u64.to_le_bytes().to_vec();
                response.extend(put(value));
                self.calls.push(json!({"action":1,"request":"","response":hex::encode(response)}));
            }
            Err(e) => self.calls.push(json!({"action":1,"error":format!("{e:?}")})),
        }
        answer
    }
    fn verify_full_generation(
        &mut self, s: &GenerationStatementV2, j: &ProviderJobV2, e: &GenerationEvidenceV2<'_>,
    ) -> OwnerResult<IndependentFullVerdictV2> {
        self.inner.verify_full_generation(s, j, e)
    }
    fn check_settlement_wire(&mut self, s: &GenerationStatementV2, exact: &[u8])
        -> OwnerResult<NativePaymentQueryV1>
    {
        self.inner.check_settlement_wire(s, exact)
    }
}

struct NativeImage {
    handle: *mut libc::c_void,
    _sealed_file: fs::File,
    entry: *mut libc::c_void,
}
impl NativeImage {
    fn new(path: &Path, expected: &str, entry_name: &str) -> AnyResult<Self> {
        let bytes = fs::read(path)?;
        require(hex::encode(sha256(&bytes)) == expected, "native artifact SHA256 changed")?;
        let name = CString::new("trnm-fenced-prepare-v21-normal")?;
        let fd = unsafe { libc::memfd_create(name.as_ptr(), libc::MFD_ALLOW_SEALING | libc::MFD_CLOEXEC) };
        require(fd >= 0, "native artifact capture memfd")?;
        let mut file = unsafe { fs::File::from_raw_fd(fd) };
        file.write_all(&bytes)?;
        require(unsafe { libc::fcntl(file.as_raw_fd(), libc::F_ADD_SEALS, 15) } == 0,
                "native artifact complete seals")?;
        let address = CString::new(format!("/proc/self/fd/{}", file.as_raw_fd()))?;
        let handle = unsafe { libc::dlopen(address.as_ptr(), libc::RTLD_NOW | libc::RTLD_LOCAL) };
        if handle.is_null() {
            let message = unsafe {
                let value = libc::dlerror();
                if value.is_null() { "unknown dlopen failure".to_owned() }
                else { CStr::from_ptr(value).to_string_lossy().into_owned() }
            };
            return Err(io::Error::other(message).into());
        }
        let name = CString::new(entry_name)?;
        let symbol = unsafe { libc::dlsym(handle, name.as_ptr()) };
        if symbol.is_null() {
            unsafe { libc::dlclose(handle); }
            return Err(io::Error::other("missing exact native f0 export").into());
        }
        let entry = symbol;
        Ok(Self { handle, _sealed_file: file, entry })
    }
}
impl Drop for NativeImage {
    fn drop(&mut self) { unsafe { libc::dlclose(self.handle); } }
}
type NodeCall = unsafe extern "C" fn(
    *mut libc::c_void, u64, *const u8, u64, *mut u8, u64,
) -> u64;
type PhysicalPrepare = unsafe extern "C" fn(
    *const u8, u64, *mut u8, u64, *mut libc::c_void, NodeCall,
) -> u64;

struct TraceCapture {
    _file: fs::File,
    path: PathBuf,
    previous: Option<std::ffi::OsString>,
}
impl TraceCapture {
    fn new(directory: &Path) -> AnyResult<Self> {
        let path = directory.join("provider.trace.raw");
        let file = fs::OpenOptions::new().create_new(true).read(true).write(true).open(&path)?;
        let previous = env::var_os("TRNM_GHO_TRACE_FD");
        require(previous.is_none(), "private observed trace descriptor already selected")?;
        unsafe { env::set_var("TRNM_GHO_TRACE_FD", file.as_raw_fd().to_string()); }
        Ok(Self { _file: file, path, previous })
    }
}
impl Drop for TraceCapture {
    fn drop(&mut self) {
        unsafe {
            if let Some(value) = &self.previous { env::set_var("TRNM_GHO_TRACE_FD", value); }
            else { env::remove_var("TRNM_GHO_TRACE_FD"); }
        }
    }
}
struct NodeBridge<'a, 'b> {
    owner: &'a mut TracedOwner<'b>,
    directory: PathBuf,
    trace: Option<PathBuf>,
    observations: Vec<Value>,
    errors: Vec<String>,
}
fn actual_node_reply(
    bridge: &mut NodeBridge<'_, '_>, action: u64, request: &[u8],
) -> AnyResult<Vec<u8>> {
    let index = bridge.observations.len();
    let prefix = bridge.trace.as_ref().map(fs::read).transpose()?;
    let response: AnyResult<Vec<u8>> = match action {
        1 => {
            require(request.is_empty(), "actual clock request extent")?;
            bridge.owner.clock_checkpoint().map(|clock| {
                let mut bytes = 0u64.to_le_bytes().to_vec();
                bytes.extend(put(&clock));
                bytes
            }).map_err(Into::into)
        }
        2 => {
            require(request.len() == 33, "actual funding request extent")?;
            let source: NativeFundingSourceV1 = borsh::from_slice(request)?;
            bridge.owner.observe_funding(source).map(|value| funding_wire(&value))
                .map_err(Into::into)
        }
        3 => {
            require(request.len() == 601, "actual claim request extent")?;
            let statement: GenerationStatementV2 = borsh::from_slice(&request[..569])?;
            let journal: Hash = request[569..].try_into()?;
            bridge.owner.claim_generation_task(&statement, journal)
                .map(|()| 0u64.to_le_bytes().to_vec()).map_err(Into::into)
        }
        _ => Err(io::Error::other("unknown actual Node callback").into()),
    };
    let after = bridge.trace.as_ref().map(fs::read).transpose()?;
    if let Some(raw) = &prefix {
        fs::write(bridge.directory.join(format!("node-{index:02}.provider-prefix.raw")), raw)?;
    }
    let value = match response {
        Ok(bytes) => bytes,
        Err(error) => {
            bridge.errors.push(format!("{error:?}"));
            1u64.to_le_bytes().to_vec()
        }
    };
    bridge.observations.push(json!({
        "action":action, "request":identity(request), "response":identity(&value),
        "provider_prefix":prefix.as_ref().map(|v| identity(v)),
        "provider_prefix_unchanged_during_node":prefix == after,
    }));
    Ok(value)
}

unsafe extern "C" fn node_callback(
    context: *mut libc::c_void, action: u64, request: *const u8, length: u64,
    response: *mut u8, capacity: u64,
) -> u64 {
    if context.is_null() || request.is_null() || response.is_null()
        || length > 601 || capacity < 8 || capacity > 1045240
    { return 0; }
    let bridge = unsafe { &mut *context.cast::<NodeBridge<'_, '_>>() };
    let input = unsafe { std::slice::from_raw_parts(request, length as usize) };
    let answer = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        actual_node_reply(bridge, action, input)
    }));
    let bytes = match answer {
        Ok(Ok(bytes)) => bytes,
        Ok(Err(error)) => {
            bridge.errors.push(format!("{error:?}"));
            1u64.to_le_bytes().to_vec()
        }
        Err(_) => {
            bridge.errors.push("actual Node callback unwound".to_owned());
            1u64.to_le_bytes().to_vec()
        }
    };
    if bytes.len() < 8 || bytes.len() as u64 > capacity { return 0; }
    unsafe { std::ptr::copy_nonoverlapping(bytes.as_ptr(), response, bytes.len()); }
    bytes.len() as u64
}

struct Library {
    _owner_image: NativeImage,
    _history_image: NativeImage,
    prepare: PhysicalPrepare,
    validate: Native,
    observed: bool,
}
impl Library {
    fn new(
        owner: &Path, owner_sha: &str, history: &Path, history_sha: &str, observed: bool,
    ) -> AnyResult<Self> {
        let owner_image = NativeImage::new(
            owner, owner_sha, "trnm_generation_sqlite_fenced_prepare_v21")?;
        let history_image = NativeImage::new(history, history_sha, "f0")?;
        Ok(Self {
            prepare: unsafe { std::mem::transmute::<*mut libc::c_void, PhysicalPrepare>(owner_image.entry) },
            validate: unsafe { std::mem::transmute::<*mut libc::c_void, Native>(history_image.entry) },
            _owner_image: owner_image, _history_image: history_image, observed,
        })
    }
}

fn native_call(
    function: Native, input: &[u8], output: &mut [u8], work: &mut [u8], directory: &Path,
) -> AnyResult<u64> {
    fs::create_dir(directory)?;
    let retained_input = input.to_vec();
    fs::write(directory.join("input.raw"), input)?;
    fs::write(directory.join("output-before.raw"), &*output)?;
    fs::write(directory.join("work-before.raw"), &*work)?;
    let value = unsafe {
        function(input.as_ptr(), input.len(), output.as_mut_ptr(), output.len(),
                 work.as_mut_ptr(), work.len())
    };
    fs::write(directory.join("input-after.raw"), input)?;
    fs::write(directory.join("output-after.raw"), &*output)?;
    fs::write(directory.join("work-after.raw"), &*work)?;
    save_json(&directory.join("call.json"), &json!({
        "result":value, "abi_high_word":value >> 32,
        "input":identity(&retained_input), "input_after":identity(input),
        "input_unchanged":input == retained_input,
        "output_after":identity(output), "work_after":identity(work),
    }))?;
    require(input == retained_input, "native changed the captured read-only input")?;
    require(value >> 32 == 0, "native byte ABI error")?;
    Ok(value)
}

fn typed_statement(s: &GenerationStatementV2) -> Vec<u8> {
    let mut out = match s.lane {
        GenerationLaneV2::FullW1ProofGeneration => 0u64.to_le_bytes().to_vec(),
    };
    for value in [
        &s.task, &s.owner, &s.provider, &s.input_sha256, &s.header_sha256,
        &s.expected_artifacts_sha256, &s.expected_journal_sha256, &s.expected_work_id,
    ] { out.extend(value); }
    for value in s.image_id { out.extend(u64::from(value).to_le_bytes()); }
    for value in [
        &s.guest_sha256, &s.verifier_binary_sha256, &s.execution_source_commitment,
        &s.original_deadline.clock_domain,
    ] { out.extend(value); }
    for value in [
        s.original_deadline.winner_ns, s.original_deadline.deadline_ns, s.chain_deadline,
    ] { out.extend(value.to_le_bytes()); }
    for value in [&s.provider_namespace, &s.provider_operation, &s.request_digest] {
        out.extend(value);
    }
    for value in [
        s.resource_cap.cpu_ns, s.resource_cap.gpu_ns,
        s.resource_cap.memory_peak_upper_bound_bytes, s.resource_cap.receipt_bytes,
    ] { out.extend(value.to_le_bytes()); }
    assert_eq!(out.len(), 608);
    out
}
fn make_request(
    journal: Hash, cfg: &ConfigurationV2, s: &GenerationStatementV2, database: &Path,
    expected: GenerationRecoveryCheckpointV3,
) -> AnyResult<Vec<u8>> {
    use std::os::unix::ffi::OsStrExt;
    let path = database.as_os_str().as_bytes();
    require(database.is_absolute() && (1..=512).contains(&path.len())
            && !path.contains(&0), "bounded absolute owned fixture path")?;
    let mut out = b"GP21".to_vec();
    out.extend(1u32.to_le_bytes());
    out.extend(journal);
    out.extend(put(cfg));
    out.extend(0u32.to_le_bytes());
    out.extend(typed_statement(s));
    out.extend(u32::try_from(path.len())?.to_le_bytes());
    assert_eq!(out.len(), 756);
    out.extend(path);
    out.extend(expected.sequence.to_be_bytes());
    out.extend(expected.root);
    Ok(out)
}

fn readback_request(journal: Hash, cfg: &ConfigurationV2, id: Hash, snapshot: &[u8]) -> Vec<u8> {
    let mut out = b"GRQ8".to_vec();
    out.extend(journal);
    out.extend(put(cfg));
    out.extend(id);
    out.extend(u32::try_from(snapshot.len()).unwrap().to_le_bytes());
    out.extend(snapshot);
    out
}

#[derive(Clone)]
struct Row { sequence: u64, payload: Vec<u8>, root: Hash }
#[derive(Clone)]
struct Snapshot {
    journal: Hash, configuration: Vec<u8>, sequence: u64, root: Hash, rows: Vec<Row>,
}
impl Snapshot {
    fn raw(&self) -> Vec<u8> {
        let mut out = self.journal.to_vec();
        out.extend(&self.configuration);
        out.extend(self.sequence.to_le_bytes());
        out.extend(self.root);
        for row in &self.rows {
            out.extend(row.sequence.to_le_bytes());
            out.extend(row.root);
            out.extend(u64::try_from(row.payload.len()).unwrap().to_le_bytes());
            out.extend(&row.payload);
        }
        out
    }
}
fn snapshot(connection: &Connection) -> AnyResult<Snapshot> {
    let (journal, config, sequence, root): (Vec<u8>, Vec<u8>, u64, Vec<u8>) =
        connection.query_row(
            "SELECT journal,configuration,sequence,root FROM native_generation_meta_v2 WHERE singleton=1",
            [], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)))?;
    require(journal.len() == 32 && config.len() == 100 && root.len() == 32,
            "owned normal snapshot metadata extent")?;
    let mut query = connection.prepare(
        "SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence")?;
    let mut cursor = query.query([])?;
    let mut rows = Vec::new();
    while let Some(row) = cursor.next()? {
        let number: u64 = row.get(0)?;
        let payload: Vec<u8> = row.get(1)?;
        let root: Vec<u8> = row.get(2)?;
        require(root.len() == 32 && !payload.is_empty() && payload.len() <= 16384,
                "owned normal snapshot row extent")?;
        rows.push(Row { sequence: number, payload, root: root.try_into().unwrap() });
    }
    let answer = Snapshot {
        journal: journal.try_into().unwrap(), configuration: config,
        sequence, root: root.try_into().unwrap(), rows,
    };
    require(answer.raw().len() <= 1044480, "owned normal snapshot capture bound")?;
    Ok(answer)
}
fn validate_history(
    library: &Library, cfg: &ConfigurationV2, id: Hash, snapshot: &Snapshot, directory: &Path,
) -> AnyResult<Vec<u8>> {
    let raw = snapshot.raw();
    let request = readback_request(snapshot.journal, cfg, id, &raw);
    let mut output = vec![0u8; 6221];
    let mut work = vec![0u8; 4096];
    let code = native_call(library.validate, &request, &mut output, &mut work, directory)?;
    require(code == 0 && &output[..4] == b"GRB8", "real HIA complete history validation")?;
    let extent = 112 + usize::try_from(le32(&output, 4))?;
    require((720..=6221).contains(&extent), "real HIA readback extent")?;
    require(output[8..40] == snapshot.journal && le64(&output, 40) == snapshot.sequence
            && output[48..80] == snapshot.root && output[80..112] == id,
            "real HIA readback complete metadata binding")?;
    output.truncate(extent);
    Ok(output)
}
fn public_body(value: &GenerationReadbackV2) -> Vec<u8> {
    let mut out = Vec::new();
    value.statement.serialize(&mut out).unwrap();
    value.dispatch_intent.serialize(&mut out).unwrap();
    value.job.serialize(&mut out).unwrap();
    value.verified.serialize(&mut out).unwrap();
    value.failure.serialize(&mut out).unwrap();
    value.cancellation.serialize(&mut out).unwrap();
    value.settlement.serialize(&mut out).unwrap();
    value.historical_payment.serialize(&mut out).unwrap();
    value.resource_charge.serialize(&mut out).unwrap();
    out
}
struct Outcome {
    id: Hash, mode: u32, body: Vec<u8>, payload: Option<Vec<u8>>, calls: Vec<Value>,
    make_calls: usize, history_calls: usize, before: Snapshot, after: Snapshot,
}
fn native_prepare(
    library: &Library, node: &mut Node, runtime: &mut ClockRuntime, database: &Path,
    cfg: &ConfigurationV2, journal: Hash, statement: &GenerationStatementV2, directory: &Path,
) -> AnyResult<Outcome> {
    fs::create_dir(directory)?;
    // Independent normal observations are taken before and after the public ABI.
    // No captured snapshot or host transaction is passed into the native owner.
    let before = snapshot(&Connection::open(database)?)?;
    require(before.journal == journal && before.configuration == put(cfg),
            "owned fixture identity/configuration")?;
    fs::write(directory.join("observed-before.raw"), before.raw())?;
    // The independent original read-only checkpoint is supplied as the caller's
    // comparison target. The HIA candidate must recompute it in its own writer.
    let captured = NativeGenerationStoreV2::open(database, cfg.clone())?;
    let expected = captured.recovery_checkpoint_v3()?;
    drop(captured);
    let request = make_request(journal, cfg, statement, database, expected)?;
    let retained_input = request.clone();
    fs::write(directory.join("input.raw"), &request)?;
    let mut output = vec![0xa5u8; 104];
    fs::write(directory.join("output-before.raw"), &output)?;
    let trace = if library.observed { Some(TraceCapture::new(directory)?) } else { None };
    let mut owner = TracedOwner {
        inner: NodeGenerationOwnerV2::new(node, runtime)?, calls: vec![],
    };
    let mut bridge = NodeBridge {
        owner: &mut owner, directory: directory.to_owned(),
        trace: trace.as_ref().map(|capture| capture.path.clone()),
        observations: Vec::new(), errors: Vec::new(),
    };
    let context = (&mut bridge as *mut NodeBridge<'_, '_>).cast::<libc::c_void>();
    let code = unsafe {
        (library.prepare)(request.as_ptr(), request.len() as u64,
            output.as_mut_ptr(), 72, context, node_callback)
    };
    let observations = std::mem::take(&mut bridge.observations);
    let errors = std::mem::take(&mut bridge.errors);
    drop(bridge);
    let calls = std::mem::take(&mut owner.calls);
    drop(owner);
    drop(trace);
    fs::write(directory.join("input-after.raw"), &request)?;
    fs::write(directory.join("output-after.raw"), &output)?;
    save_json(&directory.join("actual-node-callbacks.json"), &json!({
        "calls":calls, "observations":observations, "errors":errors,
        "authority":"actual borrowed NodeGenerationOwnerV2 methods",
    }))?;
    save_json(&directory.join("call.json"), &json!({
        "result":code, "abi_high_word":code >> 32,
        "input":identity(&retained_input), "input_after":identity(&request),
        "input_unchanged":request == retained_input,
        "output":identity(&output), "output_capacity":72,
        "suffix_unchanged":output[72..] == [0xa5;32],
        "refusal_preserved_output":code == 0 || output == [0xa5;104],
        "node_callback_errors":errors,
    }))?;
    require(request == retained_input, "native owner changed captured input")?;
    require(output[72..] == [0xa5;32], "native owner changed output suffix")?;
    require(code == 0 || output == [0xa5;104], "native refusal published output")?;
    require(code >> 32 == 0, "native owner full64 ABI return")?;
    require(code == 0 && errors.is_empty(), "physical native prepare did not complete")?;
    let id: Hash = output[..32].try_into()?;
    let returned_count = le64(&output, 32);
    let returned_root: Hash = output[40..72].try_into()?;
    // The successful native ABI has already completed actual CLOSE/reset/free.
    let after = snapshot(&Connection::open(database)?)?;
    require(returned_count == after.sequence && returned_root == after.root,
            "normal invocation's published head differs from actual committed head")?;
    let mode = u32::try_from(after.sequence.checked_sub(before.sequence).unwrap())?;
    require(mode <= 1, "native owner appended more than once")?;
    let payload = if mode == 1 { Some(after.rows.last().unwrap().payload.clone()) } else { None };
    let projection = validate_history(
        library, cfg, id, &after, &directory.join("independent-after-hia"))?;
    let body = projection[112..].to_vec();
    fs::write(directory.join("observed-after.raw"), after.raw())?;
    fs::write(directory.join("native-readback.body"), &body)?;
    save_json(&directory.join("summary.json"), &json!({
        "id":hex::encode(id), "mode_from_actual_journal_delta":mode,
        "native_owner_calls":1, "owner_calls":calls,
        "old_sequence":before.sequence, "new_sequence":after.sequence,
        "body":identity(&body), "event":payload.as_ref().map(|v| identity(v)),
        "rust_candidate_sqlite_transaction_loop":false,
        "node_owner_retained":true, "physical_owner_migrated":true,
    }))?;
    Ok(Outcome { id, mode, body, payload, calls, make_calls:1, history_calls:1, before, after })
}

fn original_prepare(
    node: &mut Node, runtime: &mut ClockRuntime, database: &Path,
    cfg: &ConfigurationV2, statement: &GenerationStatementV2, directory: &Path,
) -> AnyResult<Outcome> {
    fs::create_dir(directory)?;
    let before = snapshot(&Connection::open(database)?)?;
    let mut store = NativeGenerationStoreV2::open(database, cfg.clone())?;
    let mut owner = TracedOwner {
        inner: NodeGenerationOwnerV2::new(node, runtime)?, calls: vec![],
    };
    let expected = store.recovery_checkpoint_v3()?;
    let (id, committed) = store.with_recovery_fence_v3(expected, |held| {
        held.prepare(&mut owner, statement.clone())
    })?;
    require(committed == store.recovery_checkpoint_v3()?,
            "original with_recovery_fence_v3 committed checkpoint")?;
    let calls = std::mem::take(&mut owner.calls);
    drop(owner);
    let body = public_body(&store.readback(id)?);
    drop(store);
    let after = snapshot(&Connection::open(database)?)?;
    let mode = u32::try_from(after.sequence.checked_sub(before.sequence).unwrap())?;
    require(mode <= 1, "original public prepare appended more than once")?;
    let payload = if mode == 1 { Some(after.rows.last().unwrap().payload.clone()) } else { None };
    fs::write(directory.join("before.raw"), before.raw())?;
    fs::write(directory.join("after.raw"), after.raw())?;
    fs::write(directory.join("public-readback.body"), &body)?;
    save_json(&directory.join("summary.json"), &json!({
        "id":hex::encode(id),"mode_from_actual_journal_delta":mode,
        "owner_calls":calls,"body":identity(&body),
        "event":payload.as_ref().map(|v| identity(v)),
    }))?;
    Ok(Outcome { id, mode, body, payload, calls, make_calls:0, history_calls:0, before, after })
}

fn public(who: u64) -> Hash { development_public(who).unwrap() }
fn settings() -> Settings {
    Settings::development_with_profiles(
        Some(1), "native-public-evaluation-dev-v1", continuity_v1::PROFILE,
    ).unwrap()
}
fn signed(s: &Settings, sender: u64, nonce: u64, tag: u8, payload: Vec<u8>) -> Vec<u8> {
    let mut transaction = Envelope {
        network:s.network(), sender:public(sender), nonce, expiry:2000,
        fee_limit:1_000_000, tag, payload, signature:[0;64],
    };
    let material = hash(b"DEV-ONLY-KEY", &[&sender.to_le_bytes()]);
    let key = signing_key_from_hex(&hex::encode(material)).unwrap();
    transaction.signature = hex::decode(sign_hex(&key, &transaction.signing_digest().unwrap()))
        .unwrap().try_into().unwrap();
    transaction.encode().unwrap()
}
fn reserve(s: &Settings, nonce: u64) -> (Hash, Vec<u8>) {
    let task = hash(b"task-instance-v3", &[
        &s.network(), &s.parameters(), &public(0), &nonce.to_le_bytes(), &public(1),
        &1000u64.to_le_bytes(), &20u64.to_le_bytes(),
    ]);
    let mut payload = task.to_vec();
    payload.extend(public(1));
    payload.extend(1000u64.to_le_bytes());
    payload.extend(20u64.to_le_bytes());
    (task, signed(s, 0, nonce, 2, payload))
}
fn mine(node: &mut Node, transactions: Vec<Vec<u8>>) -> AnyResult<Hash> {
    let parent = node.active()?.0;
    let height = node.parent_height(parent)?.checked_add(1).unwrap();
    let proposal = node.make_consensus_maintenance(
        parent, transactions, public(3), 1 + height * 10, 4096,
    )?;
    let block = node.admit(&proposal, 100_000)?;
    node.activate(block)?;
    Ok(block)
}
fn statement(task: Hash, index: u8, domain: Hash, winner: u64) -> GenerationStatementV2 {
    GenerationStatementV2 {
        lane:GenerationLaneV2::FullW1ProofGeneration, task, owner:public(0), provider:public(1),
        input_sha256:[1 + index;32], header_sha256:sha256(b"PREPARE-NORMAL-HEADER"),
        expected_artifacts_sha256:sha256(&[2 + index;64]),
        expected_journal_sha256:[3 + index;32], expected_work_id:[4 + index;32],
        image_id:if index == 2 { [0,17,65535,1_000_000,1,2,3,4_000_000_000] } else { [5;8] },
        guest_sha256:[6 + index;32], verifier_binary_sha256:[7 + index;32],
        execution_source_commitment:[8 + index;32],
        original_deadline:OriginalDeadlineV2 {
            clock_domain:domain, winner_ns:winner, deadline_ns:winner + 600_000_000_000,
        },
        chain_deadline:20, provider_namespace:[10;32],
        provider_operation:[11 + index;32], request_digest:[12 + index;32],
        resource_cap:GenerationResourcesV2 {
            cpu_ns:if index == 2 { 1 << 40 } else { 1000 },
            gpu_ns:if index == 2 { 1 << 35 } else { 0 },
            memory_peak_upper_bound_bytes:if index == 2 { 1 << 36 } else { 8192 },
            receipt_bytes:65536,
        },
    }
}
fn node_fixture(path: &Path, s: &Settings, statements: &[GenerationStatementV2]) -> AnyResult<()> {
    let mut node = Node::open(path, s.clone(), 1)?;
    let transactions: Vec<_> = (1..=3).map(|nonce| reserve(s, nonce).1).collect();
    mine(&mut node, transactions)?;
    // An ordinary signed TaskReceipt produces a genuine "receipt" funding row.
    // Its subject is from original public statement.id(), independent of HIA.
    let mut payload = statements[1].task.to_vec();
    payload.extend(statements[1].id()?);
    mine(&mut node, vec![signed(s, 1, 1, 4, payload)])?;
    let funded = node.native_funding_observation(NativeFundingSourceV1::Task(statements[1].task))?;
    require(funded.row.as_ref().unwrap()["status"] == "receipt", "actual receipt fixture")?;
    drop(node);
    Ok(())
}
fn clone_generation(source: &Path, target: &Path) -> AnyResult<()> {
    require(!target.exists(), "fresh generation clone")?;
    let connection = Connection::open(source)?;
    connection.execute("VACUUM INTO ?1", [target.to_str().unwrap()])?;
    Ok(())
}
const CASES: [(&str, usize); 8] = [
    ("prepare_reserved",0), ("replay_prepared",0),
    ("prepare_receipt",1), ("prepare_wide_fields",2),
    ("replay_after_other_records",0), ("replay_cancelled_record",0),
    ("replay_closed_native_source",2), ("replay_receipt_cold_owner",1),
];
fn setup_step(
    index: usize, node: &mut Node, database: &Path, cfg: &ConfigurationV2,
    statements: &[GenerationStatementV2], settings: &Settings,
) -> AnyResult<()> {
    if index == 5 {
        let mut store = NativeGenerationStoreV2::open(database, cfg.clone())?;
        store.cancel(statements[0].id()?, [0;32])?;
    }
    if index == 6 {
        // This ordinary source cancellation changes actual Node state.
        // Public prepare Replay must still perform only the retained claim.
        mine(node, vec![signed(settings, 0, 4, 3, statements[2].task.to_vec())])?;
        let observed = node.native_funding_observation(NativeFundingSourceV1::Task(statements[2].task))?;
        require(observed.row.as_ref().unwrap()["status"] == "cancelled",
                "actual closed source fixture")?;
    }
    Ok(())
}
fn actions(calls: &[Value]) -> Vec<u64> {
    calls.iter().map(|row| row["action"].as_u64().unwrap()).collect()
}
fn compare(index: usize, candidate: &Outcome, reference: &Outcome, statement: &GenerationStatementV2)
    -> AnyResult<Value>
{
    require(candidate.id == reference.id && candidate.mode == reference.mode,
            "original public prepare identity / actual journal decision")?;
    require(candidate.body == reference.body, "all nine original public readback fields")?;
    require(actions(&candidate.calls) == actions(&reference.calls),
            "original owner callback order and count")?;
    require(candidate.before.sequence == reference.before.sequence
            && candidate.after.sequence == reference.after.sequence,
            "actual original event count transition")?;
    for (a, b) in candidate.calls.iter().zip(&reference.calls) {
        let op = a["action"].as_u64().unwrap();
        require(a["request"] == b["request"], "original owner request bytes differ")?;
        if op != 1 {
            require(a["response"] == b["response"], "original actual owner response differs")?;
        }
    }
    match (&candidate.payload, &reference.payload) {
        (Some(a), Some(b)) => {
            require(a.len() == 866 && b.len() == 866, "actual Prepare Event extent")?;
            require(a[..177] == b[..177] && a[217..] == b[217..],
                    "all original Prepare Event bytes except separately observed clock")?;
            require(a[217..786] == put(statement), "HIA encoded full original statement")?;
            let ac = hex::decode(candidate.calls[0]["response"].as_str().unwrap())?;
            let bc = hex::decode(reference.calls[0]["response"].as_str().unwrap())?;
            require(ac.len() == 48 && bc.len() == 48
                    && a[177..217] == ac[8..] && b[177..217] == bc[8..],
                    "each actual monotonic clock bound to its own event")?;
        }
        (None, None) => {
            require(candidate.before.raw() == candidate.after.raw()
                    && reference.before.raw() == reference.after.raw(),
                    "original Replay changed a journal")?;
        }
        _ => return Err(io::Error::other("original Event publication kind differs").into()),
    }
    Ok(json!({
        "case":CASES[index].0, "id":hex::encode(candidate.id),
        "mode_from_actual_candidate_journal_delta":candidate.mode,
        "mode_from_original_public_journal_delta":reference.mode,
        "native_owner_calls":candidate.make_calls, "actual_owner_actions":actions(&candidate.calls),
        "statement_borsh":identity(&put(statement)),
        "whole_public_body":identity(&candidate.body), "all_nine_fields_equal":true,
        "actual_public_prepare":true, "actual_node_owner":true,
        "node_owner_migrated":false, "physical_carrier_migrated":true,
        "event_clock_comparison":"each raw event binds its own actual CLOCK_MONOTONIC observation",
    }))
}

const REFUSALS: [(&str, u64); 7] = [
    ("stale_checkpoint", 121), ("wrong_head_sequence", 121),
    ("wrong_checkpoint_root", 121), ("wrong_configuration", 121),
    ("zero_sequence", 100), ("overflow_sequence", 100), ("zero_root", 100),
];

fn assert_writer_released(database: &Path) -> AnyResult<()> {
    let connection = Connection::open(database)?;
    connection.busy_timeout(std::time::Duration::ZERO)?;
    connection.execute_batch("BEGIN IMMEDIATE; ROLLBACK;")?;
    Ok(())
}

#[allow(clippy::too_many_arguments)]
fn refusal_cases(
    library: &Library, source: &Path, native_node: &Path, original_node: &Path,
    cfg: &ConfigurationV2, journal: Hash, statement: &GenerationStatementV2,
    settings: &Settings, runtime: &mut ClockRuntime,
    stale: GenerationRecoveryCheckpointV3, output: &Path,
) -> AnyResult<Vec<Value>> {
    let captured = NativeGenerationStoreV2::open(source, cfg.clone())?;
    let current = captured.recovery_checkpoint_v3()?;
    drop(captured);
    require(current != stale && current.sequence > stale.sequence,
            "stale point must be an actual earlier valid journal checkpoint")?;
    let mut rows = Vec::new();
    let mut pending = Vec::new();
    for (index, (name, wanted)) in REFUSALS.iter().enumerate() {
        let directory = output.join(format!("refusal-{index:02}"));
        fs::create_dir(&directory)?;
        let native = directory.join("native");
        fs::create_dir(&native)?;
        let database = directory.join("generation.sqlite");
        clone_generation(source, &database)?;
        let before = snapshot(&Connection::open(&database)?)?.raw();
        let mut expected = current;
        let mut requested_cfg = cfg.clone();
        match index {
            0 => expected = stale,
            1 => expected.sequence += 1,
            2 => expected.root[63] ^= 1,
            3 => requested_cfg.max_records += 1,
            4 => expected.sequence = 0,
            5 => expected.sequence = (i64::MAX as u64) + 1,
            6 => expected.root = [0; 64],
            _ => unreachable!(),
        }
        let request = make_request(journal, &requested_cfg, statement, &database, expected)?;
        let retained_input = request.clone();
        let mut outgoing = vec![0xa5u8; 104];
        fs::write(native.join("input.raw"), &request)?;
        fs::write(native.join("observed-before.raw"), &before)?;
        fs::write(native.join("output-before.raw"), &outgoing)?;
        let trace = if library.observed { Some(TraceCapture::new(&native)?) } else { None };
        let mut node = Node::open(native_node, settings.clone(), 1)?;
        let mut owner = TracedOwner {
            inner: NodeGenerationOwnerV2::new(&mut node, runtime)?, calls: vec![],
        };
        let mut bridge = NodeBridge {
            owner: &mut owner, directory: native.clone(),
            trace: trace.as_ref().map(|capture| capture.path.clone()),
            observations: Vec::new(), errors: Vec::new(),
        };
        let context = (&mut bridge as *mut NodeBridge<'_, '_>).cast::<libc::c_void>();
        let code = unsafe {
            (library.prepare)(request.as_ptr(), request.len() as u64,
                outgoing.as_mut_ptr(), 72, context, node_callback)
        };
        let observations = std::mem::take(&mut bridge.observations);
        let errors = std::mem::take(&mut bridge.errors);
        drop(bridge);
        let calls = std::mem::take(&mut owner.calls);
        drop(owner);
        drop(node);
        drop(trace);
        let after = snapshot(&Connection::open(&database)?)?.raw();
        fs::write(native.join("input-after.raw"), &request)?;
        fs::write(native.join("output-after.raw"), &outgoing)?;
        fs::write(native.join("observed-after.raw"), &after)?;
        save_json(&native.join("actual-node-callbacks.json"), &json!({
            "calls":calls, "observations":observations, "errors":errors,
        }))?;
        save_json(&native.join("call.json"), &json!({
            "result":code, "abi_high_word":code >> 32,
            "input_unchanged":request == retained_input,
            "entire_output_unchanged":outgoing == [0xa5;104],
            "database_unchanged":before == after,
        }))?;
        require(code == *wanted && code >> 32 == 0, "actual fenced refusal status")?;
        require(request == retained_input && outgoing == [0xa5;104],
                "fenced refusal changed input or published public bytes")?;
        require(calls.is_empty() && observations.is_empty() && errors.is_empty(),
                "refused fence invoked an actual Node clock, funding or claim")?;
        require(before == after, "refused fence changed the actual generation database")?;
        assert_writer_released(&database)?;
        let row = json!({
            "case":name, "status":code, "native_owner_calls":1,
            "actual_node_calls":0, "full_input_unchanged":true,
            "full_output_unchanged":true, "generation_database_unchanged":true,
            "writer_reacquired_with_zero_busy_timeout":true,
            "expected_sequence":expected.sequence,
            "expected_root":hex::encode(expected.root),
            "actual_current_sequence":current.sequence,
            "actual_current_root":hex::encode(current.root),
            "admission_before_provider":index >= 4,
        });
        rows.push(row);
        pending.push((database, requested_cfg, expected, directory));
    }
    // All native refusals complete before any independent original refusal.
    for (index, (database, requested_cfg, expected, directory)) in pending.iter().enumerate() {
        let before = snapshot(&Connection::open(database)?)?.raw();
        let mut node = Node::open(original_node, settings.clone(), 1)?;
        let mut owner = TracedOwner {
            inner: NodeGenerationOwnerV2::new(&mut node, runtime)?, calls: vec![],
        };
        let (message, actual_fence) = match NativeGenerationStoreV2::open(database, requested_cfg.clone()) {
            Ok(mut store) => {
                require(index != 3, "different actual configuration was accepted by original open")?;
                let outcome = store.with_recovery_fence_v3(*expected, |held| {
                    held.prepare(&mut owner, statement.clone())
                });
                match outcome {
                    Err(error) => (format!("{error:?}"), true),
                    Ok(_) => return Err(io::Error::other("original accepted refused checkpoint").into()),
                }
            }
            Err(error) => {
                require(index == 3, "original refusal unexpectedly failed at database open")?;
                (format!("{error:?}"), false)
            }
        };
        let calls = std::mem::take(&mut owner.calls);
        drop(owner);
        drop(node);
        require(calls.is_empty(), "original refused recovery fence invoked Node")?;
        require(snapshot(&Connection::open(database)?)?.raw() == before,
                "original refused fence changed its actual journal")?;
        assert_writer_released(database)?;
        rows[index]["original_refused"] = json!(true);
        rows[index]["original_with_recovery_fence_v3"] = json!(actual_fence);
        rows[index]["original_error"] = json!(message);
        rows[index]["original_actual_node_calls"] = json!(calls.len());
        rows[index]["original_database_unchanged"] = json!(true);
        rows[index]["original_writer_released"] = json!(true);
        save_json(&directory.join("summary.json"), &rows[index])?;
    }
    Ok(rows)
}

fn main() -> AnyResult<()> {
    let arguments: Vec<_> = env::args_os().collect();
    require(arguments.len() == 7, "usage: DRIVER OWNER_SO OWNER_SHA HISTORY_SO HISTORY_SHA FRESH_OUTPUT plain|observed")?;
    let library_path = PathBuf::from(&arguments[1]);
    let expected = arguments[2].to_str().ok_or_else(|| io::Error::other("native SHA256"))?;
    let history_path = PathBuf::from(&arguments[3]);
    let history_sha = arguments[4].to_str().ok_or_else(|| io::Error::other("history SHA256"))?;
    let output = PathBuf::from(&arguments[5]);
    require(output.is_absolute() && !output.exists(), "absolute fresh owned fixture root")?;
    fs::create_dir(&output)?;
    fs::set_permissions(&output, fs::Permissions::from_mode(0o700))?;
    let observed = match arguments[6].to_str() {
        Some("observed") => true,
        Some("plain") => false,
        _ => return Err(io::Error::other("exact physical observer profile required").into()),
    };
    let library = Library::new(&library_path, expected, &history_path, history_sha, observed)?;
    let settings = settings();
    let mut runtime = ClockRuntime::new()?;
    let winner = clock_now()?;
    let statements: Vec<_> = (0..3).map(|index| {
        statement(reserve(&settings, u64::from(index) + 1).0, index, runtime.domain, winner)
    }).collect();
    let cfg = ConfigurationV2 {
        network:settings.network(), parameters:settings.parameters(), genesis:settings.genesis(),
        max_records:16,
    };
    for (index, statement) in statements.iter().enumerate() {
        fs::write(output.join(format!("statement-{index}.typed")), typed_statement(statement))?;
        fs::write(output.join(format!("statement-{index}.original-borsh")), put(statement))?;
    }
    let native_node_path = output.join("native-node.sqlite");
    let original_node_path = output.join("original-node.sqlite");
    node_fixture(&native_node_path, &settings, &statements)?;
    node_fixture(&original_node_path, &settings, &statements)?;
    let initial_path = output.join("initial-generation.sqlite");
    let initial = NativeGenerationStoreV2::open(&initial_path, cfg.clone())?;
    let journal = initial.journal_identity();
    let initial_checkpoint = initial.recovery_checkpoint_v3()?;
    drop(initial);
    let native_database = output.join("native-generation.sqlite");
    let original_database = output.join("original-generation.sqlite");
    clone_generation(&initial_path, &native_database)?;
    clone_generation(&initial_path, &original_database)?;
    require(snapshot(&Connection::open(&native_database)?)?.journal == journal
            && snapshot(&Connection::open(&original_database)?)?.journal == journal,
            "independent actual initial journal identities")?;

    let mut candidate = Vec::new();
    for (index, (_, statement_index)) in CASES.iter().enumerate() {
        let mut node = Node::open(&native_node_path, settings.clone(), 1)?;
        setup_step(index, &mut node, &native_database, &cfg, &statements, &settings)?;
        let result = native_prepare(
            &library, &mut node, &mut runtime, &native_database, &cfg, journal,
            &statements[*statement_index], &output.join(format!("native-{index:02}")),
        )?;
        candidate.push(result);
        drop(node); // every subsequent operation actually cold-opens the Node owner
    }
    require(runtime.unexpected_proof_calls == 0, "prepare unexpectedly invoked proof execution")?;
    // No original prepare outcome is obtained until all candidate calls finish.
    // This final original load also admits every candidate event and stored root.
    let accepted = NativeGenerationStoreV2::open(&native_database, cfg.clone())?;
    for s in &statements {
        let id = s.id()?;
        let last = candidate.iter().rev().find(|row| row.id == id).unwrap();
        require(public_body(&accepted.readback(id)?) == last.body,
                "actual original final acceptance of candidate journal")?;
    }
    drop(accepted);
    let mut original = Vec::new();
    for (index, (_, statement_index)) in CASES.iter().enumerate() {
        let mut node = Node::open(&original_node_path, settings.clone(), 1)?;
        setup_step(index, &mut node, &original_database, &cfg, &statements, &settings)?;
        original.push(original_prepare(
            &mut node, &mut runtime, &original_database, &cfg, &statements[*statement_index],
            &output.join(format!("original-{index:02}")),
        )?);
        drop(node);
    }
    require(runtime.unexpected_proof_calls == 0, "reference unexpectedly invoked proof execution")?;
    let mut comparisons = Vec::new();
    for (index, ((a,b), (_, statement_index))) in candidate.iter().zip(&original).zip(CASES).enumerate() {
        comparisons.push(compare(index, a, b, &statements[statement_index])?);
    }
    let refusals = refusal_cases(
        &library, &native_database, &native_node_path, &original_node_path,
        &cfg, journal, &statements[0], &settings, &mut runtime,
        initial_checkpoint, &output,
    )?;
    let native_make_calls:usize = candidate.iter().map(|v| v.make_calls).sum();
    let report = json!({
        "schema":"trnm.generation-fenced-prepare-normal.v21",
        "result":"FENCED_PREPARE_PASS","cases":comparisons,
        "refusal_cases":refusals,
        "refusal_native_owner_calls":7,
        "physical_held_transaction_fence_qualified":true,
        "original_with_recovery_fence_v3":true,
        "caller_expected_is_authentication":false,
        "durable_witness_cas_integrated":false,
        "native_owner_calls":native_make_calls,
        "native_complete_history_validation_calls":candidate.iter().map(|v| v.history_calls).sum::<usize>(),
        "actual_original_public_prepare_calls":original.len(),
        "actual_node_owner_calls":candidate.iter().map(|v| v.calls.len()).sum::<usize>(),
        "actual_original_owner_calls":original.iter().map(|v| v.calls.len()).sum::<usize>(),
        "clock_domain":hex::encode(runtime.domain), "clock_source":"Linux CLOCK_MONOTONIC",
        "proof_callbacks_executed":runtime.unexpected_proof_calls,
        "normal_candidate_calls_completed_before_original_prepare":true,
        "source_closed_replay_uses_real_native_task_cancel":true,
        "core_uses_true_same_write_lock_in_this_normal_transport":true,
        "hia_prepare_make_core":true,
        "actual_rust_node_owner_retained":true,
        "rust_candidate_sqlite_transaction_loop":false,
        "physical_sqlite_owner_migrated":true,
        "observed":observed,
        "production_activation":false,"live_v3_recovery_fence_qualified":false,
    });
    save_json(&output.join("result.json"), &report)?;
    println!("{}", serde_json::to_string(&report)?);
    Ok(())
}
