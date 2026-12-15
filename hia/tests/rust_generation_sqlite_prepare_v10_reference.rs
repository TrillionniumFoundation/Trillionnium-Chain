//! Qualification-only transport and independent original public prepare oracle.
//! The actual Node owns funding and durable claims. The clock is an observed
//! Linux CLOCK_MONOTONIC checkpoint. This file makes no HIA prepare decision.
//! SQLite transport and the Node owner remain Rust, and are not migrated here.
use borsh::BorshSerialize;
use rusqlite::{params, Connection, TransactionBehavior};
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
    GenerationLaneV2, GenerationReadbackV2, GenerationResourcesV2,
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
    entry: Native,
}
impl NativeImage {
    fn new(path: &Path, expected: &str) -> AnyResult<Self> {
        let bytes = fs::read(path)?;
        require(hex::encode(sha256(&bytes)) == expected, "native artifact SHA256 changed")?;
        let name = CString::new("trnm-prepare-v10-normal")?;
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
        let name = CString::new("f0")?;
        let symbol = unsafe { libc::dlsym(handle, name.as_ptr()) };
        if symbol.is_null() {
            unsafe { libc::dlclose(handle); }
            return Err(io::Error::other("missing exact native f0 export").into());
        }
        let entry = unsafe { std::mem::transmute::<*mut libc::c_void, Native>(symbol) };
        Ok(Self { handle, _sealed_file: file, entry })
    }
}
impl Drop for NativeImage {
    fn drop(&mut self) { unsafe { libc::dlclose(self.handle); } }
}
struct Library {
    _make_image: NativeImage,
    _history_image: NativeImage,
    make: Native,
    validate: Native,
}
impl Library {
    fn new(make: &Path, make_sha: &str, history: &Path, history_sha: &str) -> AnyResult<Self> {
        let make_image = NativeImage::new(make, make_sha)?;
        let history_image = NativeImage::new(history, history_sha)?;
        Ok(Self {
            make: make_image.entry, validate: history_image.entry,
            _make_image: make_image, _history_image: history_image,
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
fn make_request(journal: Hash, cfg: &ConfigurationV2, s: &GenerationStatementV2, snapshot: &[u8])
    -> Vec<u8>
{
    let mut out = b"GP10".to_vec();
    out.extend(1u32.to_le_bytes());
    out.extend(journal);
    out.extend(put(cfg));
    out.extend(0u32.to_le_bytes());
    out.extend(typed_statement(s));
    out.extend(u64::try_from(snapshot.len()).unwrap().to_le_bytes());
    assert_eq!(out.len(), 760);
    out.extend(snapshot);
    out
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
fn drive_make(
    library: &Library, request: Vec<u8>, owner: &mut TracedOwner<'_>, directory: &Path,
) -> AnyResult<(Vec<u8>, usize)> {
    let mut input = request;
    let mut state = vec![0u8; 327680];
    let mut work = vec![0u8; 4096];
    for index in 0..4 {
        let code = native_call(library.make, &input, &mut state, &mut work,
                               &directory.join(format!("make-{index:02}")))?;
        let phase = le64(&state, 0);
        let action = le64(&state, 8);
        let size = usize::try_from(le64(&state, 16))?;
        let published = usize::try_from(le64(&state, 24))?;
        if code != 198 {
            save_json(&directory.join("owner-calls.json"), &json!(owner.calls))?;
            require(code == 0 && phase == 4 && action == 0 && size == 0,
                    "native make did not complete")?;
            require((156..=1022).contains(&published), "native private result length")?;
            let packet = state[274432..274432 + published].to_vec();
            fs::write(directory.join("make-result.raw"), &packet)?;
            return Ok((packet, index + 1));
        }
        require(published == 0 && phase == action, "native owner request phase")?;
        require(match action { 1 => size == 0, 2 => size == 33, 3 => size == 601, _ => false },
                "native owner request framing")?;
        let request = state[270336..270336 + size].to_vec();
        let response: OwnerResult<Vec<u8>> = match action {
            1 => owner.clock_checkpoint().map(|clock| {
                let mut out = 0u64.to_le_bytes().to_vec();
                out.extend(put(&clock));
                out
            }),
            2 => {
                let source: NativeFundingSourceV1 = borsh::from_slice(&request)?;
                owner.observe_funding(source).map(|observation| funding_wire(&observation))
            }
            3 => {
                let statement: GenerationStatementV2 = borsh::from_slice(&request[..569])?;
                let journal: Hash = request[569..].try_into()?;
                owner.claim_generation_task(&statement, journal)
                    .map(|()| 0u64.to_le_bytes().to_vec())
            }
            _ => unreachable!(),
        };
        input = match response {
            Ok(bytes) => bytes,
            Err(error) => {
                save_json(&directory.join("actual-owner-error.json"),
                          &json!({"error":format!("{error:?}")}))?;
                1u64.to_le_bytes().to_vec()
            }
        };
    }
    Err(io::Error::other("native make exceeded four stages").into())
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
    cfg: &ConfigurationV2, statement: &GenerationStatementV2, directory: &Path,
) -> AnyResult<Outcome> {
    fs::create_dir(directory)?;
    let mut connection = Connection::open(database)?;
    connection.busy_timeout(std::time::Duration::from_secs(5))?;
    connection.pragma_update(None, "trusted_schema", false)?;
    connection.pragma_update(None, "synchronous", "FULL")?;
    let transaction = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
    let before = snapshot(&transaction)?;
    require(before.configuration == put(cfg), "original configuration mismatch")?;
    let raw = before.raw();
    fs::write(directory.join("locked-before.raw"), &raw)?;
    let request = make_request(before.journal, cfg, statement, &raw);
    let mut owner = TracedOwner {
        inner: NodeGenerationOwnerV2::new(node, runtime)?, calls: vec![],
    };
    let (packet, make_calls) = drive_make(library, request, &mut owner, directory)?;
    let calls = std::mem::take(&mut owner.calls);
    drop(owner);
    require(&packet[..4] == b"GPM0", "native make result marker")?;
    let mode = le32(&packet, 4);
    let id: Hash = packet[8..40].try_into()?;
    let n = usize::try_from(le32(&packet, 152))?;
    require(packet.len() == 156 + n && mode <= 1, "native make result framing")?;
    require(packet[40..72] == before.journal && le64(&packet, 72) == before.sequence
            && packet[80..112] == before.root, "native make old physical head binding")?;
    let next_count = le64(&packet, 112);
    let next_root: Hash = packet[120..152].try_into()?;
    let mut proposed = before.clone();
    let payload = if mode == 1 {
        require(n == 866 && next_count == before.sequence.checked_add(1).unwrap(),
                "native append transport extent")?;
        let value = packet[156..].to_vec();
        proposed.rows.push(Row { sequence: next_count, payload: value.clone(), root: next_root });
        proposed.sequence = next_count;
        proposed.root = next_root;
        Some(value)
    } else {
        require(n == 0 && next_count == before.sequence && next_root == before.root,
                "native Replay changed the old head")?;
        None
    };
    // Native replay rechecks the proposed exact bytes after the real claim,
    // before any insert. This includes original State::apply admission in HIA.
    let mut history_calls = 0;
    let precommit = validate_history(library, cfg, id, &proposed, &directory.join("precommit-hia"))?;
    history_calls += 1;
    if let Some(event) = &payload {
        require(transaction.execute(
            "INSERT INTO native_generation_events_v2 VALUES(?1,?2,?3)",
            params![next_count, event, next_root.as_slice()])? == 1,
            "actual native event insert")?;
        require(transaction.execute(
            "UPDATE native_generation_meta_v2 SET sequence=?1,root=?2 WHERE singleton=1 AND sequence=?3 AND root=?4",
            params![next_count, next_root.as_slice(), before.sequence, before.root.as_slice()])? == 1,
            "actual old-head CAS")?;
    }
    require(snapshot(&transaction)?.raw() == proposed.raw(), "actual in-transaction readback")?;
    transaction.commit()?;
    let read = connection.unchecked_transaction()?;
    let after = snapshot(&read)?;
    require(after.raw() == proposed.raw(), "actual normal committed readback")?;
    let postcommit = validate_history(library, cfg, id, &after, &directory.join("postcommit-hia"))?;
    history_calls += 1;
    read.commit()?;
    require(postcommit == precommit, "native before/after readback differs")?;
    fs::write(directory.join("committed-after.raw"), after.raw())?;
    drop(connection);
    let body = postcommit[112..].to_vec();
    fs::write(directory.join("native-readback.body"), &body)?;
    save_json(&directory.join("summary.json"), &json!({
        "id":hex::encode(id),"mode":mode,"make_calls":make_calls,"owner_calls":calls,
        "old_sequence":before.sequence,"new_sequence":after.sequence,
        "body":identity(&body),"event":payload.as_ref().map(|v| identity(v)),
        "same_immediate_transaction":true,"rust_physical_transport_migrated":false,
    }))?;
    Ok(Outcome { id, mode, body, payload, calls, make_calls, history_calls, before, after })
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
    let id = store.prepare(&mut owner, statement.clone())?;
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
        "mode_from_native":candidate.mode,
        "mode_from_original_public_journal_delta":reference.mode,
        "native_make_calls":candidate.make_calls, "actual_owner_actions":actions(&candidate.calls),
        "statement_borsh":identity(&put(statement)),
        "whole_public_body":identity(&candidate.body), "all_nine_fields_equal":true,
        "actual_public_prepare":true, "actual_node_owner":true,
        "node_owner_migrated":false, "physical_carrier_migrated":false,
        "event_clock_comparison":"each raw event binds its own actual CLOCK_MONOTONIC observation",
    }))
}
fn main() -> AnyResult<()> {
    let arguments: Vec<_> = env::args_os().collect();
    require(arguments.len() == 6, "usage: DRIVER MAKE_SO MAKE_SHA HISTORY_SO HISTORY_SHA FRESH_OUTPUT")?;
    let library_path = PathBuf::from(&arguments[1]);
    let expected = arguments[2].to_str().ok_or_else(|| io::Error::other("native SHA256"))?;
    let history_path = PathBuf::from(&arguments[3]);
    let history_sha = arguments[4].to_str().ok_or_else(|| io::Error::other("history SHA256"))?;
    let output = PathBuf::from(&arguments[5]);
    require(output.is_absolute() && !output.exists(), "absolute fresh owned fixture root")?;
    fs::create_dir(&output)?;
    fs::set_permissions(&output, fs::Permissions::from_mode(0o700))?;
    let library = Library::new(&library_path, expected, &history_path, history_sha)?;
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
            &library, &mut node, &mut runtime, &native_database, &cfg,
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
    let native_make_calls:usize = candidate.iter().map(|v| v.make_calls).sum();
    let report = json!({
        "schema":"trnm.generation-prepare-make-normal.v10",
        "result":"NORMAL_CORE_PASS","cases":comparisons,
        "native_make_calls":native_make_calls,
        "native_complete_history_validation_calls":candidate.iter().map(|v| v.history_calls).sum::<usize>(),
        "actual_original_public_prepare_calls":original.len(),
        "actual_node_owner_calls":candidate.iter().map(|v| v.calls.len()).sum::<usize>(),
        "actual_original_owner_calls":original.iter().map(|v| v.calls.len()).sum::<usize>(),
        "clock_domain":hex::encode(runtime.domain), "clock_source":"Linux CLOCK_MONOTONIC",
        "proof_callbacks_executed":runtime.unexpected_proof_calls,
        "candidate_calls_completed_before_original_prepare":true,
        "source_closed_replay_uses_real_native_task_cancel":true,
        "core_uses_true_same_write_lock_in_this_normal_transport":true,
        "hia_prepare_make_core":true,
        "rust_node_owner_and_sqlite_transport_retained":true,
        "production_activation":false,"live_v3_recovery_fence_qualified":false,
    });
    save_json(&output.join("result.json"), &report)?;
    println!("{}", serde_json::to_string(&report)?);
    Ok(())
}
