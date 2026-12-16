#![recursion_limit = "256"]
//! Actual native V29 mutations, independent original V3 public oracle,
//! real SQLite journals and the real durable Witness over UnixStream pairs.
//! Clock, entropy, transport and release are fixed native V26 functions.
//! Actual Node clock/funding/claims remain borrowed capabilities. No oracle result or host
//! business decision is passed to the native mutation state machine.
use borsh::BorshSerialize;
use rusqlite::Connection;
use serde_json::{Value, json};
use std::{
    env,
    ffi::{CStr, CString},
    fs,
    io::{self, Read, Write},
    os::{
        fd::{AsRawFd, FromRawFd},
        unix::fs::PermissionsExt,
    },
    path::{Path, PathBuf},
};
use trnm_crypto_primitives::{pq_auth::PqNativeSigningKey, sign_hex, signing_key_from_hex};
use trnm_mvcc_fee::continuity_v1;
use trnm_pon_node::{
    Node, NodeGenerationOwnerV2, NodeGenerationOwnerV3, OwnedFullGenerationV2,
    OwnedGenerationRuntimeV2, OwnedVerifierRunV2, Settings, development_public,
};
use trnm_protocol::pon_wire::{Envelope, hash};
use trnm_service_settlement::native_budget::{
    NativeBudgetErrorV1, NativeFundingObservationV1, NativeFundingOwnerV1, NativeFundingSourceV1,
    NativePaymentObservationV1, NativePaymentQueryV1,
};
use trnm_service_settlement::native_generation_budget_v2::{
    ClockCheckpointV2, ConfigurationV2, GenerationEvidenceV2, GenerationLaneV2,
    GenerationReadbackV2, GenerationResourcesV2, GenerationStatementV2, Hash,
    IndependentFullVerdictV2, NativeGenerationOwnerV2, NativeGenerationStoreV2, OriginalDeadlineV2,
    ProviderJobV2, Result as OwnerResult, sha256,
};

use std::{
    os::unix::net::UnixStream,
    sync::{Arc, Mutex, mpsc},
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};
use trnm_pon_node::pq_rollback_witness::{
    Checkpoint, ConnectedWitnessTransport, DurableWitness, MAX_EXCHANGE, WitnessBinding,
    WitnessClient, WitnessTransport,
};
use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;
use zeroize::Zeroizing;

type AnyResult<T> = Result<T, Box<dyn std::error::Error>>;

fn require(ok: bool, message: &str) -> AnyResult<()> {
    if ok {
        Ok(())
    } else {
        Err(io::Error::other(message).into())
    }
}
fn put<T: BorshSerialize>(v: &T) -> Vec<u8> {
    borsh::to_vec(v).unwrap()
}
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
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)?;
    serde_json::to_writer_pretty(&mut file, value)?;
    file.write_all(b"\n")?;
    Ok(())
}
fn clock_now() -> OwnerResult<u64> {
    let mut ts = libc::timespec {
        tv_sec: 0,
        tv_nsec: 0,
    };
    if unsafe { libc::clock_gettime(libc::CLOCK_MONOTONIC, &mut ts) } != 0 {
        return Err(NativeBudgetErrorV1::Owner(
            io::Error::last_os_error().to_string(),
        ));
    }
    let seconds = u64::try_from(ts.tv_sec)
        .map_err(|_| NativeBudgetErrorV1::Invalid("PREPARE_CLOCK_SECONDS"))?;
    let nanos = u64::try_from(ts.tv_nsec)
        .map_err(|_| NativeBudgetErrorV1::Invalid("PREPARE_CLOCK_NANOS"))?;
    if nanos >= 1_000_000_000 {
        return Err(NativeBudgetErrorV1::Invalid("PREPARE_CLOCK_NANOS"));
    }
    seconds
        .checked_mul(1_000_000_000)
        .and_then(|v| v.checked_add(nanos))
        .ok_or(NativeBudgetErrorV1::Invalid("PREPARE_CLOCK_OVERFLOW"))
}
struct ClockRuntime {
    domain: Hash,
    unexpected_proof_calls: usize,
    clocks: Arc<Mutex<Vec<ClockCheckpointV2>>>,
    fail_next_clock: Arc<std::sync::atomic::AtomicBool>,
    failed_clocks: Arc<std::sync::atomic::AtomicUsize>,
}
impl ClockRuntime {
    fn new() -> AnyResult<Self> {
        let boot = fs::read("/proc/sys/kernel/random/boot_id")?;
        require(
            !boot.is_empty() && boot.len() < 128,
            "actual Linux boot clock identity",
        )?;
        let mut framed = b"trnm-hia-prepare-v10-qualification-CLOCK_MONOTONIC\0".to_vec();
        framed.extend(boot);
        Ok(Self {
            domain: sha256(&framed),
            unexpected_proof_calls: 0,
            clocks: Arc::new(Mutex::new(Vec::new())),
            fail_next_clock: Arc::new(std::sync::atomic::AtomicBool::new(false)),
            failed_clocks: Arc::new(std::sync::atomic::AtomicUsize::new(0)),
        })
    }
}
impl OwnedGenerationRuntimeV2 for ClockRuntime {
    fn clock_checkpoint(&mut self) -> OwnerResult<ClockCheckpointV2> {
        if self
            .fail_next_clock
            .swap(false, std::sync::atomic::Ordering::SeqCst)
        {
            self.failed_clocks
                .fetch_add(1, std::sync::atomic::Ordering::SeqCst);
            return Err(NativeBudgetErrorV1::Owner(
                "EXPLICIT_MUTATION_CLOCK_FAILURE".into(),
            ));
        }
        let observed = ClockCheckpointV2 {
            clock_domain: self.domain,
            now_ns: clock_now()?,
        };
        self.clocks.lock().unwrap().push(observed.clone());
        Ok(observed)
    }
    fn reconcile_fresh_execution(
        &mut self,
        _: &GenerationStatementV2,
        _: &ProviderJobV2,
        _: &GenerationEvidenceV2<'_>,
    ) -> OwnerResult<OwnedFullGenerationV2> {
        self.unexpected_proof_calls += 1;
        Err(NativeBudgetErrorV1::Invalid(
            "PREPARE_ONLY_RUNTIME_HAS_NO_PROOF_EXECUTOR",
        ))
    }
    fn run_independent_verifier(
        &mut self,
        _: &GenerationStatementV2,
        _: &GenerationEvidenceV2<'_>,
    ) -> OwnerResult<OwnedVerifierRunV2> {
        self.unexpected_proof_calls += 1;
        Err(NativeBudgetErrorV1::Invalid(
            "PREPARE_ONLY_RUNTIME_HAS_NO_PROOF_VERIFIER",
        ))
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
    out.extend(
        u32::try_from(payload.as_ref().map_or(0, Vec::len))
            .unwrap()
            .to_le_bytes(),
    );
    if let Some(bytes) = payload {
        out.extend(bytes);
    }
    out
}
struct TracedOwner<'a> {
    inner: NodeGenerationOwnerV2<'a, ClockRuntime>,
    calls: Vec<Value>,
}
impl NativeFundingOwnerV1 for TracedOwner<'_> {
    fn observe_funding(
        &mut self,
        source: NativeFundingSourceV1,
    ) -> OwnerResult<NativeFundingObservationV1> {
        let answer = self.inner.observe_funding(source);
        match &answer {
            Ok(value) => self.calls.push(json!({
                "action":2, "request":hex::encode(put(&source)),
                "response":hex::encode(funding_wire(value)),
                "original_value":value.row,
            })),
            Err(e) => self
                .calls
                .push(json!({"action":2,"error":format!("{e:?}")})),
        }
        answer
    }
    fn observe_payment(
        &mut self,
        q: &NativePaymentQueryV1,
    ) -> OwnerResult<NativePaymentObservationV1> {
        self.inner.observe_payment(q)
    }
}
impl NativeGenerationOwnerV2 for TracedOwner<'_> {
    fn claim_generation_task(
        &mut self,
        s: &GenerationStatementV2,
        journal: Hash,
    ) -> OwnerResult<()> {
        let answer = self.inner.claim_generation_task(s, journal);
        let mut request = put(s);
        request.extend(journal);
        match &answer {
            Ok(()) => self.calls.push(json!({
                "action":3, "request":hex::encode(request),
                "response":hex::encode(0u64.to_le_bytes()),
            })),
            Err(e) => self
                .calls
                .push(json!({"action":3,"request":hex::encode(request),"error":format!("{e:?}")})),
        }
        answer
    }
    fn clock_checkpoint(&mut self) -> OwnerResult<ClockCheckpointV2> {
        let answer = self.inner.clock_checkpoint();
        match &answer {
            Ok(value) => {
                let mut response = 0u64.to_le_bytes().to_vec();
                response.extend(put(value));
                self.calls
                    .push(json!({"action":1,"request":"","response":hex::encode(response)}));
            }
            Err(e) => self
                .calls
                .push(json!({"action":1,"error":format!("{e:?}")})),
        }
        answer
    }
    fn verify_full_generation(
        &mut self,
        s: &GenerationStatementV2,
        j: &ProviderJobV2,
        e: &GenerationEvidenceV2<'_>,
    ) -> OwnerResult<IndependentFullVerdictV2> {
        self.inner.verify_full_generation(s, j, e)
    }
    fn check_settlement_wire(
        &mut self,
        s: &GenerationStatementV2,
        exact: &[u8],
    ) -> OwnerResult<NativePaymentQueryV1> {
        self.inner.check_settlement_wire(s, exact)
    }
}

fn typed_statement(s: &GenerationStatementV2) -> Vec<u8> {
    let mut out = match s.lane {
        GenerationLaneV2::FullW1ProofGeneration => 0u64.to_le_bytes().to_vec(),
    };
    for value in [
        &s.task,
        &s.owner,
        &s.provider,
        &s.input_sha256,
        &s.header_sha256,
        &s.expected_artifacts_sha256,
        &s.expected_journal_sha256,
        &s.expected_work_id,
    ] {
        out.extend(value);
    }
    for value in s.image_id {
        out.extend(u64::from(value).to_le_bytes());
    }
    for value in [
        &s.guest_sha256,
        &s.verifier_binary_sha256,
        &s.execution_source_commitment,
        &s.original_deadline.clock_domain,
    ] {
        out.extend(value);
    }
    for value in [
        s.original_deadline.winner_ns,
        s.original_deadline.deadline_ns,
        s.chain_deadline,
    ] {
        out.extend(value.to_le_bytes());
    }
    for value in [
        &s.provider_namespace,
        &s.provider_operation,
        &s.request_digest,
    ] {
        out.extend(value);
    }
    for value in [
        s.resource_cap.cpu_ns,
        s.resource_cap.gpu_ns,
        s.resource_cap.memory_peak_upper_bound_bytes,
        s.resource_cap.receipt_bytes,
    ] {
        out.extend(value.to_le_bytes());
    }
    assert_eq!(out.len(), 608);
    out
}
fn make_request(
    journal: Hash,
    cfg: &ConfigurationV2,
    s: &GenerationStatementV2,
    database: &Path,
) -> AnyResult<Vec<u8>> {
    use std::os::unix::ffi::OsStrExt;
    let path = database.as_os_str().as_bytes();
    require(
        database.is_absolute() && (1..=512).contains(&path.len()) && !path.contains(&0),
        "bounded absolute owned fixture path",
    )?;
    let mut out = b"GP12".to_vec();
    out.extend(1u32.to_le_bytes());
    out.extend(journal);
    out.extend(put(cfg));
    out.extend(0u32.to_le_bytes());
    out.extend(typed_statement(s));
    out.extend(u32::try_from(path.len())?.to_le_bytes());
    assert_eq!(out.len(), 756);
    out.extend(path);
    Ok(out)
}

#[derive(Clone)]
struct Row {
    sequence: u64,
    payload: Vec<u8>,
    root: Hash,
}
#[derive(Clone)]
struct Snapshot {
    journal: Hash,
    configuration: Vec<u8>,
    sequence: u64,
    root: Hash,
    rows: Vec<Row>,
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
    require(
        journal.len() == 32 && config.len() == 100 && root.len() == 32,
        "owned normal snapshot metadata extent",
    )?;
    let mut query = connection.prepare(
        "SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence",
    )?;
    let mut cursor = query.query([])?;
    let mut rows = Vec::new();
    while let Some(row) = cursor.next()? {
        let number: u64 = row.get(0)?;
        let payload: Vec<u8> = row.get(1)?;
        let root: Vec<u8> = row.get(2)?;
        require(
            root.len() == 32 && !payload.is_empty() && payload.len() <= 16384,
            "owned normal snapshot row extent",
        )?;
        rows.push(Row {
            sequence: number,
            payload,
            root: root.try_into().unwrap(),
        });
    }
    let answer = Snapshot {
        journal: journal.try_into().unwrap(),
        configuration: config,
        sequence,
        root: root.try_into().unwrap(),
        rows,
    };
    require(
        answer.raw().len() <= 1044480,
        "owned normal snapshot capture bound",
    )?;
    Ok(answer)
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
fn public(who: u64) -> Hash {
    development_public(who).unwrap()
}
fn settings() -> Settings {
    Settings::development_with_profiles(
        Some(1),
        "native-public-evaluation-dev-v1",
        continuity_v1::PROFILE,
    )
    .unwrap()
}
fn signed(s: &Settings, sender: u64, nonce: u64, tag: u8, payload: Vec<u8>) -> Vec<u8> {
    let mut transaction = Envelope {
        network: s.network(),
        sender: public(sender),
        nonce,
        expiry: 2000,
        fee_limit: 1_000_000,
        tag,
        payload,
        signature: [0; 64],
    };
    let material = hash(b"DEV-ONLY-KEY", &[&sender.to_le_bytes()]);
    let key = signing_key_from_hex(&hex::encode(material)).unwrap();
    transaction.signature = hex::decode(sign_hex(&key, &transaction.signing_digest().unwrap()))
        .unwrap()
        .try_into()
        .unwrap();
    transaction.encode().unwrap()
}
fn reserve(s: &Settings, nonce: u64) -> (Hash, Vec<u8>) {
    let task = hash(
        b"task-instance-v3",
        &[
            &s.network(),
            &s.parameters(),
            &public(0),
            &nonce.to_le_bytes(),
            &public(1),
            &1000u64.to_le_bytes(),
            &20u64.to_le_bytes(),
        ],
    );
    let mut payload = task.to_vec();
    payload.extend(public(1));
    payload.extend(1000u64.to_le_bytes());
    payload.extend(20u64.to_le_bytes());
    (task, signed(s, 0, nonce, 2, payload))
}
fn mine(node: &mut Node, transactions: Vec<Vec<u8>>) -> AnyResult<Hash> {
    let parent = node.active()?.0;
    let height = node.parent_height(parent)?.checked_add(1).unwrap();
    let proposal =
        node.make_consensus_maintenance(parent, transactions, public(3), 1 + height * 10, 4096)?;
    let block = node.admit(&proposal, 100_000)?;
    node.activate(block)?;
    Ok(block)
}
fn statement(task: Hash, index: u8, domain: Hash, winner: u64) -> GenerationStatementV2 {
    GenerationStatementV2 {
        lane: GenerationLaneV2::FullW1ProofGeneration,
        task,
        owner: public(0),
        provider: public(1),
        input_sha256: [1 + index; 32],
        header_sha256: sha256(b"PREPARE-NORMAL-HEADER"),
        expected_artifacts_sha256: sha256(&[2 + index; 64]),
        expected_journal_sha256: [3 + index; 32],
        expected_work_id: [4 + index; 32],
        image_id: if index == 2 {
            [0, 17, 65535, 1_000_000, 1, 2, 3, 4_000_000_000]
        } else {
            [5; 8]
        },
        guest_sha256: [6 + index; 32],
        verifier_binary_sha256: [7 + index; 32],
        execution_source_commitment: [8 + index; 32],
        original_deadline: OriginalDeadlineV2 {
            clock_domain: domain,
            winner_ns: winner,
            deadline_ns: winner + 600_000_000_000,
        },
        chain_deadline: 20,
        provider_namespace: [10; 32],
        provider_operation: [11 + index; 32],
        request_digest: [12 + index; 32],
        resource_cap: GenerationResourcesV2 {
            cpu_ns: if index == 2 { 1 << 40 } else { 1000 },
            gpu_ns: if index == 2 { 1 << 35 } else { 0 },
            memory_peak_upper_bound_bytes: if index == 2 { 1 << 36 } else { 8192 },
            receipt_bytes: 65536,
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
    let funded =
        node.native_funding_observation(NativeFundingSourceV1::Task(statements[1].task))?;
    require(
        funded.row.as_ref().unwrap()["status"] == "receipt",
        "actual receipt fixture",
    )?;
    drop(node);
    Ok(())
}
fn clone_generation(source: &Path, target: &Path) -> AnyResult<()> {
    require(!target.exists(), "fresh generation clone")?;
    let connection = Connection::open(source)?;
    connection.execute("VACUUM INTO ?1", [target.to_str().unwrap()])?;
    Ok(())
}
fn key(seed: u8) -> PqNativeSigningKey {
    let seed = Zeroizing::new([seed; 32]);
    let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
    let id = ml_dsa_65_key_id_from_spki(&spki).unwrap();
    PqNativeSigningKey::from_owned_seed(seed, id).unwrap()
}
struct LoggedTransport {
    inner: ConnectedWitnessTransport,
    start: mpsc::Sender<Instant>,
    label: String,
    transcript: Arc<Mutex<Vec<Value>>>,
}
impl WitnessTransport for LoggedTransport {
    fn exchange(&mut self, request: &[u8], until: Instant) -> trnm_pon_node::Result<Vec<u8>> {
        self.start
            .send(until)
            .map_err(|_| trnm_pon_node::Error::from("V11_SERVICE_THREAD_CLOSED"))?;
        let began = Instant::now();
        let answer = self.inner.exchange(request, until);
        let row = match &answer {
            Ok(reply) => {
                json!({"client":self.label,"request":hex::encode(request),"reply":hex::encode(reply),
                             "seconds":began.elapsed().as_secs_f64(),"actual_unix_stream":true})
            }
            Err(error) => {
                json!({"client":self.label,"request":hex::encode(request),"error":error.to_string(),
                              "seconds":began.elapsed().as_secs_f64(),"actual_unix_stream":true})
            }
        };
        self.transcript.lock().unwrap().push(row);
        answer
    }
}
struct External {
    path: PathBuf,
    context: [u8; 64],
    pin: [u8; 64],
    service: Option<Arc<Mutex<DurableWitness>>>,
    workers: Vec<JoinHandle<Result<usize, String>>>,
    transcript: Arc<Mutex<Vec<Value>>>,
    completed_service_exchanges: usize,
    provider_closes: Arc<Mutex<Vec<Value>>>,
    mutation_script: Option<Arc<Mutex<MutationScript>>>,
}
impl External {
    fn binding(&self) -> AnyResult<WitnessBinding> {
        let b = WitnessBinding::generation_v3(
            self.context,
            1,
            key(73).public_spki(),
            key(74).public_spki(),
        )?;
        require(
            b.id() == self.pin,
            "independently captured witness binding pin changed",
        )?;
        Ok(b)
    }
    fn new(path: &Path, context: [u8; 64], initial: Checkpoint) -> AnyResult<Self> {
        let binding = WitnessBinding::generation_v3(
            context,
            1,
            key(73).public_spki(),
            key(74).public_spki(),
        )?;
        let pin = binding.id();
        let service = DurableWitness::register_new(path, binding, initial, key(73))?;
        Ok(Self {
            path: path.to_path_buf(),
            context,
            pin,
            service: Some(Arc::new(Mutex::new(service))),
            workers: Vec::new(),
            transcript: Arc::new(Mutex::new(Vec::new())),
            completed_service_exchanges: 0,
            provider_closes: Arc::new(Mutex::new(Vec::new())),
            mutation_script: None,
        })
    }

    fn transport(&mut self, label: &str) -> AnyResult<Box<dyn WitnessTransport>> {
        if self.mutation_script.is_some() {
            let stream = self.scripted_stream(label)?;
            return Ok(Box::new(MutationLoggedTransport {
                inner: ConnectedWitnessTransport::new(stream),
                label: label.into(),
                transcript: self.transcript.clone(),
            }));
        }
        let (client, mut server) = UnixStream::pair()?;
        let (send, receive) = mpsc::channel::<Instant>();
        let service = self.service.as_ref().unwrap().clone();
        self.workers.push(thread::spawn(move || {
            let mut count = 0;
            while let Ok(until) = receive.recv() {
                service
                    .lock()
                    .map_err(|e| e.to_string())?
                    .serve_one(&mut server, until)
                    .map_err(|e| e.to_string())?;
                count += 1;
            }
            Ok(count)
        }));
        let transport = LoggedTransport {
            inner: ConnectedWitnessTransport::new(client),
            start: send,
            label: label.into(),
            transcript: self.transcript.clone(),
        };
        Ok(Box::new(transport))
    }
    fn native_transport(&mut self, label: &str) -> AnyResult<UnixStream> {
        if self.mutation_script.is_some() {
            return self.scripted_stream(label);
        }
        let expected = match label {
            "native-hot" => 7,
            "native-cold" => 3,
            _ => return Err(io::Error::other("unknown ordinary native fixture owner").into()),
        };
        let (client, mut server) = UnixStream::pair()?;
        let service = self.service.as_ref().unwrap().clone();
        let closes = self.provider_closes.clone();
        let label = label.to_owned();
        self.workers.push(thread::spawn(move || {
            let mut count = 0;
            while count < expected {
                // Independent peer supervision only. The client receives no
                // relaxed deadline: V16 supplies its original 250 ms to V26.
                // Wait before taking the shared authority lock, so a dormant
                // Advance connection cannot obstruct the active Current peer.
                let until = Instant::now() + Duration::from_secs(5);
                loop {
                    if Instant::now() >= until {
                        return Err("independent service readiness supervision expired".into());
                    }
                    let mut poll = libc::pollfd {
                        fd: server.as_raw_fd(), events: libc::POLLIN, revents: 0,
                    };
                    let code = unsafe { libc::poll(&mut poll, 1, 50) };
                    if code < 0 {
                        let error = io::Error::last_os_error();
                        if error.kind() == io::ErrorKind::Interrupted { continue; }
                        return Err(error.to_string());
                    }
                    if code > 0 { break; }
                }
                service.lock().map_err(|e| e.to_string())?
                    .serve_one(&mut server, Instant::now() + Duration::from_secs(5))
                    .map_err(|e| e.to_string())?;
                count += 1;
            }
            // V25 first releases its native provider duplicate. The fixture
            // then closes the independently retained caller descriptor. EOF
            // proves there is no remaining duplicate keeping this peer open.
            server.set_read_timeout(Some(Duration::from_secs(5))).map_err(|e| e.to_string())?;
            let mut byte = [0u8; 1];
            let bytes = server.read(&mut byte).map_err(|e| e.to_string())?;
            if bytes != 0 { return Err("unexpected exchange after the ordinary roster".into()); }
            closes.lock().map_err(|e| e.to_string())?.push(json!({
                "client": label, "actual_service_exchanges": count, "peer_eof_after_owner_and_caller_close": true
            }));
            Ok(count)
        }));
        Ok(client)
    }
    fn client(&mut self, label: &str) -> AnyResult<WitnessClient> {
        let transport = self.transport(label)?;
        Ok(WitnessClient::new(self.binding()?, key(74), transport)?)
    }
    fn finish_workers(&mut self) -> AnyResult<()> {
        for worker in self.workers.drain(..) {
            let n = worker
                .join()
                .map_err(|_| io::Error::other("actual witness thread panicked"))?
                .map_err(io::Error::other)?;
            self.completed_service_exchanges += n;
        }
        Ok(())
    }
    fn reopen(&mut self, retained: Checkpoint) -> AnyResult<()> {
        require(
            self.workers.is_empty(),
            "connections must close before cold reopen",
        )?;
        let service = self.service.take().unwrap();
        let service = Arc::try_unwrap(service)
            .map_err(|_| io::Error::other("live witness alias"))?
            .into_inner()
            .map_err(|_| io::Error::other("witness mutex poisoned"))?;
        drop(service);
        self.service = Some(Arc::new(Mutex::new(DurableWitness::open_existing(
            &self.path,
            self.binding()?,
            retained,
            key(73),
        )?)));
        Ok(())
    }
}

fn durable_state(path: &Path) -> AnyResult<Value> {
    let db = rusqlite::Connection::open_with_flags(
        path,
        rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY | rusqlite::OpenFlags::SQLITE_OPEN_NO_MUTEX,
    )?;
    let value = db.query_row(
        "SELECT singleton,binding,sequence,root,previous_sequence,previous_root FROM witness_v1",
        [],
        |r| {
            Ok(json!({"singleton":r.get::<_,i64>(0)?,
            "binding":hex::encode(r.get::<_,Vec<u8>>(1)?),"sequence":r.get::<_,i64>(2)?,
            "root":hex::encode(r.get::<_,Vec<u8>>(3)?),"previous_sequence":r.get::<_,i64>(4)?,
            "previous_root":hex::encode(r.get::<_,Vec<u8>>(5)?)}))
        },
    )?;
    require(
        db.query_row("SELECT count(*) FROM witness_v1", [], |r| {
            r.get::<_, i64>(0)
        })? == 1,
        "complete actual singleton table",
    )?;
    db.close().map_err(|(_, e)| e)?;
    Ok(value)
}

fn fixture_descriptors(path: &Path) -> AnyResult<Vec<(String, String)>> {
    let names: Vec<_> = ["", "-wal", "-shm", "-journal"]
        .iter()
        .map(|s| format!("{}{s}", path.display()))
        .collect();
    let mut found = Vec::new();
    for entry in fs::read_dir("/proc/self/fd")? {
        let entry = entry?;
        if let Ok(target) = fs::read_link(entry.path()) {
            let text = target.to_string_lossy().into_owned();
            if names.contains(&text) {
                found.push((entry.file_name().to_string_lossy().into_owned(), text));
            }
        }
    }
    found.sort();
    Ok(found)
}
struct NodeBridge<'a, 'b> {
    owner: &'a mut TracedOwner<'b>,
    directory: PathBuf,
    trace: Option<PathBuf>,
    observations: Vec<Value>,
    errors: Vec<String>,
    flow: Arc<Mutex<Vec<Value>>>,
}
fn actual_node_reply(
    bridge: &mut NodeBridge<'_, '_>,
    action: u64,
    request: &[u8],
) -> AnyResult<Vec<u8>> {
    bridge
        .flow
        .lock()
        .unwrap()
        .push(json!({"kind":"node", "action":action}));
    let index = bridge.observations.len();
    let prefix = bridge.trace.as_ref().map(fs::read).transpose()?;
    let response: AnyResult<Vec<u8>> = match action {
        1 => {
            require(request.is_empty(), "actual clock request extent")?;
            bridge
                .owner
                .clock_checkpoint()
                .map(|clock| {
                    let mut bytes = 0u64.to_le_bytes().to_vec();
                    bytes.extend(put(&clock));
                    bytes
                })
                .map_err(Into::into)
        }
        2 => {
            require(request.len() == 33, "actual funding request extent")?;
            let source: NativeFundingSourceV1 = borsh::from_slice(request)?;
            bridge
                .owner
                .observe_funding(source)
                .map(|value| funding_wire(&value))
                .map_err(Into::into)
        }
        3 => {
            require(request.len() == 601, "actual claim request extent")?;
            let statement: GenerationStatementV2 = borsh::from_slice(&request[..569])?;
            let journal: Hash = request[569..].try_into()?;
            bridge
                .owner
                .claim_generation_task(&statement, journal)
                .map(|()| 0u64.to_le_bytes().to_vec())
                .map_err(Into::into)
        }
        _ => Err(io::Error::other("unknown actual Node callback").into()),
    };
    let after = bridge.trace.as_ref().map(fs::read).transpose()?;
    if let Some(raw) = &prefix {
        fs::write(
            bridge
                .directory
                .join(format!("node-{index:02}.provider-prefix.raw")),
            raw,
        )?;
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
    context: *mut libc::c_void,
    action: u64,
    request: *const u8,
    length: u64,
    response: *mut u8,
    capacity: u64,
) -> u64 {
    if context.is_null()
        || request.is_null()
        || response.is_null()
        || length > 601
        || capacity < 8
        || capacity > 1045240
    {
        return 0;
    }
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
            bridge
                .errors
                .push("actual Node callback unwound".to_owned());
            1u64.to_le_bytes().to_vec()
        }
    };
    if bytes.len() < 8 || bytes.len() as u64 > capacity {
        return 0;
    }
    unsafe {
        std::ptr::copy_nonoverlapping(bytes.as_ptr(), response, bytes.len());
    }
    bytes.len() as u64
}

#[repr(C)]
struct PqResult {
    status: u64,
    value: *mut libc::c_void,
}
type AuditFn = unsafe extern "C" fn(*mut libc::c_void, u64, *const u8, usize, *const u8, usize);
type NodeFn = unsafe extern "C" fn(*mut libc::c_void, u64, *const u8, u64, *mut u8, u64) -> u64;
type GetFn = unsafe extern "C" fn(*mut libc::c_void) -> u64;
type SeedFn = unsafe extern "C" fn(*const u8, usize) -> PqResult;
type SigningFn = unsafe extern "C" fn(*mut libc::c_void, *const u8) -> PqResult;
#[repr(C)]
struct OwnedInputs {
    signing: *mut libc::c_void,
    fd: i32,
    reserved: u32,
    audit: Option<AuditFn>,
    audit_context: *mut libc::c_void,
}
const _: () = {
    assert!(std::mem::size_of::<OwnedInputs>() == 32);
    assert!(std::mem::offset_of!(OwnedInputs, signing) == 0);
    assert!(std::mem::offset_of!(OwnedInputs, fd) == 8);
    assert!(std::mem::offset_of!(OwnedInputs, reserved) == 12);
    assert!(std::mem::offset_of!(OwnedInputs, audit) == 16);
    assert!(std::mem::offset_of!(OwnedInputs, audit_context) == 24);
};
type NewFn = unsafe extern "C" fn(
    *const u8,
    usize,
    *const u8,
    *const u8,
    *const u8,
    *const OwnedInputs,
) -> PqResult;
type PrepareFn = unsafe extern "C" fn(
    *mut libc::c_void,
    *const u8,
    usize,
    *mut u8,
    usize,
    *mut libc::c_void,
    NodeFn,
) -> u64;
type CheckpointFn = unsafe extern "C" fn(
    *const u8,
    usize,
    *mut u8,
    usize,
    Option<AuditFn>,
    *mut libc::c_void,
) -> u64;

struct AuditCapture {
    event: u64,
    raw: Vec<u8>,
    state: Vec<u8>,
}
struct Audit {
    captures: Vec<AuditCapture>,
    problem: Option<String>,
    flow: Arc<Mutex<Vec<Value>>>,
}
impl Audit {
    fn new(flow: Arc<Mutex<Vec<Value>>>) -> Self {
        Self {
            captures: Vec::new(),
            problem: None,
            flow,
        }
    }
    fn clear(&mut self) {
        self.captures.clear();
        self.problem = None;
    }
    fn retain(&self, directory: &Path) -> AnyResult<Vec<Value>> {
        save_json(
            &directory.join("audit-problem.json"),
            &json!({"problem":self.problem}),
        )?;
        let mut rows = Vec::new();
        for (index, cap) in self.captures.iter().enumerate() {
            let name = format!("audit-{index:03}-{}", cap.event);
            fs::write(directory.join(format!("{name}.raw")), &cap.raw)?;
            fs::write(directory.join(format!("{name}.state.raw")), &cap.state)?;
            let mut row = json!({"event":cap.event, "raw_file":format!("{name}.raw"),
                "state_file":format!("{name}.state.raw"), "raw":identity(&cap.raw),
                "state":identity(&cap.state), "phase":le64(&cap.state,0),
                "action":le64(&cap.state,8), "publication_bytes":le64(&cap.state,24),
                "status":le64(&cap.state,32)});
            if [1010, 1011, 1020, 1021, 1030].contains(&cap.event) {
                row["last_verified"] = json!(hex::encode(&cap.state[256..328]));
                row["has_last_verified"] = json!(le64(&cap.state, 56));
            }
            if cap.event == 61 {
                row["checkpoint"] = json!(hex::encode(&cap.raw));
            }
            rows.push(row);
        }
        save_json(&directory.join("audit.json"), &json!(rows))?;
        require(self.problem.is_none(), "actual native audit borrow failed")?;
        Ok(rows)
    }
    fn authenticated_point(&self) -> AnyResult<Checkpoint> {
        let capture = self
            .captures
            .iter()
            .rev()
            .find(|cap| {
                cap.event == 1011
                    && le64(&cap.state, 0) == 0
                    && le64(&cap.state, 32) == 0
                    && le64(&cap.state, 56) == 1
            })
            .ok_or_else(|| io::Error::other("actual native authenticated point missing"))?;
        point_from_wire(&capture.state[256..328])
    }
}
unsafe extern "C" fn audit_callback(
    context: *mut libc::c_void,
    event: u64,
    raw: *const u8,
    n: usize,
    state: *const u8,
    sn: usize,
) {
    if context.is_null() {
        return;
    }
    let audit = unsafe { &mut *context.cast::<Audit>() };
    let shape = if [1010, 1011, 1020, 1021, 1030].contains(&event) {
        n <= 4096 && sn == 16384
    } else if event == 1230 || event == 1231 {
        (96..=3577).contains(&n) && sn == 3561
    } else if event == 1250 || event == 1251 {
        n == 224 && sn == 192
    } else if event == 60 {
        n == 1048576 && sn == 65536
    } else if event == 61 {
        n == 72 && sn == 65536
    } else if event == 70 || event == 71 {
        n <= 1048576 && sn == 8192
    } else {
        n <= 1048576 && sn == 65536
    };
    if !shape || raw.is_null() || state.is_null() {
        audit.problem = Some(format!("unexpected native audit borrow {event}:{n}:{sn}"));
        return;
    }
    let bytes = unsafe { std::slice::from_raw_parts(raw, n) }.to_vec();
    let state_bytes = unsafe { std::slice::from_raw_parts(state, sn) }.to_vec();
    audit
        .flow
        .lock()
        .unwrap()
        .push(json!({"kind":"audit", "event":event,
        "phase":le64(&state_bytes,0), "action":le64(&state_bytes,8),
        "status":le64(&state_bytes,32)}));
    if event == 1021 && [1, 2, 4].contains(&le64(&state_bytes, 8)) {
        audit
            .flow
            .lock()
            .unwrap()
            .push(json!({"kind":"native_physical",
            "action":le64(&state_bytes,8),"source_event":1021,"read_only_audit":true}));
    }
    audit.captures.push(AuditCapture {
        event,
        raw: bytes,
        state: state_bytes,
    });
}

struct Library {
    handle: *mut libc::c_void,
    _sealed_file: fs::File,
    captured_identity: Value,
    new: NewFn,
    prepare: PrepareFn,
    checkpoint: CheckpointFn,
    fenced: GetFn,
    unavailable: GetFn,
    construction_error: GetFn,
    close: GetFn,
    seed_copy: SeedFn,
    signing: SigningFn,
    kind: GetFn,
    drop_value: GetFn,
}
impl Library {
    fn new(path: &Path, expected: &str) -> AnyResult<Self> {
        let bytes = fs::read(path)?;
        require(
            hex::encode(sha256(&bytes)) == expected,
            "native image SHA256 changed",
        )?;
        let label = CString::new("trnm-native-mutation-v29-normal")?;
        let fd = unsafe {
            libc::memfd_create(label.as_ptr(), libc::MFD_ALLOW_SEALING | libc::MFD_CLOEXEC)
        };
        require(fd >= 0, "actual native image capture")?;
        let mut file = unsafe { fs::File::from_raw_fd(fd) };
        file.write_all(&bytes)?;
        require(
            unsafe { libc::fcntl(fd, libc::F_ADD_SEALS, 15) } == 0
                && unsafe { libc::fcntl(fd, libc::F_GET_SEALS) } == 15,
            "actual image seals",
        )?;
        let path = CString::new(format!("/proc/self/fd/{}", file.as_raw_fd()))?;
        let handle = unsafe { libc::dlopen(path.as_ptr(), libc::RTLD_NOW | libc::RTLD_LOCAL) };
        if handle.is_null() {
            let error = unsafe { libc::dlerror() };
            let text = if error.is_null() {
                "unknown dlopen error".into()
            } else {
                unsafe { CStr::from_ptr(error) }
                    .to_string_lossy()
                    .into_owned()
            };
            return Err(io::Error::other(text).into());
        }
        let symbol = |name: &str| -> AnyResult<*mut libc::c_void> {
            let label = CString::new(name)?;
            let value = unsafe { libc::dlsym(handle, label.as_ptr()) };
            require(!value.is_null(), "complete native mutation export missing")?;
            Ok(value)
        };
        Ok(Self {
            handle,
            _sealed_file: file,
            captured_identity: identity(&bytes),
            new: unsafe {
                std::mem::transmute::<*mut libc::c_void, NewFn>(symbol(
                    "trnm_generation_native_mutation_v29_new",
                )?)
            },
            prepare: unsafe {
                std::mem::transmute::<*mut libc::c_void, PrepareFn>(symbol(
                    "trnm_generation_native_mutation_v29_prepare",
                )?)
            },
            checkpoint: unsafe {
                std::mem::transmute::<*mut libc::c_void, CheckpointFn>(symbol(
                    "trnm_generation_native_mutation_v29_checkpoint",
                )?)
            },
            fenced: unsafe {
                std::mem::transmute::<*mut libc::c_void, GetFn>(symbol(
                    "trnm_generation_native_mutation_v29_is_quarantined",
                )?)
            },
            unavailable: unsafe {
                std::mem::transmute::<*mut libc::c_void, GetFn>(symbol(
                    "trnm_generation_native_mutation_v29_is_witness_unavailable",
                )?)
            },
            construction_error: unsafe {
                std::mem::transmute::<*mut libc::c_void, GetFn>(symbol(
                    "trnm_generation_native_mutation_v29_construction_error",
                )?)
            },
            close: unsafe {
                std::mem::transmute::<*mut libc::c_void, GetFn>(symbol(
                    "trnm_generation_native_mutation_v29_close",
                )?)
            },
            seed_copy: unsafe {
                std::mem::transmute::<*mut libc::c_void, SeedFn>(symbol("trnm_pq_seed_copy")?)
            },
            signing: unsafe {
                std::mem::transmute::<*mut libc::c_void, SigningFn>(symbol(
                    "trnm_pq_signing_from_owned_seed",
                )?)
            },
            kind: unsafe {
                std::mem::transmute::<*mut libc::c_void, GetFn>(symbol("trnm_pq_kind")?)
            },
            drop_value: unsafe {
                std::mem::transmute::<*mut libc::c_void, GetFn>(symbol("trnm_pq_drop")?)
            },
        })
    }
}
impl Drop for Library {
    fn drop(&mut self) {
        unsafe {
            libc::dlclose(self.handle);
        }
    }
}

fn point_wire(point: Checkpoint) -> Vec<u8> {
    let mut out = point.sequence.to_be_bytes().to_vec();
    out.extend(point.root);
    out
}
fn point_from_wire(raw: &[u8]) -> AnyResult<Checkpoint> {
    require(raw.len() == 72, "complete recovery checkpoint extent")?;
    Ok(Checkpoint::new(
        u64::from_be_bytes(raw[..8].try_into()?),
        raw[8..].try_into()?,
    )?)
}
fn original_point(database: &Path, cfg: &ConfigurationV2) -> AnyResult<Checkpoint> {
    let store = NativeGenerationStoreV2::open(database, cfg.clone())?;
    let point = store.recovery_checkpoint_v3()?;
    Ok(Checkpoint::new(point.sequence, point.root)?)
}
fn state_point(value: &Value) -> AnyResult<Checkpoint> {
    Ok(Checkpoint::new(
        value["sequence"]
            .as_u64()
            .ok_or_else(|| io::Error::other("actual witness sequence"))?,
        hex::decode(
            value["root"]
                .as_str()
                .ok_or_else(|| io::Error::other("actual witness root"))?,
        )?
        .try_into()
        .map_err(|_| io::Error::other("actual witness root extent"))?,
    )?)
}
fn gcn_packet(
    database: &Path,
    cfg: &ConfigurationV2,
    journal: Hash,
    context: [u8; 64],
) -> AnyResult<Vec<u8>> {
    use std::os::unix::ffi::OsStrExt;
    let path = database.as_os_str().as_bytes();
    require(
        database.is_absolute() && (1..=512).contains(&path.len()) && !path.contains(&0),
        "bounded absolute native generation path",
    )?;
    let mut packet = b"GCN1".to_vec();
    packet.extend(journal);
    packet.extend(put(cfg));
    packet.extend([0u8; 32]);
    packet.extend(u32::try_from(path.len())?.to_le_bytes());
    packet.extend(context);
    packet.extend(path);
    require(
        packet.len() == 236 + le32(&packet, 168) as usize,
        "complete GCN1 constructor packet",
    )?;
    Ok(packet)
}
fn new_directory(path: &Path) -> AnyResult<()> {
    require(
        path.is_absolute() && !path.exists(),
        "fresh absolute observation directory required",
    )?;
    fs::create_dir(path)?;
    fs::set_permissions(path, fs::Permissions::from_mode(0o700))?;
    Ok(())
}
fn writer_released(path: &Path) -> AnyResult<()> {
    let db = Connection::open(path)?;
    db.busy_timeout(Duration::ZERO)?;
    db.execute_batch("BEGIN IMMEDIATE; ROLLBACK;")?;
    db.close().map_err(|(_, error)| error)?;
    Ok(())
}
fn native_protocol_counts(audit: &[Value], physical: &[Value]) -> AnyResult<Value> {
    let crypto: Vec<_> = audit
        .iter()
        .filter(|r| r["event"] == 1020)
        .map(|r| r["action"].as_u64().unwrap())
        .filter(|a| *a == 3 || *a == 5)
        .collect();
    let terminals = audit
        .iter()
        .filter(|r| r["event"] == 1011 && r["phase"] == 0 && r["status"] == 0)
        .count();
    let actions: Vec<_> = physical
        .iter()
        .map(|r| r["action"].as_u64().unwrap())
        .collect();
    require(
        actions.iter().all(|action| [1, 2, 4].contains(action))
            && physical.iter().all(|r| r.get("error").is_none()),
        "physical boundary performed host crypto or failed an actual effect",
    )?;
    require(
        crypto == [3, 5].repeat(terminals),
        "complete native signing and verification audit",
    )?;
    Ok(
        json!({"exchanges":terminals,"native_crypto_actions":crypto,"physical_actions":actions,
        "clock_reads":actions.iter().filter(|a| **a == 1).count(),
        "transport_calls":actions.iter().filter(|a| **a == 4).count(),"host_crypto_calls":0}),
    )
}
struct DescriptorLifecycle {
    path: PathBuf,
    socket_device: u64,
    socket_inode: u64,
    caller_fd: i32,
    stages: Vec<Value>,
}
impl DescriptorLifecycle {
    fn new(stream: &UnixStream, directory: &Path) -> AnyResult<Self> {
        let caller_fd = stream.as_raw_fd();
        let mut stat = std::mem::MaybeUninit::<libc::stat>::uninit();
        if unsafe { libc::fstat(caller_fd, stat.as_mut_ptr()) } != 0 {
            return Err(io::Error::last_os_error().into());
        }
        let stat = unsafe { stat.assume_init() };
        require(
            stat.st_mode & libc::S_IFMT == libc::S_IFSOCK,
            "descriptor census requires an actual socket",
        )?;
        let mut census = Self {
            path: directory.join("descriptors.json"),
            socket_device: stat.st_dev,
            socket_inode: stat.st_ino,
            caller_fd,
            stages: Vec::new(),
        };
        census.capture("before_constructor")?;
        Ok(census)
    }
    fn capture(&mut self, phase: &str) -> AnyResult<()> {
        // Close the read-only procfs directory before taking any fstat snapshots.
        // No descriptor is duplicated by this observer and no request is running.
        let candidates: Vec<i32> = fs::read_dir("/proc/self/fd")?
            .map(|entry| {
                let entry = entry?;
                Ok(entry
                    .file_name()
                    .to_str()
                    .and_then(|name| name.parse().ok()))
            })
            .collect::<io::Result<Vec<Option<i32>>>>()?
            .into_iter()
            .flatten()
            .collect();
        let mut fds = Vec::new();
        for fd in candidates {
            let mut stat = std::mem::MaybeUninit::<libc::stat>::uninit();
            if unsafe { libc::fstat(fd, stat.as_mut_ptr()) } != 0 {
                let error = io::Error::last_os_error();
                if error.raw_os_error() == Some(libc::EBADF) {
                    continue;
                }
                return Err(error.into());
            }
            let stat = unsafe { stat.assume_init() };
            if stat.st_mode & libc::S_IFMT == libc::S_IFSOCK
                && stat.st_dev == self.socket_device
                && stat.st_ino == self.socket_inode
            {
                fds.push(fd);
            }
        }
        fds.sort_unstable();
        let stage = json!({"phase":phase,"fds":fds,"count":fds.len()});
        save_json(
            &self
                .path
                .with_file_name(format!("descriptors.{phase}.json")),
            &stage,
        )?;
        self.stages.push(stage);
        Ok(())
    }
    fn finish(&self) -> AnyResult<()> {
        let phases = [
            "before_constructor",
            "after_constructor",
            "after_native_close",
            "after_caller_drop",
        ];
        let counts = [1, 2, 1, 0];
        let passed = self.stages.len() == 4
            && self.stages.iter().enumerate().all(|(index, stage)| {
                stage["phase"] == phases[index]
                    && stage["count"] == counts[index]
                    && stage["fds"].as_array().is_some_and(|fds| {
                        fds.len() == counts[index] as usize
                            && fds
                                .windows(2)
                                .all(|pair| pair[0].as_i64() < pair[1].as_i64())
                            && (if index == 3 {
                                fds.is_empty()
                            } else {
                                fds.contains(&json!(self.caller_fd))
                            })
                    })
            });
        let result = json!({
            "schema":"trnm.generation-native-mutation-descriptor-lifecycle.v29",
            "status":if passed { "PASS" } else { "FAIL" },
            "socket_device":self.socket_device,"socket_inode":self.socket_inode,
            "caller_fd":self.caller_fd,"readonly_procfs_fstat":true,
            "inside_request_timing":false,"stages":self.stages
        });
        save_json(&self.path, &result)?;
        require(
            passed,
            "actual native duplicate descriptor release lifecycle",
        )
    }
}

fn native_signer(library: &Library, writer_id: &[u8; 32]) -> AnyResult<*mut libc::c_void> {
    let seed = unsafe { (library.seed_copy)([74u8; 32].as_ptr(), 32) };
    if seed.status != 0 || seed.value.is_null() {
        if !seed.value.is_null() {
            unsafe {
                (library.drop_value)(seed.value);
            }
        }
        return Err(io::Error::other("actual native owned signing seed").into());
    }
    let signer = unsafe { (library.signing)(seed.value, writer_id.as_ptr()) };
    if signer.status != 0 || signer.value.is_null() || unsafe { (library.kind)(signer.value) } != 2
    {
        if !signer.value.is_null() {
            unsafe {
                (library.drop_value)(signer.value);
            }
        }
        return Err(io::Error::other("actual same-image native cached signing capability").into());
    }
    Ok(signer.value)
}

struct NativeOwner<'a> {
    library: &'a Library,
    owner: *mut libc::c_void,
    caller_stream: Option<UnixStream>,
    caller_flags: i32,
    descriptor_lifecycle: DescriptorLifecycle,
    audit: Box<Audit>,
    flow: Arc<Mutex<Vec<Value>>>,
    database: PathBuf,
    gcn: Vec<u8>,
    close_path: PathBuf,
    last_authenticated: Option<Checkpoint>,
    label: String,
    transcript: Arc<Mutex<Vec<Value>>>,
    physical_calls: usize,
}
impl<'a> NativeOwner<'a> {
    fn new(
        library: &'a Library,
        external: &mut External,
        database: &Path,
        cfg: &ConfigurationV2,
        journal: Hash,
        directory: &Path,
        label: &str,
    ) -> AnyResult<Self> {
        new_directory(directory)?;
        require(
            MAX_EXCHANGE == Duration::from_millis(250),
            "unchanged actual Witness deadline",
        )?;
        let gcn = gcn_packet(database, cfg, journal, external.context)?;
        let mut gwb = b"GWB15V1\0".to_vec();
        gwb.extend(0u64.to_le_bytes());
        gwb.extend(1u64.to_be_bytes());
        gwb.extend(external.context);
        let witness_spki = key(73).public_spki().to_vec();
        let writer_spki = key(74).public_spki().to_vec();
        gwb.extend(u64::try_from(witness_spki.len())?.to_le_bytes());
        gwb.extend(u64::try_from(writer_spki.len())?.to_le_bytes());
        gwb.extend(witness_spki);
        gwb.extend(writer_spki);
        require(
            gwb.len() == 4052,
            "complete native Witness constructor frame",
        )?;
        let mut packet = b"GC18".to_vec();
        packet.extend(u32::try_from(gcn.len())?.to_le_bytes());
        packet.extend(u32::try_from(gwb.len())?.to_le_bytes());
        packet.extend(0u32.to_le_bytes());
        packet.extend(&gcn);
        packet.extend(&gwb);
        let retained = packet.clone();
        let witness_id = key(73).public_key_id();
        let writer_id = key(74).public_key_id();
        let caller_stream = external.native_transport(label)?;
        let caller_flags = unsafe { libc::fcntl(caller_stream.as_raw_fd(), libc::F_GETFL) };
        require(caller_flags >= 0, "actual retained caller descriptor flags")?;
        let descriptor_lifecycle = DescriptorLifecycle::new(&caller_stream, directory)?;
        let signer = native_signer(library, &writer_id)?;
        let flow = Arc::new(Mutex::new(Vec::new()));
        let mut audit = Box::new(Audit::new(flow.clone()));
        let descriptor = OwnedInputs {
            signing: signer,
            fd: caller_stream.as_raw_fd(),
            reserved: 0,
            audit: Some(audit_callback),
            audit_context: (&mut *audit as *mut Audit).cast(),
        };
        let began = Instant::now();
        let answer = unsafe {
            (library.new)(
                packet.as_ptr(),
                packet.len(),
                external.pin.as_ptr(),
                witness_id.as_ptr(),
                writer_id.as_ptr(),
                &descriptor,
            )
        };
        let elapsed = began.elapsed();
        // These two rejection classes have not adopted signing. All other
        // constructor results follow the inherited V22 ownership contract.
        if answer.status == 199 || answer.status >> 32 == 1 {
            unsafe {
                (library.drop_value)(signer);
            }
        }
        // Install the guard immediately so every subsequent observation error
        // keeps the borrowed audit alive until the actual owner is consumed.
        let mut owner = Self {
            library,
            owner: answer.value,
            caller_stream: Some(caller_stream),
            caller_flags,
            descriptor_lifecycle,
            audit,
            flow,
            database: database.to_path_buf(),
            gcn,
            close_path: directory.join("close.json"),
            last_authenticated: None,
            label: label.into(),
            transcript: external.transcript.clone(),
            physical_calls: 0,
        };
        fs::write(directory.join("input-before.raw"), &retained)?;
        fs::write(directory.join("input-after.raw"), &packet)?;
        let flags_after = owner.current_flags()?;
        save_json(
            &directory.join("raw-return.json"),
            &json!({"status":answer.status,
            "has_owner":!answer.value.is_null(),"input_before":identity(&retained),
            "input_after":identity(&packet),"elapsed_ns":elapsed.as_nanos(),
            "caller_flags_before":caller_flags,"caller_flags_after":flags_after,
            "audit_problem":owner.audit.problem}),
        )?;
        save_json(
            &directory.join("call.json"),
            &json!({"status":answer.status,
            "has_owner":!answer.value.is_null(),"input_unchanged":packet == retained,
            "caller_flags_before":caller_flags,"caller_flags_after":flags_after,
            "native_physical_provider":true,"host_physical_callback_functions":0}),
        )?;
        owner.descriptor_lifecycle.capture("after_constructor")?;
        let audit_rows = owner.audit.retain(directory)?;
        let physical = owner.observed_physical()?;
        owner.physical_calls += physical.len();
        owner.retain_transcript(&physical, caller_flags, flags_after)?;
        let flow_rows = owner.flow.lock().unwrap().clone();
        save_json(&directory.join("physical.json"), &json!(physical))?;
        save_json(&directory.join("flow.json"), &json!(flow_rows))?;
        if answer.status != 0 || answer.value.is_null() {
            if !owner.owner.is_null() {
                owner.close()?;
            } else {
                // The adopted constructor has already released its duplicate.
                // Observe only the actual return-time stages; no mid-call count
                // or destructor event is inferred from the factory status.
                owner.caller_stream.take();
                owner.descriptor_lifecycle.capture("after_caller_drop")?;
                let lifecycle = &owner.descriptor_lifecycle;
                save_json(
                    &lifecycle.path,
                    &json!({
                        "schema":"trnm.generation-native-mutation-rejected-descriptors.v29.2",
                        "socket_device":lifecycle.socket_device,"socket_inode":lifecycle.socket_inode,
                        "caller_fd":lifecycle.caller_fd,"readonly_procfs_fstat":true,
                        "inside_request_timing":false,"factory_status":answer.status,
                        "stages":lifecycle.stages,"intermediate_duplicate_count_observed":false
                    }),
                )?;
            }
            return Err(io::Error::other(format!(
                "actual native V29 constructor status {}",
                answer.status
            ))
            .into());
        }
        let authenticated = owner.audit.authenticated_point()?;
        owner.last_authenticated = Some(authenticated);
        require(
            packet == retained
                && flags_after == caller_flags
                && unsafe { (library.fenced)(owner.owner) } == 0
                && unsafe { (library.unavailable)(owner.owner) } == 0
                && unsafe { (library.construction_error)(owner.owner) } == 0,
            "normal native constructor ownership and status",
        )?;
        let protocol = native_protocol_counts(&audit_rows, &physical)?;
        require(
            protocol["exchanges"] == 1 && protocol["physical_actions"] == json!([1, 1, 2, 1, 4, 1]),
            "actual constructor Current choreography",
        )?;
        verify_native_protocol_timing(&audit_rows, &physical, false)?;
        let checkpoints: Vec<_> = owner
            .audit
            .captures
            .iter()
            .filter(|cap| cap.event == 61)
            .collect();
        require(
            checkpoints.len() == 1 && checkpoints[0].raw == point_wire(authenticated),
            "actual native constructor local checkpoint != authenticated Current",
        )?;
        require(
            state_point(&durable_state(&external.path)?)? == authenticated,
            "actual constructor Witness SQLite head",
        )?;
        writer_released(database)?;
        require(
            fixture_descriptors(database)?.is_empty(),
            "native constructor retained SQLite descriptors",
        )?;
        save_json(
            &directory.join("result.json"),
            &json!({"status":"CONSTRUCTOR_PASS","native_calls":1,
            "protocol":protocol,"authenticated_checkpoint":hex::encode(point_wire(authenticated)),
            "local_equals_authenticated_current":true,"input_unchanged":true,
            "writer_reacquired_with_zero_busy_timeout":true,"sqlite_descriptors_after":[],
            "caller_flags_unchanged":true,"native_physical_provider":true,
            "host_physical_callback_functions":0,"owned_signing_seed_consumed":true}),
        )?;
        Ok(owner)
    }
    fn authenticated(&self) -> AnyResult<Checkpoint> {
        self.last_authenticated
            .ok_or_else(|| io::Error::other("no retained actual native authenticated point").into())
    }
    fn checkpoint_observation(&self, directory: &Path) -> AnyResult<Checkpoint> {
        new_directory(directory)?;
        let packet = self.gcn.clone();
        let retained = packet.clone();
        let mut output = [0xa5u8; 104];
        let flow = Arc::new(Mutex::new(Vec::new()));
        let mut audit = Audit::new(flow);
        let code = unsafe {
            (self.library.checkpoint)(
                packet.as_ptr(),
                packet.len(),
                output.as_mut_ptr(),
                72,
                Some(audit_callback),
                (&mut audit as *mut Audit).cast(),
            )
        };
        fs::write(directory.join("input.raw"), &packet)?;
        fs::write(directory.join("output.raw"), output)?;
        save_json(
            &directory.join("raw-return.json"),
            &json!({"status":code,
            "input_unchanged":packet == retained,"output_suffix_unchanged":output[72..] == [0xa5;32],
            "audit_problem":audit.problem}),
        )?;
        let audits = audit.retain(directory)?;
        save_json(
            &directory.join("call.json"),
            &json!({"status":code,"input_unchanged":packet == retained,
            "output_suffix_unchanged":output[72..] == [0xa5;32],"audits":audits}),
        )?;
        require(
            code == 0 && packet == retained && output[72..] == [0xa5; 32],
            "actual public native checkpoint observation",
        )?;
        require(
            audit
                .captures
                .iter()
                .map(|cap| cap.event)
                .collect::<Vec<_>>()
                == [60, 61]
                && audit.captures[1].raw == output[..72],
            "actual checkpoint audit bytes",
        )?;
        point_from_wire(&output[..72])
    }
    fn current_flags(&self) -> AnyResult<i32> {
        let stream = self
            .caller_stream
            .as_ref()
            .ok_or_else(|| io::Error::other("caller descriptor already closed"))?;
        let flags = unsafe { libc::fcntl(stream.as_raw_fd(), libc::F_GETFL) };
        if flags < 0 {
            return Err(io::Error::last_os_error().into());
        }
        Ok(flags)
    }
    fn close(&mut self) -> AnyResult<()> {
        require(
            !self.owner.is_null(),
            "close an actual live native owner once",
        )?;
        let code = unsafe { (self.library.close)(self.owner) };
        let consumed = code == 0 || code == 118;
        if consumed {
            self.owner = std::ptr::null_mut();
        }
        let caller_flags_after = self
            .caller_stream
            .as_ref()
            .map(|stream| unsafe { libc::fcntl(stream.as_raw_fd(), libc::F_GETFL) });
        save_json(
            &self.close_path,
            &json!({"status":code,"consumed":consumed,
            "caller_flags_before":self.caller_flags,"caller_flags_after_native_close":caller_flags_after,
            "physical_calls":self.physical_calls,"native_physical_provider":true,
            "host_physical_callback_functions":0,"read_only_descriptor_census":true,
            "reentrant_release_callback_qualified":false}),
        )?;
        if consumed {
            self.descriptor_lifecycle.capture("after_native_close")?;
            drop(self.caller_stream.take());
            self.descriptor_lifecycle.capture("after_caller_drop")?;
            self.descriptor_lifecycle.finish()?;
        }
        require(
            code == 0 && caller_flags_after == Some(self.caller_flags),
            "actual native close consumes duplicate and preserves caller descriptor flags",
        )?;
        Ok(())
    }
    fn observed_physical(&self) -> AnyResult<Vec<Value>> {
        let mut effects = Vec::new();
        let mut pending: Option<&AuditCapture> = None;
        let mut typed_before: Option<&AuditCapture> = None;
        let mut typed_after: Option<&AuditCapture> = None;
        for cap in &self.audit.captures {
            match cap.event {
                1020 => {
                    require(pending.is_none(), "nested native effect audit")?;
                    pending = Some(cap);
                    typed_before = None;
                    typed_after = None;
                }
                1230 | 1231 => {
                    require(
                        pending.is_some_and(|before| le64(&before.state, 8) == 4),
                        "typed audit outside actual native transport effect",
                    )?;
                    if cap.event == 1230 {
                        require(
                            typed_before.is_none() && typed_after.is_none(),
                            "duplicate typed before audit",
                        )?;
                        typed_before = Some(cap);
                    } else {
                        require(
                            typed_before.is_some() && typed_after.is_none(),
                            "unpaired typed after audit",
                        )?;
                        typed_after = Some(cap);
                    }
                }
                1021 => {
                    let before = pending
                        .take()
                        .ok_or_else(|| io::Error::other("unpaired native effect return"))?;
                    let action = le64(&before.state, 8);
                    require(
                        le64(&cap.state, 8) == action,
                        "native action changed during effect",
                    )?;
                    if action == 3 || action == 5 {
                        require(
                            typed_before.is_none() && typed_after.is_none(),
                            "crypto leaked into physical transport",
                        )?;
                        continue;
                    }
                    require(
                        [1, 2, 4].contains(&action),
                        "unexpected native physical action",
                    )?;
                    let mut row = json!({"action":action,"request":hex::encode(&before.raw),
                        "response":hex::encode(&cap.raw),"provider":"native-linux-v26",
                        "read_only_audit":true,"host_callback":false});
                    if action == 4 {
                        let typed = typed_before.take().ok_or_else(|| {
                            io::Error::other("missing actual typed transport descriptor")
                        })?;
                        let returned = typed_after.take().ok_or_else(|| {
                            io::Error::other("missing actual typed transport return")
                        })?;
                        let raw = &typed.raw;
                        require(
                            (96..=3577).contains(&raw.len())
                                && raw.len() == 96 + le64(raw, 88) as usize
                                && le64(raw, 88) == le64(raw, 80)
                                && returned.raw == *raw,
                            "actual native typed received prefix and paired descriptor",
                        )?;
                        let kind = le64(raw, 48);
                        let descriptor = json!({"kind":kind,"phase":le64(raw,56),"errno":le64(raw,64),
                            "sent_bytes":le64(raw,72),"received_bytes":le64(raw,80),"observed_ns":le64(raw,40)});
                        row["response"] = json!(hex::encode(&raw[96..]));
                        row["v16_effect_response"] = json!(hex::encode(&cap.raw));
                        row["typed"] = descriptor.clone();
                        row["typed_callback"] = json!(true);
                        if kind != 0 {
                            row["error"] = descriptor;
                        }
                    } else {
                        require(
                            typed_before.is_none() && typed_after.is_none(),
                            "typed return without transport",
                        )?;
                    }
                    effects.push(row);
                }
                _ => {}
            }
        }
        require(
            pending.is_none() && typed_before.is_none() && typed_after.is_none(),
            "incomplete native physical audit pair",
        )?;
        Ok(effects)
    }
    fn retain_transcript(
        &self,
        physical: &[Value],
        flags_before: i32,
        flags_after: i32,
    ) -> AnyResult<()> {
        for row in physical.iter().filter(|row| row["action"] == 4) {
            let packet = hex::decode(
                row["request"]
                    .as_str()
                    .ok_or_else(|| io::Error::other("actual request hex"))?,
            )?;
            require(
                packet.len() == 3562,
                "actual native signed transport request extent",
            )?;
            let mut entry = json!({"client":self.label,"request":hex::encode(&packet[8..]),
                "reply":row["response"],"typed":row["typed"],"actual_unix_stream":true,
                "read_only_native_audit":true,"host_physical_callback":false,
                "caller_flags_before":flags_before,"caller_flags_after":flags_after});
            if let Some(error) = row.get("error") {
                entry["error"] = error.clone();
            }
            self.transcript.lock().unwrap().push(entry);
        }
        Ok(())
    }
    fn prepare(
        &mut self,
        external: &External,
        node: &mut Node,
        runtime: &mut ClockRuntime,
        cfg: &ConfigurationV2,
        journal: Hash,
        statement: &GenerationStatementV2,
        case: &str,
        delta: u64,
        directory: &Path,
    ) -> AnyResult<Value> {
        new_directory(directory)?;
        let before = snapshot(&Connection::open(&self.database)?)?;
        let durable_before = durable_state(&external.path)?;
        let packet = make_request(journal, cfg, statement, &self.database)?;
        let retained = packet.clone();
        let mut output = [0xa5u8; 104];
        self.audit.clear();
        self.flow.lock().unwrap().clear();
        let flags_before = self.current_flags()?;
        let mut borrowed = TracedOwner {
            inner: NodeGenerationOwnerV2::new(node, runtime)?,
            calls: Vec::new(),
        };
        let mut bridge = NodeBridge {
            owner: &mut borrowed,
            directory: directory.to_path_buf(),
            trace: None,
            observations: Vec::new(),
            errors: Vec::new(),
            flow: self.flow.clone(),
        };
        let began = Instant::now();
        let code = unsafe {
            (self.library.prepare)(
                self.owner,
                packet.as_ptr(),
                packet.len(),
                output.as_mut_ptr(),
                72,
                (&mut bridge as *mut NodeBridge<'_, '_>).cast(),
                node_callback,
            )
        };
        let elapsed = began.elapsed();
        let observations = std::mem::take(&mut bridge.observations);
        let errors = std::mem::take(&mut bridge.errors);
        drop(bridge);
        let calls = std::mem::take(&mut borrowed.calls);
        drop(borrowed);
        let fenced = unsafe { (self.library.fenced)(self.owner) };
        let unavailable = unsafe { (self.library.unavailable)(self.owner) };
        fs::write(directory.join("input-before.raw"), &retained)?;
        fs::write(directory.join("input-after.raw"), &packet)?;
        fs::write(directory.join("output.raw"), output)?;
        fs::write(directory.join("generation-before.raw"), before.raw())?;
        save_json(
            &directory.join("raw-return.json"),
            &json!({"status":code,
            "fenced":fenced,"unavailable":unavailable,"elapsed_ns":elapsed.as_nanos(),
            "input_before":identity(&retained),"input_after":identity(&packet),
            "output":identity(&output),"actual_node_calls":calls.len(),"audit_problem":self.audit.problem}),
        )?;
        save_json(
            &directory.join("node.json"),
            &json!({"calls":calls,"observations":observations,"errors":errors}),
        )?;
        let audit_rows = self.audit.retain(directory)?;
        let physical = self.observed_physical()?;
        self.physical_calls += physical.len();
        let flags_after = self.current_flags()?;
        self.retain_transcript(&physical, flags_before, flags_after)?;
        let flow = self.flow.lock().unwrap().clone();
        save_json(&directory.join("physical.json"), &json!(physical))?;
        save_json(&directory.join("flow.json"), &json!(flow))?;
        let after = snapshot(&Connection::open(&self.database)?)?;
        let durable_after = durable_state(&external.path)?;
        fs::write(directory.join("generation-after.raw"), after.raw())?;
        save_json(&directory.join("witness-before.json"), &durable_before)?;
        save_json(&directory.join("witness-after.json"), &durable_after)?;
        save_json(
            &directory.join("call.json"),
            &json!({"status":code,"abi_high_word":code >> 32,
            "input_unchanged":packet == retained,"output_suffix_unchanged":output[72..] == [0xa5;32],
            "fenced":fenced,"unavailable":unavailable,"elapsed_ns":elapsed.as_nanos(),
            "whole_output_unchanged":output == [0xa5;104],"complete_history_unchanged":before.raw() == after.raw(),
            "durable_witness_row_unchanged":durable_before == durable_after,"actual_node_calls":calls.len(),
            "caller_flags_before":flags_before,"caller_flags_after":flags_after,"native_physical_provider":true,
            "host_physical_callback_functions":0}),
        )?;
        if code != 0 {
            require(
                packet == retained && output == [0xa5; 104],
                "failed native mutation published output or changed input",
            )?;
            writer_released(&self.database)?;
            require(
                fixture_descriptors(&self.database)?.is_empty(),
                "failed native mutation retained SQLite descriptors",
            )?;
            save_json(
                &directory.join("failure-cleanup.json"),
                &json!({"status":code,
                "writer_reacquired_with_zero_busy_timeout":true,"sqlite_descriptors_after":[],
                "whole_output_unchanged":true,"actual_node_calls":calls.len(),
                "complete_history_unchanged":before.raw() == after.raw(),
                "durable_witness_row_unchanged":durable_before == durable_after}),
            )?;
            self.close()?;
            return Err(io::Error::other(format!(
                "actual native prepare failed with status {code}"
            ))
            .into());
        }
        require(
            flags_before == self.caller_flags && flags_after == self.caller_flags,
            "native prepare preserves retained caller descriptor flags",
        )?;
        require(
            code == 0
                && fenced == 0
                && unavailable == 0
                && packet == retained
                && output[72..] == [0xa5; 32],
            "normal actual native prepare status/buffers",
        )?;
        require(
            errors.is_empty() && calls.iter().all(|row| row.get("error").is_none()),
            "actual native prepare Node callback failed",
        )?;
        let id = statement.id()?;
        require(
            output[..32] == id
                && le64(&output, 32) == after.sequence
                && output[40..72] == after.root,
            "native successful prepare must publish the actual invocation head",
        )?;
        require(
            after.sequence == before.sequence + delta
                && after.journal == journal
                && after.configuration == put(cfg),
            "actual native journal append count/context",
        )?;
        require(
            delta <= 1 && after.rows.len() == before.rows.len() + delta as usize,
            "exactly zero or one actual event",
        )?;
        if delta == 0 {
            require(
                before.raw() == after.raw() && durable_before == durable_after,
                "normal Replay changed the complete local journal or durable Witness row",
            )?;
        } else {
            require(
                before.rows.iter().zip(&after.rows).all(|(a, b)| {
                    a.sequence == b.sequence && a.root == b.root && a.payload == b.payload
                }),
                "native new event changed an existing history row",
            )?;
            require(
                durable_after["previous_sequence"] == durable_before["sequence"]
                    && durable_after["previous_root"] == durable_before["root"],
                "actual durable CAS predecessor differs",
            )?;
        }
        let authenticated = self.audit.authenticated_point()?;
        self.last_authenticated = Some(authenticated);
        let checkpoint_bytes: Vec<_> = self
            .audit
            .captures
            .iter()
            .filter(|cap| cap.event == 61)
            .map(|cap| cap.raw.clone())
            .collect();
        require(
            checkpoint_bytes.len() == 2 + delta as usize
                && checkpoint_bytes[0] == point_wire(state_point(&durable_before)?)
                && checkpoint_bytes[1] == point_wire(authenticated)
                && (delta == 0 || checkpoint_bytes[2] == point_wire(authenticated)),
            "real before, after and post-CAS native complete-history checkpoints",
        )?;
        require(
            state_point(&durable_after)? == authenticated
                && authenticated.sequence == after.sequence + 1,
            "actual authenticated Witness head differs from committed journal",
        )?;
        let protocol = native_protocol_counts(&audit_rows, &physical)?;
        let mut expected_actions = vec![1, 1, 2, 1, 4, 1];
        if delta == 1 {
            expected_actions.extend([1, 1, 2, 1, 4]);
        }
        require(
            protocol["exchanges"] == 1 + delta
                && protocol["physical_actions"] == json!(expected_actions),
            "actual Current and optional Advance choreography",
        )?;
        let node_actions: Vec<_> = calls
            .iter()
            .map(|row| row["action"].as_u64().unwrap())
            .collect();
        require(
            node_actions == if delta == 1 { vec![1, 2, 3] } else { vec![3] }
                && observations.len() == calls.len(),
            "actual normal Node action order",
        )?;
        verify_native_protocol_timing(&audit_rows, &physical, delta == 1)?;
        verify_mutation_flow(&flow, delta == 1)?;
        // Candidate observation uses a separate actual HIA read. Original
        // recovery/readback checks run only in the later inspection process.
        let public_checkpoint =
            self.checkpoint_observation(&directory.join("public-checkpoint"))?;
        require(
            public_checkpoint == authenticated,
            "post-call public HIA checkpoint differs",
        )?;
        let saved = directory.join("generation-after.sqlite");
        clone_generation(&self.database, &saved)?;
        require(
            snapshot(&Connection::open(&saved)?)?.raw() == after.raw(),
            "actual per-case SQLite observation changed while captured",
        )?;
        let payload = if delta == 1 {
            Some(after.rows.last().unwrap().payload.clone())
        } else {
            None
        };
        if let Some(raw) = &payload {
            let clock = hex::decode(calls[0]["response"].as_str().unwrap())?;
            require(
                raw.len() == 866
                    && clock.len() == 48
                    && raw[177..217] == clock[8..]
                    && raw[217..786] == put(statement),
                "native Prepare event binds the actual Node clock and full statement",
            )?;
            fs::write(directory.join("new-event.raw"), raw)?;
        }
        writer_released(&self.database)?;
        require(
            fixture_descriptors(&self.database)?.is_empty(),
            "native prepare retained SQLite descriptors",
        )?;
        let answer = json!({"case":case,"status":0,"candidate":true,"id":hex::encode(id),
            "journal_delta":delta,"before_count":before.sequence,"after_count":after.sequence,
            "after_event_root":hex::encode(after.root),"body_observation_deferred":true,
            "event":payload.as_ref().map(hex::encode),
            "native_owner_calls":1,"public_checkpoint_calls":1,"private_checkpoint_calls":checkpoint_bytes.len(),
            "authenticated_checkpoint":hex::encode(point_wire(authenticated)),
            "actual_node_actions":node_actions,"actual_node_calls":calls.len(),"actual_node_observations":calls,
            "protocol":protocol,"whole_input_unchanged":true,"output_guard_unchanged":true,
            "writer_reacquired_with_zero_busy_timeout":true,"sqlite_descriptors_after":[],
            "actual_final_reread_after_advance":delta == 1,"actual_public_checkpoint_matches":true,
            "oracle_result_supplied_to_native":false,"actual_witness_before":durable_before,
            "actual_witness_after":durable_after,"quarantined":false,"witness_unavailable":false,
            "elapsed_ns":elapsed.as_nanos(),"caller_flags_unchanged":true,
            "native_physical_provider":true,"host_physical_callback_functions":0});
        save_json(&directory.join("result.json"), &answer)?;
        Ok(answer)
    }
}
impl Drop for NativeOwner<'_> {
    fn drop(&mut self) {
        if !self.owner.is_null() && self.close().is_err() && !self.owner.is_null() {
            let retained = std::mem::replace(
                &mut self.audit,
                Box::new(Audit::new(Arc::new(Mutex::new(Vec::new())))),
            );
            Box::leak(retained); // Failed consuming close retains the audit borrow.
        }
    }
}
fn verify_native_protocol_timing(
    audit: &[Value],
    physical: &[Value],
    advanced: bool,
) -> AnyResult<()> {
    let phases: Vec<_> = audit
        .iter()
        .filter(|row| row["event"] == 1011)
        .map(|row| row["phase"].as_u64().unwrap())
        .collect();
    let mut expected = vec![1, 2, 3, 4, 5, 6, 7, 8, 0];
    if advanced {
        expected.extend([1, 2, 3, 4, 5, 6, 7, 0]);
    }
    require(
        phases == expected,
        "original actual Current/Advance phase order",
    )?;
    let slices = if advanced {
        vec![&physical[..6], &physical[6..]]
    } else {
        vec![physical]
    };
    for (index, rows) in slices.iter().enumerate() {
        let clocks: Vec<_> = rows
            .iter()
            .filter(|row| row["action"] == 1)
            .map(|row| {
                let raw = hex::decode(row["response"].as_str().unwrap()).unwrap();
                le64(&raw, 0)
            })
            .collect();
        require(
            clocks.len() == if index == 0 { 4 } else { 3 },
            "actual Witness clock census",
        )?;
        let until = clocks[0]
            .checked_add(250_000_000)
            .ok_or_else(|| io::Error::other("actual deadline overflow"))?;
        require(
            clocks.windows(2).all(|pair| pair[0] <= pair[1])
                && clocks[1..].iter().all(|clock| *clock < until),
            "actual unchanged Witness deadline expired",
        )?;
        let transport = rows.iter().find(|row| row["action"] == 4).unwrap();
        let packet = hex::decode(transport["request"].as_str().unwrap())?;
        require(
            packet.len() == 3562 && le64(&packet, 0) == until,
            "exact original deadline passed to the actual Unix transport",
        )?;
        let typed = &transport["typed"];
        require(
            typed["kind"] == 0
                && typed["sent_bytes"] == 3554
                && typed["received_bytes"] == 3481
                && typed["observed_ns"]
                    .as_u64()
                    .is_some_and(|clock| clock >= clocks[2] && clock < until),
            "actual native typed completion must precede the original deadline",
        )?;
    }
    Ok(())
}
fn verify_mutation_flow(flow: &[Value], advanced: bool) -> AnyResult<()> {
    let checkpoints: Vec<_> = flow
        .iter()
        .enumerate()
        .filter(|(_, row)| row["kind"] == "audit" && row["event"] == 61)
        .map(|(index, _)| index)
        .collect();
    let terminals: Vec<_> = flow
        .iter()
        .enumerate()
        .filter(|(_, row)| {
            row["kind"] == "audit"
                && row["event"] == 1011
                && row["phase"] == 0
                && row["status"] == 0
        })
        .map(|(index, _)| index)
        .collect();
    let nodes: Vec<_> = flow
        .iter()
        .enumerate()
        .filter(|(_, row)| row["kind"] == "node")
        .map(|(index, _)| index)
        .collect();
    require(
        checkpoints.len() == if advanced { 3 } else { 2 },
        "actual checkpoint flow census",
    )?;
    require(
        terminals.len() == if advanced { 2 } else { 1 },
        "actual authenticated exchange flow census",
    )?;
    require(
        !nodes.is_empty()
            && checkpoints[0] < terminals[0]
            && terminals[0] < nodes[0]
            && *nodes.last().unwrap() < checkpoints[1],
        "Node called outside native Current/after-read order",
    )?;
    if advanced {
        require(
            checkpoints[1] < terminals[1] && terminals[1] < checkpoints[2],
            "actual final journal reread did not follow authenticated Advance",
        )?;
    }
    let steps: Vec<_> = flow
        .iter()
        .filter(|row| row["kind"] == "audit" && (row["event"] == 70 || row["event"] == 71))
        .map(|row| row["event"].as_u64().unwrap())
        .collect();
    require(
        !steps.is_empty() && steps.len() % 2 == 0 && steps == [70, 71].repeat(steps.len() / 2),
        "actual HIA coordinator before/after call audit",
    )?;
    Ok(())
}
fn public_fields(value: &GenerationReadbackV2) -> Value {
    json!({"statement":hex::encode(put(&value.statement)),
        "dispatch_intent":hex::encode(put(&value.dispatch_intent)),"job":hex::encode(put(&value.job)),
        "verified":hex::encode(put(&value.verified)),"failure":hex::encode(put(&value.failure)),
        "cancellation":hex::encode(put(&value.cancellation)),"settlement":hex::encode(put(&value.settlement)),
        "historical_payment":hex::encode(put(&value.historical_payment)),
        "resource_charge":hex::encode(put(&value.resource_charge))})
}
const CASES: [(&str, usize, u64); 6] = [
    ("prepare_reserved", 0, 1),
    ("replay_prepared", 0, 0),
    ("prepare_receipt", 1, 1),
    ("replay_older_record", 0, 0),
    ("cold_replay_reserved", 0, 0),
    ("cold_replay_receipt", 1, 0),
];
fn initial_file_names() -> [&'static str; 8] {
    [
        "configuration.borsh",
        "statement-0.borsh",
        "statement-1.borsh",
        "statement-0.typed",
        "statement-1.typed",
        "initial-generation.sqlite",
        "initial-node.sqlite/native.sqlite",
        "initial-node.sqlite/owner.lock",
    ]
}
fn make_inputs(directory: &Path) -> AnyResult<Value> {
    new_directory(directory)?;
    let settings = settings();
    let runtime = ClockRuntime::new()?;
    let winner = clock_now()?;
    let statements: Vec<_> = (0..2)
        .map(|index| {
            statement(
                reserve(&settings, u64::from(index) + 1).0,
                index,
                runtime.domain,
                winner,
            )
        })
        .collect();
    let cfg = ConfigurationV2 {
        network: settings.network(),
        parameters: settings.parameters(),
        genesis: settings.genesis(),
        max_records: 16,
    };
    fs::write(directory.join("configuration.borsh"), put(&cfg))?;
    for (index, statement) in statements.iter().enumerate() {
        fs::write(
            directory.join(format!("statement-{index}.borsh")),
            put(statement),
        )?;
        fs::write(
            directory.join(format!("statement-{index}.typed")),
            typed_statement(statement),
        )?;
    }
    node_fixture(
        &directory.join("initial-node.sqlite"),
        &settings,
        &statements,
    )?;
    let database = directory.join("initial-generation.sqlite");
    let store = NativeGenerationStoreV2::open(&database, cfg)?;
    let journal = store.journal_identity();
    let context = store.recovery_context_v3()?;
    let point = store.recovery_checkpoint_v3()?;
    drop(store);
    let checkpoint = Checkpoint::new(point.sequence, point.root)?;
    require(
        snapshot(&Connection::open(&database)?)?.sequence == 0 && checkpoint.sequence == 1,
        "fresh initial empty complete journal",
    )?;
    let mut files = serde_json::Map::new();
    for name in initial_file_names() {
        require(
            directory.join(name).is_file(),
            "actual normal fixture regular input",
        )?;
        files.insert(name.into(), identity(&fs::read(directory.join(name))?));
    }
    let answer = json!({"schema":"trnm.generation-native-mutation-normal-inputs.v29","status":"INPUTS_READY",
        "journal":hex::encode(journal),"context":hex::encode(context),
        "initial_checkpoint":hex::encode(point_wire(checkpoint)),"clock_domain":hex::encode(runtime.domain),
        "winner_ns":winner,"original_business_deadline_ns":winner+600_000_000_000,
        "authority_generation":1,"fixture_witness_seed":73,"fixture_writer_seed":74,
        "files":files,"initial_data_only":true,"native_oracle_result":false});
    save_json(&directory.join("inputs.json"), &answer)?;
    Ok(answer)
}
struct Inputs {
    directory: PathBuf,
    manifest: Value,
    configuration: ConfigurationV2,
    statements: Vec<GenerationStatementV2>,
    journal: Hash,
    context: [u8; 64],
    initial: Checkpoint,
}
impl Inputs {
    fn load(directory: &Path) -> AnyResult<Self> {
        require(
            directory.is_absolute() && directory.is_dir(),
            "absolute immutable fixture inputs",
        )?;
        let manifest: Value = serde_json::from_slice(&fs::read(directory.join("inputs.json"))?)?;
        require(
            manifest["schema"] == "trnm.generation-native-mutation-normal-inputs.v29"
                && manifest["status"] == "INPUTS_READY",
            "input schema",
        )?;
        let configuration = borsh::from_slice(&fs::read(directory.join("configuration.borsh"))?)?;
        let statements = (0..2)
            .map(|index| {
                Ok(borsh::from_slice(&fs::read(
                    directory.join(format!("statement-{index}.borsh")),
                )?)?)
            })
            .collect::<AnyResult<Vec<GenerationStatementV2>>>()?;
        let journal = hex::decode(manifest["journal"].as_str().unwrap())?
            .try_into()
            .map_err(|_| io::Error::other("journal extent"))?;
        let context = hex::decode(manifest["context"].as_str().unwrap())?
            .try_into()
            .map_err(|_| io::Error::other("context extent"))?;
        let initial = point_from_wire(&hex::decode(
            manifest["initial_checkpoint"].as_str().unwrap(),
        )?)?;
        let answer = Self {
            directory: directory.to_path_buf(),
            manifest,
            configuration,
            statements,
            journal,
            context,
            initial,
        };
        answer.verify()?;
        Ok(answer)
    }
    fn verify(&self) -> AnyResult<()> {
        let now: Value = serde_json::from_slice(&fs::read(self.directory.join("inputs.json"))?)?;
        require(
            now == self.manifest && self.manifest["files"].as_object().unwrap().len() == 8,
            "initial fixture manifest changed",
        )?;
        for (name, expected) in self.manifest["files"].as_object().unwrap() {
            require(
                initial_file_names().contains(&name.as_str())
                    && identity(&fs::read(self.directory.join(name))?) == *expected,
                "actual initial fixture bytes changed",
            )?;
        }
        Ok(())
    }
    fn clone_databases(&self, output: &Path) -> AnyResult<(PathBuf, PathBuf)> {
        let generation = output.join("generation.sqlite");
        let node = output.join("node.sqlite");
        clone_generation(
            &self.directory.join("initial-generation.sqlite"),
            &generation,
        )?;
        new_directory(&node)?;
        clone_generation(
            &self.directory.join("initial-node.sqlite/native.sqlite"),
            &node.join("native.sqlite"),
        )?;
        require(
            snapshot(&Connection::open(&generation)?)?.journal == self.journal,
            "independent initial generation identity",
        )?;
        Ok((generation, node))
    }
}
fn run_native(
    image: &Path,
    expected_sha: &str,
    inputs_path: &Path,
    output: &Path,
) -> AnyResult<Value> {
    new_directory(output)?;
    let inputs = Inputs::load(inputs_path)?;
    let library = Library::new(image, expected_sha)?;
    save_json(
        &output.join("native-image.json"),
        &json!({"image":library.captured_identity,
        "sealed_memfd":true,"direct_native_physical_factory":true,"host_physical_callback_functions":0}),
    )?;
    let (database, node_path) = inputs.clone_databases(output)?;
    let mut external = External::new(
        &output.join("witness.sqlite"),
        inputs.context,
        inputs.initial,
    )?;
    let mut runtime = ClockRuntime::new()?;
    require(
        hex::encode(runtime.domain) == inputs.manifest["clock_domain"],
        "actual fixture boot clock domain changed",
    )?;
    let mut node = Node::open(&node_path, settings(), 1)?;
    let mut hot = NativeOwner::new(
        &library,
        &mut external,
        &database,
        &inputs.configuration,
        inputs.journal,
        &output.join("constructor-hot"),
        "native-hot",
    )?;
    let mut cases = Vec::new();
    for (index, (name, statement, delta)) in CASES.iter().enumerate().take(4) {
        cases.push(hot.prepare(
            &external,
            &mut node,
            &mut runtime,
            &inputs.configuration,
            inputs.journal,
            &inputs.statements[*statement],
            name,
            *delta,
            &output.join(format!("case-{index:02}")),
        )?);
    }
    let retained = hot.authenticated()?;
    hot.close()?;
    drop(hot);
    drop(node);
    external.finish_workers()?;
    external.reopen(retained)?;
    let mut cold = NativeOwner::new(
        &library,
        &mut external,
        &database,
        &inputs.configuration,
        inputs.journal,
        &output.join("constructor-cold"),
        "native-cold",
    )?;
    let mut node = Node::open(&node_path, settings(), 1)?;
    for (index, (name, statement, delta)) in CASES.iter().enumerate().skip(4) {
        cases.push(cold.prepare(
            &external,
            &mut node,
            &mut runtime,
            &inputs.configuration,
            inputs.journal,
            &inputs.statements[*statement],
            name,
            *delta,
            &output.join(format!("case-{index:02}")),
        )?);
    }
    let final_point = cold.authenticated()?;
    cold.close()?;
    drop(cold);
    drop(node);
    external.finish_workers()?;
    require(
        runtime.unexpected_proof_calls == 0,
        "normal prepare invoked proof execution",
    )?;
    let transcript = external.transcript.lock().unwrap().clone();
    save_json(&output.join("witness-transcript.json"), &json!(transcript))?;
    require(
        transcript.len() == 10
            && external.completed_service_exchanges == 10
            && transcript.iter().all(|row| row.get("error").is_none()),
        "actual native Unix Witness transcript census",
    )?;
    let provider_closes = external.provider_closes.lock().unwrap().clone();
    save_json(
        &output.join("native-peer-closes.json"),
        &json!(provider_closes),
    )?;
    require(
        provider_closes.len() == 2
            && provider_closes
                .iter()
                .all(|row| row["peer_eof_after_owner_and_caller_close"] == true),
        "actual native descriptor peer EOF census",
    )?;
    require(
        cases
            .iter()
            .map(|row| row["actual_node_calls"].as_u64().unwrap())
            .sum::<u64>()
            == 10,
        "actual native Node callback census",
    )?;
    inputs.verify()?;
    require(
        identity(&fs::read(image)?)["sha256"] == expected_sha,
        "native image changed during scenario",
    )?;
    let answer = json!({"schema":"trnm.generation-native-mutation-native-observation.v29","status":"NATIVE_NORMAL_PASS",
        "candidate":true,"cases":cases,"image":library.captured_identity,"native_constructor_calls":2,
        "native_prepare_calls":6,"native_close_calls":2,"public_checkpoint_calls":6,"private_checkpoint_calls":16,
        "new_durable_successors":2,"replays":4,"actual_node_calls":10,"actual_witness_exchanges":10,
        "actual_witness_service_exchanges":external.completed_service_exchanges,"native_crypto_calls":20,
        "physical_calls":58,"physical_clock_reads":38,"host_crypto_calls":0,
        "host_physical_callback_functions":0,"native_physical_provider":true,"native_cached_signing":true,
        "actual_descriptor_lifecycles":2,"native_peer_eof_closes":provider_closes.len(),
        "close_reentrant_release_callback_qualified":false,
        "final_checkpoint":hex::encode(point_wire(final_point)),"final_witness":durable_state(&external.path)?,
        "cold_service_reopened":true,"retained_cold_checkpoint_source":"native authenticated audit",
        "all_initial_inputs_unchanged":true,"original_oracle_executed":false,"body_observation_deferred":true,
        "host_business_decision_proxy":false,"oracle_result_supplied_to_native":false,
        "all_fault_or_race_domains_qualified":false,"historical_cold_cas_retry_qualified":false,
        "production_activation":false,"whole_chain_native":false});
    save_json(&output.join("result.json"), &answer)?;
    Ok(answer)
}
fn original_case(
    owner: &mut NodeGenerationOwnerV3<'_, ClockRuntime>,
    clocks: &Arc<Mutex<Vec<ClockCheckpointV2>>>,
    external: &External,
    inputs: &Inputs,
    database: &Path,
    index: usize,
    directory: &Path,
) -> AnyResult<Value> {
    new_directory(directory)?;
    let (name, statement_index, delta) = CASES[index];
    let statement = &inputs.statements[statement_index];
    let before = snapshot(&Connection::open(database)?)?;
    let durable_before = durable_state(&external.path)?;
    let clock_start = clocks.lock().unwrap().len();
    let transport_start = external.transcript.lock().unwrap().len();
    let began = Instant::now();
    let id = owner.prepare(statement.clone())?;
    let elapsed = began.elapsed();
    let observed_clocks = clocks.lock().unwrap()[clock_start..].to_vec();
    let after = snapshot(&Connection::open(database)?)?;
    let durable_after = durable_state(&external.path)?;
    let point = original_point(database, &inputs.configuration)?;
    let readback = owner.historical_readback(id)?;
    let body = public_body(&readback);
    require(
        !owner.is_quarantined()
            && id == statement.id()?
            && after.sequence == before.sequence + delta
            && state_point(&durable_after)? == point,
        "actual original V3 prepare result and durable head",
    )?;
    require(
        observed_clocks.len() as u64 == delta,
        "actual original runtime clock census",
    )?;
    let exchanges = external.transcript.lock().unwrap().len() - transport_start;
    require(
        exchanges as u64 == 1 + delta,
        "actual original Current/Advance exchange census",
    )?;
    if delta == 0 {
        require(
            before.raw() == after.raw() && durable_before == durable_after,
            "actual original Replay mutated its complete history or Witness",
        )?;
    } else {
        require(
            durable_after["previous_sequence"] == durable_before["sequence"]
                && durable_after["previous_root"] == durable_before["root"],
            "actual original durable CAS predecessor",
        )?;
    }
    let payload = if delta == 1 {
        Some(after.rows.last().unwrap().payload.clone())
    } else {
        None
    };
    if let Some(raw) = &payload {
        require(
            raw.len() == 866
                && raw[177..217] == put(&observed_clocks[0])
                && raw[217..786] == put(statement),
            "actual original Prepare event binds actual runtime clock and statement",
        )?;
        fs::write(directory.join("new-event.raw"), raw)?;
    }
    fs::write(directory.join("generation-before.raw"), before.raw())?;
    fs::write(directory.join("generation-after.raw"), after.raw())?;
    fs::write(directory.join("body.raw"), &body)?;
    save_json(&directory.join("witness-before.json"), &durable_before)?;
    save_json(&directory.join("witness-after.json"), &durable_after)?;
    writer_released(database)?;
    let answer = json!({"case":name,"candidate":false,"status":0,"id":hex::encode(id),
        "journal_delta":delta,"before_count":before.sequence,"after_count":after.sequence,
        "after_event_root":hex::encode(after.root),"body":hex::encode(&body),"fields":public_fields(&readback),
        "body_identity":identity(&body),"event":payload.as_ref().map(hex::encode),
        "actual_runtime_clocks":observed_clocks.iter().map(|point|hex::encode(put(point))).collect::<Vec<_>>(),
        "actual_witness_exchanges":exchanges,"actual_witness_before":durable_before,"actual_witness_after":durable_after,
        "checkpoint":hex::encode(point_wire(point)),"quarantined":false,"writer_reacquired_with_zero_busy_timeout":true,
        "original_node_funding_claim_callbacks_instrumented":false,"original_public_prepare":true,
        "original_with_recovery_fence_v3":true,"original_public_historical_readback":true,"elapsed_ns":elapsed.as_nanos()});
    save_json(&directory.join("result.json"), &answer)?;
    Ok(answer)
}
fn run_original(inputs_path: &Path, output: &Path) -> AnyResult<Value> {
    new_directory(output)?;
    let inputs = Inputs::load(inputs_path)?;
    let (database, node_path) = inputs.clone_databases(output)?;
    let mut external = External::new(
        &output.join("witness.sqlite"),
        inputs.context,
        inputs.initial,
    )?;
    let mut runtime = ClockRuntime::new()?;
    let clocks = runtime.clocks.clone();
    require(
        hex::encode(runtime.domain) == inputs.manifest["clock_domain"],
        "actual original boot clock domain changed",
    )?;
    let mut node = Node::open(&node_path, settings(), 1)?;
    let store = NativeGenerationStoreV2::open(&database, inputs.configuration.clone())?;
    let client = external.client("original-hot")?;
    let mut hot =
        NodeGenerationOwnerV3::open(&mut node, &mut runtime, store, client, 1, external.pin)?;
    let mut cases = Vec::new();
    for index in 0..4 {
        cases.push(original_case(
            &mut hot,
            &clocks,
            &external,
            &inputs,
            &database,
            index,
            &output.join(format!("case-{index:02}")),
        )?);
    }
    drop(hot);
    drop(node);
    // The unchanged V3 owner keeps its client private. A separate real Current
    // retains an authenticated head for the actual service cold reopen. This
    // extra observation is reported separately from the six V3 operations.
    let mut retained_client = external.client("original-prestop-current")?;
    let retained = retained_client.current()?;
    drop(retained_client);
    external.finish_workers()?;
    external.reopen(retained)?;
    let mut node = Node::open(&node_path, settings(), 1)?;
    let store = NativeGenerationStoreV2::open(&database, inputs.configuration.clone())?;
    let client = external.client("original-cold")?;
    let mut cold =
        NodeGenerationOwnerV3::open(&mut node, &mut runtime, store, client, 1, external.pin)?;
    for index in 4..6 {
        cases.push(original_case(
            &mut cold,
            &clocks,
            &external,
            &inputs,
            &database,
            index,
            &output.join(format!("case-{index:02}")),
        )?);
    }
    drop(cold);
    drop(node);
    external.finish_workers()?;
    require(
        runtime.unexpected_proof_calls == 0,
        "original prepare invoked proof execution",
    )?;
    let transcript = external.transcript.lock().unwrap().clone();
    save_json(&output.join("witness-transcript.json"), &json!(transcript))?;
    require(
        transcript.len() == 11
            && external.completed_service_exchanges == 11
            && transcript.iter().all(|row| row.get("error").is_none()),
        "actual original Unix service transcript census",
    )?;
    require(
        clocks.lock().unwrap().len() == 2,
        "actual original clock calls",
    )?;
    inputs.verify()?;
    let answer = json!({"schema":"trnm.generation-native-mutation-original-observation.v29","status":"ORIGINAL_NORMAL_PASS",
        "candidate":false,"cases":cases,"original_v3_constructor_calls":2,"original_v3_prepare_calls":6,
        "new_durable_successors":2,"replays":4,"actual_runtime_clock_calls":2,
        "actual_witness_exchanges":11,"actual_witness_service_exchanges":external.completed_service_exchanges,
        "owner_witness_exchanges":10,"independent_pre_stop_current_exchanges":1,
        "final_checkpoint":hex::encode(point_wire(original_point(&database,&inputs.configuration)?)),
        "final_witness":durable_state(&external.path)?,"cold_service_reopened":true,
        "retained_cold_checkpoint_source":"separate original authenticated Current",
        "all_initial_inputs_unchanged":true,"candidate_artifact_or_result_supplied":false,
        "all_fault_or_race_domains_qualified":false,"production_activation":false,"whole_chain_native":false});
    save_json(&output.join("result.json"), &answer)?;
    Ok(answer)
}
fn inspect_candidate(inputs_path: &Path, candidate: &Path, output: &Path) -> AnyResult<Value> {
    new_directory(output)?;
    let inputs = Inputs::load(inputs_path)?;
    require(
        candidate.is_absolute() && candidate.is_dir(),
        "absolute completed candidate evidence",
    )?;
    let candidate_result_raw = fs::read(candidate.join("result.json"))?;
    let result: Value = serde_json::from_slice(&candidate_result_raw)?;
    require(
        result["status"] == "NATIVE_NORMAL_PASS"
            && result["original_oracle_executed"] == false
            && result["oracle_result_supplied_to_native"] == false
            && result["cases"].as_array().unwrap().len() == 6,
        "completed independent native observation required before inspection",
    )?;
    let mut cases = Vec::new();
    for (index, (name, statement_index, delta)) in CASES.iter().enumerate() {
        let source = candidate.join(format!("case-{index:02}"));
        let directory = output.join(format!("case-{index:02}"));
        new_directory(&directory)?;
        let case_raw = fs::read(source.join("result.json"))?;
        let observed: Value = serde_json::from_slice(&case_raw)?;
        require(
            observed == result["cases"][index]
                && observed["case"] == *name
                && observed["journal_delta"] == *delta
                && observed["status"] == 0,
            "complete per-case candidate result",
        )?;
        let saved = source.join("generation-after.sqlite");
        let saved_identity = identity(&fs::read(&saved)?);
        let db = directory.join("generation.sqlite");
        clone_generation(&saved, &db)?;
        let raw = snapshot(&Connection::open(&db)?)?;
        require(
            raw.raw() == fs::read(source.join("generation-after.raw"))?,
            "actual copied candidate history differs",
        )?;
        let store = NativeGenerationStoreV2::open(&db, inputs.configuration.clone())?;
        let point = store.recovery_checkpoint_v3()?;
        let point = Checkpoint::new(point.sequence, point.root)?;
        let id = inputs.statements[*statement_index].id()?;
        let readback = store.readback(id)?;
        drop(store);
        let body = public_body(&readback);
        fs::write(directory.join("body.raw"), &body)?;
        let published = fs::read(source.join("output.raw"))?;
        let public_read = fs::read(source.join("public-checkpoint/output.raw"))?;
        require(
            observed["id"] == hex::encode(id)
                && observed["authenticated_checkpoint"] == hex::encode(point_wire(point))
                && published.len() == 104
                && published[..32] == id
                && le64(&published, 32) == raw.sequence
                && published[40..72] == raw.root
                && public_read.len() == 104
                && public_read[..72] == point_wire(point),
            "actual native publication/complete-history recovery checkpoint differs from original",
        )?;
        require(
            identity(&fs::read(&saved)?) == saved_identity
                && fs::read(source.join("result.json"))? == case_raw,
            "post-native inspection changed candidate evidence",
        )?;
        require(
            snapshot(&Connection::open(&db)?)?.raw() == raw.raw(),
            "original observation changed its copied history",
        )?;
        let row = json!({"case":name,"status":0,"id":hex::encode(id),"journal_delta":delta,
            "body":hex::encode(&body),"body_identity":identity(&body),"fields":public_fields(&readback),
            "checkpoint":hex::encode(point_wire(point)),"complete_original_history_accepted":true,
            "native_committed_head_matches":true,"actual_public_checkpoint_matches":true,
            "candidate_sqlite":saved_identity,"candidate_result":identity(&case_raw),
            "candidate_evidence_unchanged":true,"native_calls":0});
        save_json(&directory.join("result.json"), &row)?;
        cases.push(row);
    }
    inputs.verify()?;
    require(
        fs::read(candidate.join("result.json"))? == candidate_result_raw,
        "completed native result changed during inspection",
    )?;
    let answer = json!({"schema":"trnm.generation-native-mutation-candidate-inspection.v29",
        "status":"CANDIDATE_INSPECTION_PASS","cases":cases,"native_calls":0,
        "candidate_result":identity(&candidate_result_raw),"candidate_evidence_unchanged":true,
        "all_initial_inputs_unchanged":true,"original_complete_history_and_public_readback":true,
        "inspection_results_supplied_to_native":false,"original_prepare_called":false,
        "candidate_execution_had_already_completed":true,"production_activation":false,"whole_chain_native":false});
    save_json(&output.join("result.json"), &answer)?;
    Ok(answer)
}

fn run_factory_ownership(
    image: &Path,
    expected_sha: &str,
    inputs_path: &Path,
    output: &Path,
) -> AnyResult<Value> {
    new_directory(output)?;
    let inputs = Inputs::load(inputs_path)?;
    let library = Library::new(image, expected_sha)?;
    save_json(
        &output.join("native-image.json"),
        &json!({
        "image":library.captured_identity,"sealed_memfd":true,
        "direct_native_physical_factory":true,"host_physical_callback_functions":0}),
    )?;
    let binding = WitnessBinding::generation_v3(
        inputs.context,
        1,
        key(73).public_spki(),
        key(74).public_spki(),
    )?;
    let witness_id = key(73).public_key_id();
    let writer_id = key(74).public_key_id();
    let pin = binding.id();
    let mut cases = Vec::new();
    for (index, (name, reserved, invalid_fd, expected, expected_retained)) in [
        ("reserved_nonzero", 1u32, false, 199u64, true),
        (
            "invalid_fd",
            0u32,
            true,
            0x1_0000_0000u64 | libc::EINVAL as u64,
            true,
        ),
        (
            "closed_fd",
            0u32,
            false,
            0x1_0000_0000u64 | libc::EBADF as u64,
            true,
        ),
        ("malformed_gc18", 0u32, false, 100u64, false),
    ]
    .into_iter()
    .enumerate()
    {
        let directory = output.join(format!("case-{index:02}"));
        new_directory(&directory)?;
        let (caller, mut peer) = UnixStream::pair()?;
        let caller_fd = caller.as_raw_fd();
        let flags_before = unsafe { libc::fcntl(caller_fd, libc::F_GETFL) };
        require(flags_before >= 0, "factory ownership actual caller flags")?;
        let mut census = DescriptorLifecycle::new(&caller, &directory)?;
        let signer = native_signer(&library, &writer_id)?;
        let flow = Arc::new(Mutex::new(Vec::new()));
        let mut audit = Box::new(Audit::new(flow.clone()));
        let (argument_fd, closed_fd_probe) = if name == "closed_fd" {
            let probe_fd = unsafe { libc::fcntl(caller_fd, libc::F_DUPFD_CLOEXEC, 256) };
            require(
                probe_fd >= 256,
                "actual high positive descriptor for EBADF probe",
            )?;
            let close_status = unsafe { libc::close(probe_fd) };
            let after_close = unsafe { libc::fcntl(probe_fd, libc::F_GETFD) };
            let error = io::Error::last_os_error().raw_os_error();
            require(
                close_status == 0 && after_close == -1 && error == Some(libc::EBADF),
                "actual descriptor closed and checked before the native constructor",
            )?;
            (
                probe_fd,
                Some(json!({"fd":probe_fd,"dup_cloexec_minimum":256,
                "fixture_duplicate_close_status":close_status,"f_getfd_after_close":after_close,
                "errno_after_close":error,"created_and_closed_before_native_call":true})),
            )
        } else {
            (if invalid_fd { -1 } else { caller_fd }, None)
        };
        let descriptor = OwnedInputs {
            signing: signer,
            fd: argument_fd,
            reserved,
            audit: Some(audit_callback),
            audit_context: (&mut *audit as *mut Audit).cast(),
        };
        // The real truncated GC18 reaches V20 after adoption in the malformed-frame case.
        let packet = *b"GC18";
        let retained = packet;
        let answer = unsafe {
            (library.new)(
                packet.as_ptr(),
                packet.len(),
                pin.as_ptr(),
                witness_id.as_ptr(),
                writer_id.as_ptr(),
                &descriptor,
            )
        };
        fs::write(directory.join("input-before.raw"), retained)?;
        fs::write(directory.join("input-after.raw"), packet)?;
        let flags_after = unsafe { libc::fcntl(caller_fd, libc::F_GETFL) };
        save_json(
            &directory.join("raw-return.json"),
            &json!({
            "case":name,"status":answer.status,"has_owner":!answer.value.is_null(),
            "fd_argument":descriptor.fd,"closed_fd_probe":closed_fd_probe,"reserved_argument":descriptor.reserved,
            "caller_fd":caller_fd,"caller_flags_before":flags_before,"caller_flags_after":flags_after,
            "input_before":identity(&retained),"input_after":identity(&packet),
            "audit_problem":audit.problem}),
        )?;
        census.capture("after_constructor")?;
        let caller_retains_signer = answer.status == 199 || answer.status >> 32 == 1;
        let mut retained_kind = None;
        let mut caller_signer_drop = None;
        if caller_retains_signer {
            // Query and drop only a constructor-retained live key. Never read
            // the consumed signer in the malformed-frame branch.
            retained_kind = Some(unsafe { (library.kind)(signer) });
            caller_signer_drop = Some(unsafe { (library.drop_value)(signer) });
        }
        let mut unexpected_owner_close = None;
        let mut owner_still_live = false;
        if !answer.value.is_null() {
            let code = unsafe { (library.close)(answer.value) };
            unexpected_owner_close = Some(code);
            owner_still_live = code != 0 && code != 118;
            census.capture("after_unexpected_owner_close")?;
        }
        let no_audit = audit.captures.is_empty() && audit.problem.is_none();
        let audit_retention = audit.retain(&directory);
        if owner_still_live {
            Box::leak(audit);
        }
        audit_retention?;
        save_json(&directory.join("flow.json"), &json!(*flow.lock().unwrap()))?;
        save_json(
            &directory.join("signer-disposition.json"),
            &json!({
            "caller_retains_signer":caller_retains_signer,"retained_kind":retained_kind,
            "caller_signer_drop_status":caller_signer_drop,
            "consumed_key_accessed_after":false,
            "constructor_consumption_contract":!caller_retains_signer,
            "signer_allocated_by_same_image":true,
            "unexpected_owner_close":unexpected_owner_close,"owner_still_live":owner_still_live}),
        )?;
        drop(caller);
        census.capture("after_caller_drop")?;
        peer.set_read_timeout(Some(Duration::from_secs(2)))?;
        let mut byte = [0u8; 1];
        let peer_read = peer.read(&mut byte);
        let (peer_bytes, peer_error) = match peer_read {
            Ok(bytes) => (Some(bytes), None),
            Err(error) => (None, Some(error.to_string())),
        };
        let stages_match = census.stages.len() == 3
            && census.stages[0]["phase"] == "before_constructor"
            && census.stages[1]["phase"] == "after_constructor"
            && census.stages[2]["phase"] == "after_caller_drop"
            && census.stages[0]["fds"] == json!([caller_fd])
            && census.stages[1]["fds"] == json!([caller_fd])
            && census.stages[2]["fds"] == json!([])
            && census.stages[0]["count"] == 1
            && census.stages[1]["count"] == 1
            && census.stages[2]["count"] == 0;
        let passed = answer.status == expected
            && answer.value.is_null()
            && packet == retained
            && flags_after == flags_before
            && caller_retains_signer == expected_retained
            && (if expected_retained {
                retained_kind == Some(2) && caller_signer_drop == Some(0)
            } else {
                retained_kind.is_none() && caller_signer_drop.is_none()
            })
            && no_audit
            && stages_match
            && peer_bytes == Some(0)
            && peer_error.is_none();
        save_json(
            &directory.join("descriptors.json"),
            &json!({
            "schema":"trnm.generation-native-mutation-factory-descriptors.v29",
            "status":if passed {"PASS"} else {"FAIL"},
            "socket_device":census.socket_device,"socket_inode":census.socket_inode,"caller_fd":caller_fd,
            "readonly_procfs_fstat":true,"inside_request_timing":false,"stages":census.stages,
            "peer_read_bytes_after_caller_drop":peer_bytes,"peer_error":peer_error}),
        )?;
        let row = json!({"case":name,"status":answer.status,"expected_status":expected,
            "has_owner":!answer.value.is_null(),"caller_flags_unchanged":flags_after == flags_before,
            "caller_retains_signer":caller_retains_signer,"retained_kind":retained_kind,
            "caller_signer_drop_status":caller_signer_drop,"consumed_key_accessed_after":false,
            "signer_allocated_by_same_image":true,"constructor_consumption_contract":!caller_retains_signer,
            "fd_alias_counts":census.stages.iter().map(|row|row["count"].clone()).collect::<Vec<_>>(),
            "peer_eof_after_caller_drop":peer_bytes == Some(0),"input_unchanged":packet == retained,
            "native_audit_empty":no_audit,"host_physical_callback_functions":0,
            "native_calls":1,"pass":passed});
        save_json(&directory.join("result.json"), &row)?;
        cases.push(row);
        require(passed, "actual V29 factory ownership rejection contract")?;
    }
    inputs.verify()?;
    require(
        identity(&fs::read(image)?) == library.captured_identity,
        "factory ownership image changed",
    )?;
    let result = json!({"schema":"trnm.generation-native-mutation-factory-ownership.v29",
        "status":"FACTORY_OWNERSHIP_PASS","image":library.captured_identity,"cases":cases,
        "native_constructor_calls":4,"retained_signer_cases":3,"consumed_signer_cases":1,
        "host_physical_callback_functions":0,"native_physical_provider":true,
        "original_oracle_executed":false,"all_factory_error_domains_qualified":false,
        "complete_normal_profile_included":false,"normal_profile_census_changed":false,
        "all_initial_inputs_unchanged":true,"production_activation":false,"whole_chain_native":false});
    save_json(&output.join("result.json"), &result)?;
    Ok(result)
}

fn main() -> AnyResult<()> {
    require(
        cfg!(all(target_os = "linux", target_arch = "x86_64")),
        "actual Linux x86-64 native observation required",
    )?;
    let args: Vec<_> = env::args_os().collect();
    let mode = args.get(1).and_then(|v| v.to_str());
    let result = match (mode,args.len()) {
        (Some("--faults-native"),6) => run_mutation_faults_native(&PathBuf::from(&args[2]),
            args[3].to_str().ok_or_else(||io::Error::other("native SHA256"))?,
            &PathBuf::from(&args[4]),&PathBuf::from(&args[5]))?,
        (Some("--faults-original"),4) => run_mutation_faults_original(&PathBuf::from(&args[2]),&PathBuf::from(&args[3]))?,
        (Some("--inspect-errors"),5) => inspect_mutation_errors(&PathBuf::from(&args[2]),
            &PathBuf::from(&args[3]),&PathBuf::from(&args[4]))?,
        (Some("--inputs"),3) => make_inputs(&PathBuf::from(&args[2]))?,
        (Some("--native"),6) => run_native(&PathBuf::from(&args[2]),
            args[3].to_str().ok_or_else(||io::Error::other("native SHA256"))?,
            &PathBuf::from(&args[4]),&PathBuf::from(&args[5]))?,
                (Some("--factory-ownership"), 6) => run_factory_ownership(
            &PathBuf::from(&args[2]),
            args[3].to_str().ok_or_else(||io::Error::other("native SHA256"))?,
            &PathBuf::from(&args[4]),&PathBuf::from(&args[5]))?,
(Some("--original"),4) => run_original(&PathBuf::from(&args[2]),&PathBuf::from(&args[3]))?,
        (Some("--inspect-candidate"),5) => inspect_candidate(&PathBuf::from(&args[2]),
            &PathBuf::from(&args[3]),&PathBuf::from(&args[4]))?,
        (Some("--inspect-failure"),5) => inspect_failure(&PathBuf::from(&args[2]),
            &PathBuf::from(&args[3]),&PathBuf::from(&args[4]))?,
        _ => return Err(io::Error::other("usage: DRIVER --faults-native IMAGE SHA INPUTS FRESH | --faults-original INPUTS FRESH | --inspect-errors INPUTS CANDIDATE FRESH | --inputs FRESH | --native IMAGE SHA INPUTS FRESH | --factory-ownership IMAGE SHA INPUTS FRESH | --original INPUTS FRESH | --inspect-candidate INPUTS CANDIDATE FRESH | --inspect-failure INPUTS FAILED_CANDIDATE FRESH").into()),
    };
    println!("{}", serde_json::to_string(&result)?);
    Ok(())
}

// Read retained failure evidence after the failed observer process has exited.
// This never retries a native mutation and cannot recover an unrecorded close
// return code or destructor count from the already terminated process.
fn inspect_failure(inputs_path: &Path, candidate: &Path, output: &Path) -> AnyResult<Value> {
    new_directory(output)?;
    let inputs = Inputs::load(inputs_path)?;
    require(
        candidate.is_absolute() && candidate.is_dir() && !candidate.join("result.json").exists(),
        "incomplete failed native observation required",
    )?;
    let mut failed = None;
    for index in 0..6 {
        let case = candidate.join(format!("case-{index:02}"));
        if !case.join("call.json").is_file() {
            break;
        }
        let call: Value = serde_json::from_slice(&fs::read(case.join("call.json"))?)?;
        if call["status"] != 0 {
            failed = Some((index, case, call));
            break;
        }
    }
    let (index, case, call) =
        failed.ok_or_else(|| io::Error::other("retained failed actual native call missing"))?;
    let before = fs::read(case.join("generation-before.raw"))?;
    let at_return = fs::read(case.join("generation-after.raw"))?;
    let request_before = fs::read(case.join("input-before.raw"))?;
    let request_after = fs::read(case.join("input-after.raw"))?;
    let published = fs::read(case.join("output.raw"))?;
    require(
        request_before == request_after && published == [0xa5; 104],
        "failed native mutation altered complete caller buffers",
    )?;
    let database = candidate.join("generation.sqlite");
    let now = snapshot(&Connection::open(&database)?)?.raw();
    let point = original_point(&database, &inputs.configuration)?;
    let durable_now = durable_state(&candidate.join("witness.sqlite"))?;
    let durable_at_return: Value =
        serde_json::from_slice(&fs::read(case.join("witness-after.json"))?)?;
    let durable_before: Value =
        serde_json::from_slice(&fs::read(case.join("witness-before.json"))?)?;
    writer_released(&database)?;
    require(
        fixture_descriptors(&database)?.is_empty()
            && snapshot(&Connection::open(&database)?)?.raw() == now,
        "post-failure read/lock inspection changed the complete history or retained descriptors",
    )?;
    fs::write(output.join("generation-current.raw"), &now)?;
    save_json(&output.join("witness-current.json"), &durable_now)?;
    let nodes: Value = serde_json::from_slice(&fs::read(case.join("node.json"))?)?;
    let answer = json!({"schema":"trnm.generation-native-mutation-post-failure-observation.v29",
        "status":"POST_FAILURE_OBSERVATION_PASS","normal_gate_pass":false,"failed_case_index":index,
        "failed_case":CASES[index].0,"original_call":call,"whole_input_unchanged":true,
        "whole_output_unchanged":true,"output_bytes_checked":104,"writer_reacquired_with_zero_busy_timeout":true,
        "sqlite_descriptors_after":[],"resource_check_after_observer_process_exit":true,
        "native_close_status_observed":false,"physical_destructor_count_observed":false,
        "actual_node_calls":nodes["calls"].as_array().unwrap().len(),
        "complete_history_unchanged_from_before":before == now,
        "complete_history_unchanged_since_call_return":at_return == now,
        "actual_witness_unchanged_from_before":durable_before == durable_now,
        "actual_witness_unchanged_since_call_return":durable_at_return == durable_now,
        "actual_local_checkpoint":hex::encode(point_wire(point)),
        "actual_witness_checkpoint_observation":hex::encode(point_wire(state_point(&durable_now)?)),
        "local_equals_observed_witness":point == state_point(&durable_now)?,
        "observed_witness_is_authenticated_current":false,"original_complete_history_accepted":true,
        "native_calls":0,"native_mutation_retried":false,"production_activation":false,"whole_chain_native":false});
    inputs.verify()?;
    save_json(&output.join("result.json"), &answer)?;
    Ok(answer)
}

// Six real failure cases. The peer controls only its own socket and authority.
// A public original cancel is used solely as a labelled external conflict actor.
const MUTATION_ERROR_CASES: [&str; 6] = [
    "constructor_checkpoint_mismatch",
    "current_eof",
    "clock_failure_retry",
    "transaction_head_change",
    "advance_before_commit",
    "advance_after_commit",
];
struct MutationScript {
    directory: PathBuf,
    database: PathBuf,
    configuration: ConfigurationV2,
    cancel_id: Hash,
    case: String,
    armed: bool,
    received: usize,
    events: Vec<Value>,
}
struct MutationLoggedTransport {
    inner: ConnectedWitnessTransport,
    label: String,
    transcript: Arc<Mutex<Vec<Value>>>,
}
impl WitnessTransport for MutationLoggedTransport {
    fn exchange(&mut self, request: &[u8], until: Instant) -> trnm_pon_node::Result<Vec<u8>> {
        let began = Instant::now();
        let answer = self.inner.exchange(request, until);
        let mut row = json!({"client":self.label,"request":hex::encode(request),
            "seconds":began.elapsed().as_secs_f64(),"actual_unix_stream":true,
            "native_physical_provider":false});
        match &answer {
            Ok(reply) => row["reply"] = json!(hex::encode(reply)),
            Err(error) => row["error"] = json!(error.to_string()),
        }
        self.transcript.lock().unwrap().push(row);
        answer
    }
}
impl External {
    fn install_mutation_script(
        &mut self,
        directory: &Path,
        database: &Path,
        inputs: &Inputs,
        case: &str,
    ) -> AnyResult<Arc<Mutex<MutationScript>>> {
        let script = Arc::new(Mutex::new(MutationScript {
            directory: directory.to_path_buf(),
            database: database.to_path_buf(),
            configuration: inputs.configuration.clone(),
            cancel_id: inputs.statements[0].id()?,
            case: case.into(),
            armed: false,
            received: 0,
            events: Vec::new(),
        }));
        self.mutation_script = Some(script.clone());
        Ok(script)
    }
    fn scripted_stream(&mut self, label: &str) -> AnyResult<UnixStream> {
        let (client, mut server) = UnixStream::pair()?;
        let script = self.mutation_script.as_ref().unwrap().clone();
        let service = self.service.as_ref().unwrap().clone();
        let witness_path = self.path.clone();
        let closes = self.provider_closes.clone();
        let label = label.to_owned();
        self.workers.push(thread::spawn(move || -> Result<usize, String> {
            let mut work = || -> AnyResult<usize> {
                // Peer supervision only; unchanged immutable client 250 ms budget.
                server.set_read_timeout(Some(Duration::from_secs(5)))?;
                server.set_write_timeout(Some(Duration::from_secs(5)))?;
                let mut received = 0;
                loop {
                    let mut first = [0u8; 1];
                    let n = server.read(&mut first)?;
                    if n == 0 {
                        closes.lock().unwrap().push(json!({"client":label,
                            "peer_eof_after_owner_and_caller_close":true,
                            "actual_requests_received":received,"peer_closed_for_fault":false}));
                        return Ok(received);
                    }
                    let (sequence, directory) = {
                        let mut s = script.lock().unwrap();
                        let sequence = s.received; s.received += 1;
                        (sequence, s.directory.join(format!("peer-{sequence:03}")))
                    };
                    new_directory(&directory)?;
                    let mut request = vec![0u8; 3554]; request[0] = first[0];
                    let mut at = 1;
                    while at < request.len() {
                        match server.read(&mut request[at..]) {
                            Ok(0) => break,
                            Ok(n) => at += n,
                            Err(error) => {
                                fs::write(directory.join("request.raw"), &request[..at])?;
                                save_json(&directory.join("read-error.json"), &json!({
                                    "error":error.to_string(),"bytes":at}))?;
                                return Err(error.into());
                            }
                        }
                    }
                    fs::write(directory.join("request.raw"), &request[..at])?;
                    require(at == 3554, "script peer received incomplete signed request")?;
                    let operation = request[4];
                    let (fault, database, configuration, cancel_id) = {
                        let mut s = script.lock().unwrap();
                        let trigger = s.armed && match s.case.as_str() {
                            "current_eof" | "transaction_head_change" => operation == 1,
                            "advance_before_commit" | "advance_after_commit" => operation == 2,
                            _ => false,
                        };
                        let fault = if trigger { s.case.clone() } else { String::new() };
                        if trigger { s.armed = false; }
                        (fault, s.database.clone(), s.configuration.clone(), s.cancel_id)
                    };
                    let before = durable_state(&witness_path)?;
                    save_json(&directory.join("witness-before.json"), &before)?;
                    let skipped = fault == "current_eof" || fault == "advance_before_commit";
                    let reply = if skipped { None } else {
                        let answer = service.lock().unwrap().handle(&request,
                            Instant::now() + Duration::from_secs(5));
                        match answer {
                            Ok(reply) => { fs::write(directory.join("signed-reply.raw"), &reply)?; Some(reply) }
                            Err(error) => {
                                save_json(&directory.join("handle-error.json"),
                                    &json!({"error":error.to_string()}))?;
                                return Err(error.into());
                            }
                        }
                    };
                    let mut external_cancel = Value::Null;
                    if fault == "transaction_head_change" {
                        let history_before = snapshot(&Connection::open(&database)?)?;
                        fs::write(directory.join("external-before.raw"), history_before.raw())?;
                        let mut writer = NativeGenerationStoreV2::open(&database, configuration)?;
                        let outcome = writer.cancel(cancel_id, [61u8; 32]); drop(writer);
                        let history_after = snapshot(&Connection::open(&database)?)?;
                        fs::write(directory.join("external-after.raw"), history_after.raw())?;
                        external_cancel = json!({"public_original_cancel_as_conflict_actor":true,
                            "target_id":hex::encode(cancel_id),"reason":hex::encode([61u8;32]),
                            "error":outcome.as_ref().err().map(ToString::to_string),
                            "before_count":history_before.sequence,"after_count":history_after.sequence,
                            "after_authenticated_current_before_reply":true});
                        save_json(&directory.join("external-writer.json"), &external_cancel)?;
                        outcome?;
                    }
                    let after = durable_state(&witness_path)?;
                    save_json(&directory.join("witness-after.json"), &after)?;
                    let drop_reply = skipped || fault == "advance_after_commit";
                    let mut row = json!({"index":sequence,"client":label,"operation":operation,
                        "request":hex::encode(&request),"request_identity":identity(&request),
                        "fault":if fault.is_empty() {Value::Null} else {json!(fault)},
                        "durable_service_called":!skipped,"reply_sent":!drop_reply,
                        "reply":reply.as_ref().map(hex::encode),"witness_before":before,
                        "witness_after":after,"external_cancel":external_cancel,
                        "actual_unix_stream":true,"client_budget_ns":250000000u64,
                        "peer_supervision_seconds":5,"host_physical_callback_functions":0});
                    if let Some(bytes) = &reply { row["reply_identity"] = identity(bytes); }
                    save_json(&directory.join("outcome-before-send.json"), &row)?;
                    received += 1;
                    if !drop_reply {
                        let outcome = server.write_all(reply.as_ref().unwrap());
                        save_json(&directory.join("send.json"), &json!({
                            "error":outcome.as_ref().err().map(ToString::to_string),
                            "bytes":reply.as_ref().unwrap().len()}))?;
                        outcome?;
                    }
                    script.lock().unwrap().events.push(row);
                    if drop_reply {
                        closes.lock().unwrap().push(json!({"client":label,
                            "peer_eof_after_owner_and_caller_close":false,
                            "actual_requests_received":received,"peer_closed_for_fault":true,
                            "fault":fault,"durable_service_called":!skipped}));
                        return Ok(received);
                    }
                }
            };
            work().map_err(|error| error.to_string())
        }));
        Ok(client)
    }
}
fn mutation_raw_result(directory: &Path) -> AnyResult<Value> {
    Ok(serde_json::from_slice(&fs::read(
        directory.join("raw-return.json"),
    )?)?)
}
fn mutation_constructor_rejection(
    error: Option<String>,
    directory: &Path,
    expected_status: u64,
) -> AnyResult<Value> {
    let raw = mutation_raw_result(directory)?;
    let descriptors: Value =
        serde_json::from_slice(&fs::read(directory.join("descriptors.json"))?)?;
    let row = json!({"error":error,"raw":raw,"descriptors":descriptors});
    save_json(&directory.join("rejection.json"), &row)?;
    require(
        row["error"].is_string() && raw["status"] == expected_status && raw["has_owner"] == false,
        "actual constructor failure status/ownership differs",
    )?;
    require(
        descriptors["stages"].as_array().is_some_and(|s| {
            s.len() == 3
                && s[0]["phase"] == "before_constructor"
                && s[0]["count"] == 1
                && s[1]["phase"] == "after_constructor"
                && s[1]["count"] == 1
                && s[2]["phase"] == "after_caller_drop"
                && s[2]["count"] == 0
        }),
        "rejected actual factory retained a duplicate",
    )?;
    Ok(row)
}

fn run_mutation_faults_native(
    image: &Path,
    expected_sha: &str,
    inputs_path: &Path,
    output: &Path,
) -> AnyResult<Value> {
    new_directory(output)?;
    let inputs = Inputs::load(inputs_path)?;
    let library = Library::new(image, expected_sha)?;
    save_json(
        &output.join("native-image.json"),
        &json!({"image":library.captured_identity,
        "sealed_memfd":true,"direct_native_physical_factory":true,"host_physical_callback_functions":0}),
    )?;
    let mut cases = Vec::new();
    for (index, name) in MUTATION_ERROR_CASES.iter().enumerate() {
        let directory = output.join(format!("case-{index:02}"));
        new_directory(&directory)?;
        let (database, node_path) = inputs.clone_databases(&directory)?;
        let initial = snapshot(&Connection::open(&database)?)?;
        fs::write(directory.join("generation-initial.raw"), initial.raw())?;
        let initial_point = if index == 0 {
            let mut root = inputs.initial.root;
            root[0] ^= 1;
            Checkpoint::new(inputs.initial.sequence, root)?
        } else {
            inputs.initial
        };
        let mut external = External::new(
            &directory.join("witness.sqlite"),
            inputs.context,
            initial_point,
        )?;
        let script = external.install_mutation_script(&directory, &database, &inputs, name)?;
        let mut runtime = ClockRuntime::new()?;
        require(
            hex::encode(runtime.domain) == inputs.manifest["clock_domain"],
            "failure fixture immutable real boot clock domain differs",
        )?;
        let mut node = Node::open(&node_path, settings(), 1)?;
        let constructor = directory.join("constructor-hot");
        let opened = NativeOwner::new(
            &library,
            &mut external,
            &database,
            &inputs.configuration,
            inputs.journal,
            &constructor,
            "native-hot",
        );
        let mut calls = Vec::new();
        let mut cold_constructor = Value::Null;
        let constructor_observation;
        if index == 0 {
            let error = match opened {
                Ok(mut unexpected) => {
                    unexpected.close()?;
                    None
                }
                Err(error) => Some(error.to_string()),
            };
            constructor_observation = mutation_constructor_rejection(error, &constructor, 111)?;
        } else {
            let mut owner = opened?;
            constructor_observation = mutation_raw_result(&constructor)?;
            if index == 3 {
                let setup = owner.mutation_error_prepare(
                    &external,
                    &mut node,
                    &mut runtime,
                    &inputs.configuration,
                    inputs.journal,
                    &inputs.statements[0],
                    "setup",
                    &directory.join("setup"),
                )?;
                require(
                    setup["status"] == 0 && setup["after_count"] == 1,
                    "transaction conflict requires an actual committed prepared record",
                )?;
                calls.push(json!({"directory":"setup","observation":setup}));
            }
            if index == 2 {
                runtime
                    .fail_next_clock
                    .store(true, std::sync::atomic::Ordering::SeqCst);
            } else {
                script.lock().unwrap().armed = true;
            }
            let statement_index = usize::from(index == 3);
            let primary = owner.mutation_error_prepare(
                &external,
                &mut node,
                &mut runtime,
                &inputs.configuration,
                inputs.journal,
                &inputs.statements[statement_index],
                "primary",
                &directory.join("primary"),
            )?;
            calls.push(json!({"directory":"primary","observation":primary}));
            require(
                primary["status"].as_u64().is_some_and(|v| v != 0)
                    && primary["whole_output_unchanged"] == true,
                "expected mutation fault did not fail without success publication",
            )?;
            let received_before = script.lock().unwrap().received;
            if index == 2 {
                require(
                    primary["fenced"] == 0
                        && primary["history_unchanged"] == true
                        && primary["witness_unchanged"] == true
                        && primary["actual_node_actions"] == json!([1]),
                    "uncommitted Node clock error must remain retryable",
                )?;
                let retry = owner.mutation_error_prepare(
                    &external,
                    &mut node,
                    &mut runtime,
                    &inputs.configuration,
                    inputs.journal,
                    &inputs.statements[0],
                    "retry",
                    &directory.join("retry"),
                )?;
                calls.push(json!({"directory":"retry","observation":retry}));
                require(
                    retry["status"] == 0
                        && retry["fenced"] == 0
                        && retry["before_count"] == 0
                        && retry["after_count"] == 1,
                    "same-identity prepare must succeed after one actual callback error",
                )?;
            } else {
                require(
                    primary["fenced"] == 1,
                    "uncertain mutation must quarantine its owner",
                )?;
                let followup = owner.mutation_error_prepare(
                    &external,
                    &mut node,
                    &mut runtime,
                    &inputs.configuration,
                    inputs.journal,
                    &inputs.statements[statement_index],
                    "followup",
                    &directory.join("followup"),
                )?;
                let received_after = script.lock().unwrap().received;
                save_json(
                    &directory.join("followup-peer-census.json"),
                    &json!({"before":received_before,"after":received_after}),
                )?;
                calls.push(json!({"directory":"followup","observation":followup}));
                require(
                    followup["status"] == 109
                        && followup["fenced"] == 1
                        && followup["actual_node_calls"] == 0
                        && followup["physical_actions"] == json!([])
                        && followup["history_unchanged"] == true
                        && followup["witness_unchanged"] == true
                        && received_after == received_before,
                    "quarantined followup must perform no Node mutation or physical exchange",
                )?;
            }
            owner.close()?;
            drop(owner);
            if index == 4 || index == 5 {
                let cold_path = directory.join("constructor-cold");
                let opened = NativeOwner::new(
                    &library,
                    &mut external,
                    &database,
                    &inputs.configuration,
                    inputs.journal,
                    &cold_path,
                    "native-cold",
                );
                if index == 4 {
                    let error = match opened {
                        Ok(mut unexpected) => {
                            unexpected.close()?;
                            None
                        }
                        Err(error) => Some(error.to_string()),
                    };
                    cold_constructor = mutation_constructor_rejection(error, &cold_path, 111)?;
                } else {
                    let mut cold = opened?;
                    cold_constructor = mutation_raw_result(&cold_path)?;
                    let retry = cold.mutation_error_prepare(
                        &external,
                        &mut node,
                        &mut runtime,
                        &inputs.configuration,
                        inputs.journal,
                        &inputs.statements[0],
                        "cold-replay",
                        &directory.join("cold-replay"),
                    )?;
                    calls.push(json!({"directory":"cold-replay","observation":retry}));
                    require(
                        retry["status"] == 0
                            && retry["before_count"] == 1
                            && retry["after_count"] == 1
                            && retry["history_unchanged"] == true
                            && retry["witness_unchanged"] == true
                            && retry["actual_node_actions"] == json!([3]),
                        "cold owner must authenticate committed Advance and Replay without another append",
                    )?;
                    cold.close()?;
                }
            }
        }
        drop(node);
        mutation_save_final(&database, &directory)?;
        let peer = mutation_finish_peer(&mut external, &script, &directory)?;
        let final_history = snapshot(&Connection::open(&database)?)?;
        let row = json!({"case":name,"candidate":true,"constructor":constructor_observation,
            "calls":calls,"cold_constructor":cold_constructor,"peer":peer,
            "final_count":final_history.sequence,"final_witness":durable_state(&external.path)?,
            "actual_runtime_clock_calls":runtime.clocks.lock().unwrap().len(),
            "actual_runtime_clock_failures":runtime.failed_clocks.load(std::sync::atomic::Ordering::SeqCst),
            "unexpected_proof_calls":runtime.unexpected_proof_calls,
            "native_physical_provider":true,"read_only_native_audit":true,
            "host_physical_callback_functions":0,"original_oracle_executed":false,
            "external_public_cancel_actor":index == 3,"cold_owner_reopened":index == 4 || index == 5,
            "cold_service_reopened":false,"all_raw_retained_before_assertion":true});
        save_json(&directory.join("result.json"), &row)?;
        require(
            runtime.unexpected_proof_calls == 0,
            "prepare failure invoked proof execution",
        )?;
        cases.push(row);
    }
    inputs.verify()?;
    let result = json!({"schema":"trnm.generation-native-mutation-errors.v29.2",
        "status":"NATIVE_MUTATION_ERRORS_PASS","candidate":true,"cases":cases,
        "case_roster":MUTATION_ERROR_CASES,"constructor_calls":8,"prepare_calls":12,
        "public_checkpoint_calls":12,"actual_witness_requests":20,
        "fixed_client_budget_ns":250000000u64,"all_initial_inputs_unchanged":true,
        "native_physical_provider":true,"host_physical_callback_functions":0,
        "original_oracle_executed":false,"oracle_result_supplied_to_native":false,
        "external_public_cancel_actor_cases":1,"all_error_domains_qualified":false,
        "production_activation":false,"whole_chain_native":false});
    save_json(&output.join("result.json"), &result)?;
    Ok(result)
}
fn mutation_save_final(database: &Path, directory: &Path) -> AnyResult<()> {
    let observed = snapshot(&Connection::open(database)?)?;
    fs::write(directory.join("generation-final.raw"), observed.raw())?;
    clone_generation(database, &directory.join("generation-final.sqlite"))?;
    writer_released(database)?;
    require(
        fixture_descriptors(database)?.is_empty(),
        "failure batch left SQLite descriptors",
    )
}
fn mutation_finish_peer(
    external: &mut External,
    script: &Arc<Mutex<MutationScript>>,
    directory: &Path,
) -> AnyResult<Value> {
    let joined = external.finish_workers();
    let s = script.lock().unwrap();
    save_json(&directory.join("peer-transcript.json"), &json!(s.events))?;
    save_json(
        &directory.join("witness-transcript.json"),
        &json!(external.transcript.lock().unwrap().clone()),
    )?;
    save_json(
        &directory.join("peer-closes.json"),
        &json!(external.provider_closes.lock().unwrap().clone()),
    )?;
    let outcome = json!({"received":s.received,"recorded":s.events.len(),
        "worker_requests":external.completed_service_exchanges,"fault_still_armed":s.armed,
        "join_error":joined.as_ref().err().map(ToString::to_string)});
    save_json(&directory.join("peer-result.json"), &outcome)?;
    joined?;
    require(
        s.received == s.events.len() && s.received == external.completed_service_exchanges,
        "actual failure peer transcript is incomplete",
    )?;
    Ok(outcome)
}

fn mutation_snapshot_readback(
    saved: &Path,
    raw_path: &Path,
    directory: &Path,
    inputs: &Inputs,
) -> AnyResult<Value> {
    new_directory(directory)?;
    let saved_identity = identity(&fs::read(saved)?);
    let raw = fs::read(raw_path)?;
    let copy = directory.join("generation.sqlite");
    clone_generation(saved, &copy)?;
    let observed = snapshot(&Connection::open(&copy)?)?;
    fs::write(directory.join("generation.raw"), observed.raw())?;
    let store = NativeGenerationStoreV2::open(&copy, inputs.configuration.clone())?;
    let point = store.recovery_checkpoint_v3()?;
    let point = Checkpoint::new(point.sequence, point.root)?;
    let mut records = Vec::new();
    for (index, statement) in inputs.statements.iter().enumerate() {
        let id = statement.id()?;
        let outcome = store.readback(id);
        let mut row = json!({"statement_index":index,"id":hex::encode(id),
            "error":outcome.as_ref().err().map(ToString::to_string)});
        if let Ok(readback) = outcome {
            let body = public_body(&readback);
            let name = format!("record-{index}.body.raw");
            fs::write(directory.join(&name), &body)?;
            row["fields"] = public_fields(&readback);
            row["body"] = json!(hex::encode(&body));
            row["body_file"] = json!(name);
            row["body_identity"] = identity(&body);
        }
        records.push(row);
    }
    drop(store);
    let answer = json!({"checkpoint":hex::encode(point_wire(point)),"records":records,
        "source_sqlite":saved_identity,"source_raw":identity(&raw),
        "complete_original_history_accepted":true,"native_calls":0,
        "source_unchanged":identity(&fs::read(saved)?) == saved_identity,
        "copy_history_unchanged":snapshot(&Connection::open(&copy)?)?.raw() == raw,
        "original_public_readback":true});
    save_json(&directory.join("result.json"), &answer)?;
    require(
        observed.raw() == raw
            && answer["source_unchanged"] == true
            && answer["copy_history_unchanged"] == true,
        "read-only original history/readback changed or rejected the retained journal",
    )?;
    Ok(answer)
}

fn mutation_original_prepare(
    owner: &mut NodeGenerationOwnerV3<'_, ClockRuntime>,
    clocks: &Arc<Mutex<Vec<ClockCheckpointV2>>>,
    external: &External,
    inputs: &Inputs,
    database: &Path,
    statement_index: usize,
    label: &str,
    directory: &Path,
) -> AnyResult<Value> {
    new_directory(directory)?;
    let before = snapshot(&Connection::open(database)?)?;
    let witness_before = durable_state(&external.path)?;
    let clock_start = clocks.lock().unwrap().len();
    let transport_start = external.transcript.lock().unwrap().len();
    let statement = &inputs.statements[statement_index];
    let retained = put(statement);
    let began = Instant::now();
    let outcome = owner.prepare(statement.clone());
    let elapsed = began.elapsed();
    let quarantined = owner.is_quarantined();
    let raw = json!({"success":outcome.is_ok(),"error":outcome.as_ref().err().map(ToString::to_string),
        "id":outcome.as_ref().ok().map(hex::encode),"quarantined":quarantined,
        "elapsed_ns":elapsed.as_nanos(),"statement_index":statement_index});
    fs::write(directory.join("input-before.raw"), &retained)?;
    fs::write(directory.join("input-after.raw"), put(statement))?;
    save_json(&directory.join("raw-return.json"), &raw)?;
    fs::write(directory.join("generation-before.raw"), before.raw())?;
    let after = snapshot(&Connection::open(database)?)?;
    let witness_after = durable_state(&external.path)?;
    fs::write(directory.join("generation-after.raw"), after.raw())?;
    save_json(&directory.join("witness-before.json"), &witness_before)?;
    save_json(&directory.join("witness-after.json"), &witness_after)?;
    clone_generation(database, &directory.join("generation-after.sqlite"))?;
    let readback = mutation_snapshot_readback(
        &directory.join("generation-after.sqlite"),
        &directory.join("generation-after.raw"),
        &directory.join("readback"),
        inputs,
    )?;
    let observed_clocks = clocks.lock().unwrap()[clock_start..].to_vec();
    let answer = json!({"case":label,"candidate":false,"raw":raw,
        "success":outcome.is_ok(),"error":outcome.as_ref().err().map(ToString::to_string),
        "quarantined":quarantined,"elapsed_ns":elapsed.as_nanos(),
        "before_count":before.sequence,"after_count":after.sequence,
        "history_unchanged":before.raw() == after.raw(),"witness_unchanged":witness_before == witness_after,
        "witness_before":witness_before,"witness_after":witness_after,
        "actual_witness_requests":external.transcript.lock().unwrap().len() - transport_start,
        "actual_runtime_clocks":observed_clocks.iter().map(|p|hex::encode(put(p))).collect::<Vec<_>>(),
        "readback":readback,"original_public_prepare":true,"original_with_recovery_fence_v3":true,
        "original_node_funding_claim_callbacks_instrumented":false});
    save_json(&directory.join("result.json"), &answer)?;
    writer_released(database)?;
    Ok(answer)
}

fn run_mutation_faults_original(inputs_path: &Path, output: &Path) -> AnyResult<Value> {
    new_directory(output)?;
    let inputs = Inputs::load(inputs_path)?;
    let mut cases = Vec::new();
    for (index, name) in MUTATION_ERROR_CASES.iter().enumerate() {
        let directory = output.join(format!("case-{index:02}"));
        new_directory(&directory)?;
        let (database, node_path) = inputs.clone_databases(&directory)?;
        fs::write(
            directory.join("generation-initial.raw"),
            snapshot(&Connection::open(&database)?)?.raw(),
        )?;
        let initial_point = if index == 0 {
            let mut root = inputs.initial.root;
            root[0] ^= 1;
            Checkpoint::new(inputs.initial.sequence, root)?
        } else {
            inputs.initial
        };
        let mut external = External::new(
            &directory.join("witness.sqlite"),
            inputs.context,
            initial_point,
        )?;
        let script = external.install_mutation_script(&directory, &database, &inputs, name)?;
        let mut runtime = ClockRuntime::new()?;
        require(
            hex::encode(runtime.domain) == inputs.manifest["clock_domain"],
            "original failure immutable real boot clock differs",
        )?;
        let clocks = runtime.clocks.clone();
        let clock_arm = runtime.fail_next_clock.clone();
        let clock_failures = runtime.failed_clocks.clone();
        let mut node = Node::open(&node_path, settings(), 1)?;
        let constructor = directory.join("constructor-hot");
        new_directory(&constructor)?;
        let store = NativeGenerationStoreV2::open(&database, inputs.configuration.clone())?;
        let client = external.client("original-hot")?;
        let began = Instant::now();
        let opened =
            NodeGenerationOwnerV3::open(&mut node, &mut runtime, store, client, 1, external.pin);
        let constructor_observation = json!({"success":opened.is_ok(),
            "error":opened.as_ref().err().map(ToString::to_string),"elapsed_ns":began.elapsed().as_nanos(),
            "original_public_owner_open":true});
        save_json(
            &constructor.join("raw-return.json"),
            &constructor_observation,
        )?;
        let mut calls = Vec::new();
        let mut cold_constructor = Value::Null;
        if index == 0 {
            require(
                opened.is_err(),
                "original constructor must reject checkpoint mismatch",
            )?;
            drop(opened);
        } else {
            let mut owner = opened?;
            if index == 3 {
                let setup = mutation_original_prepare(
                    &mut owner,
                    &clocks,
                    &external,
                    &inputs,
                    &database,
                    0,
                    "setup",
                    &directory.join("setup"),
                )?;
                require(
                    setup["success"] == true && setup["after_count"] == 1,
                    "original conflict requires a real prepared record",
                )?;
                calls.push(json!({"directory":"setup","observation":setup}));
            }
            if index == 2 {
                clock_arm.store(true, std::sync::atomic::Ordering::SeqCst);
            } else {
                script.lock().unwrap().armed = true;
            }
            let statement_index = usize::from(index == 3);
            let primary = mutation_original_prepare(
                &mut owner,
                &clocks,
                &external,
                &inputs,
                &database,
                statement_index,
                "primary",
                &directory.join("primary"),
            )?;
            calls.push(json!({"directory":"primary","observation":primary}));
            require(
                primary["success"] == false,
                "actual original fault unexpectedly succeeded",
            )?;
            let received_before = script.lock().unwrap().received;
            if index == 2 {
                require(
                    primary["quarantined"] == false
                        && primary["history_unchanged"] == true
                        && primary["witness_unchanged"] == true,
                    "original uncommitted callback error must remain retryable",
                )?;
                let retry = mutation_original_prepare(
                    &mut owner,
                    &clocks,
                    &external,
                    &inputs,
                    &database,
                    0,
                    "retry",
                    &directory.join("retry"),
                )?;
                calls.push(json!({"directory":"retry","observation":retry}));
                require(
                    retry["success"] == true
                        && retry["quarantined"] == false
                        && retry["before_count"] == 0
                        && retry["after_count"] == 1,
                    "original retry must append once",
                )?;
            } else {
                require(
                    primary["quarantined"] == true,
                    "original uncertain mutation must quarantine",
                )?;
                let followup = mutation_original_prepare(
                    &mut owner,
                    &clocks,
                    &external,
                    &inputs,
                    &database,
                    statement_index,
                    "followup",
                    &directory.join("followup"),
                )?;
                let received_after = script.lock().unwrap().received;
                save_json(
                    &directory.join("followup-peer-census.json"),
                    &json!({"before":received_before,"after":received_after}),
                )?;
                calls.push(json!({"directory":"followup","observation":followup}));
                require(
                    followup["success"] == false
                        && followup["quarantined"] == true
                        && followup["actual_witness_requests"] == 0
                        && followup["actual_runtime_clocks"] == json!([])
                        && followup["history_unchanged"] == true
                        && followup["witness_unchanged"] == true
                        && received_after == received_before,
                    "original quarantined followup must perform no remote or local mutation",
                )?;
            }
            drop(owner);
            if index == 4 || index == 5 {
                let cold_path = directory.join("constructor-cold");
                new_directory(&cold_path)?;
                let store = NativeGenerationStoreV2::open(&database, inputs.configuration.clone())?;
                let client = external.client("original-cold")?;
                let began = Instant::now();
                let opened = NodeGenerationOwnerV3::open(
                    &mut node,
                    &mut runtime,
                    store,
                    client,
                    1,
                    external.pin,
                );
                cold_constructor = json!({"success":opened.is_ok(),
                    "error":opened.as_ref().err().map(ToString::to_string),"elapsed_ns":began.elapsed().as_nanos(),
                    "original_public_owner_open":true});
                save_json(&cold_path.join("raw-return.json"), &cold_constructor)?;
                if index == 4 {
                    require(
                        opened.is_err(),
                        "original cold owner must reject uncommitted CAS head",
                    )?;
                    drop(opened);
                } else {
                    let mut cold = opened?;
                    let retry = mutation_original_prepare(
                        &mut cold,
                        &clocks,
                        &external,
                        &inputs,
                        &database,
                        0,
                        "cold-replay",
                        &directory.join("cold-replay"),
                    )?;
                    calls.push(json!({"directory":"cold-replay","observation":retry}));
                    require(
                        retry["success"] == true
                            && retry["before_count"] == 1
                            && retry["after_count"] == 1
                            && retry["history_unchanged"] == true
                            && retry["witness_unchanged"] == true
                            && retry["actual_runtime_clocks"] == json!([]),
                        "original cold replay must not append or invoke a fresh clock",
                    )?;
                    drop(cold);
                }
            }
        }
        drop(node);
        mutation_save_final(&database, &directory)?;
        let peer = mutation_finish_peer(&mut external, &script, &directory)?;
        let readback = mutation_snapshot_readback(
            &directory.join("generation-final.sqlite"),
            &directory.join("generation-final.raw"),
            &directory.join("final-readback"),
            &inputs,
        )?;
        let row = json!({"case":name,"candidate":false,"constructor":constructor_observation,
            "calls":calls,"cold_constructor":cold_constructor,"peer":peer,"readback":readback,
            "final_count":snapshot(&Connection::open(&database)?)?.sequence,
            "final_witness":durable_state(&external.path)?,"actual_runtime_clock_calls":clocks.lock().unwrap().len(),
            "actual_runtime_clock_failures":clock_failures.load(std::sync::atomic::Ordering::SeqCst),
            "unexpected_proof_calls":runtime.unexpected_proof_calls,"external_public_cancel_actor":index == 3,
            "cold_owner_reopened":index == 4 || index == 5,"cold_service_reopened":false,
            "candidate_artifact_or_result_supplied":false,"original_public_owner":true});
        save_json(&directory.join("result.json"), &row)?;
        require(
            runtime.unexpected_proof_calls == 0,
            "original failure invoked proof execution",
        )?;
        cases.push(row);
    }
    inputs.verify()?;
    let result = json!({"schema":"trnm.generation-original-mutation-errors.v29.2",
        "status":"ORIGINAL_MUTATION_ERRORS_PASS","candidate":false,"cases":cases,
        "case_roster":MUTATION_ERROR_CASES,"constructor_calls":8,"prepare_calls":12,
        "actual_witness_requests":20,"fixed_client_budget_ns":250000000u64,
        "all_initial_inputs_unchanged":true,"candidate_artifact_or_result_supplied":false,
        "original_implementation_modified":false,"all_error_domains_qualified":false,
        "production_activation":false,"whole_chain_native":false});
    save_json(&output.join("result.json"), &result)?;
    Ok(result)
}

fn inspect_mutation_errors(
    inputs_path: &Path,
    candidate: &Path,
    output: &Path,
) -> AnyResult<Value> {
    new_directory(output)?;
    let inputs = Inputs::load(inputs_path)?;
    if !candidate.join("result.json").is_file() {
        return inspect_partial_mutation_errors(&inputs, candidate, output);
    }
    let raw = fs::read(candidate.join("result.json"))?;
    let value: Value = serde_json::from_slice(&raw)?;
    require(
        value["schema"] == "trnm.generation-native-mutation-errors.v29.2"
            && value["status"] == "NATIVE_MUTATION_ERRORS_PASS"
            && value["original_oracle_executed"] == false,
        "complete independent native error evidence required before inspection",
    )?;
    let mut cases = Vec::new();
    for (index, name) in MUTATION_ERROR_CASES.iter().enumerate() {
        let source = candidate.join(format!("case-{index:02}"));
        let directory = output.join(format!("case-{index:02}"));
        new_directory(&directory)?;
        let source_raw = fs::read(source.join("result.json"))?;
        let case: Value = serde_json::from_slice(&source_raw)?;
        require(
            case == value["cases"][index] && case["case"] == *name,
            "retained native mutation error case identity differs",
        )?;
        let final_readback = mutation_snapshot_readback(
            &source.join("generation-final.sqlite"),
            &source.join("generation-final.raw"),
            &directory.join("final-readback"),
            &inputs,
        )?;
        let mut calls = Vec::new();
        for call in case["calls"].as_array().unwrap() {
            let label = call["directory"]
                .as_str()
                .ok_or_else(|| io::Error::other("call directory"))?;
            require(
                ["setup", "primary", "retry", "followup", "cold-replay"].contains(&label),
                "unbounded error call directory",
            )?;
            let retained = source.join(label);
            let readback = mutation_snapshot_readback(
                &retained.join("generation-after.sqlite"),
                &retained.join("generation-after.raw"),
                &directory.join(label),
                &inputs,
            )?;
            let published = fs::read(retained.join("public-checkpoint/output.raw"))?;
            require(
                published.len() == 104 && hex::encode(&published[..72]) == readback["checkpoint"],
                "actual native complete checkpoint differs from independent original history",
            )?;
            calls.push(json!({"directory":label,"readback":readback,
                "candidate_result":identity(&fs::read(retained.join("result.json"))?)}));
        }
        let row = json!({"case":name,"final_readback":final_readback,"calls":calls,
            "candidate_case":identity(&source_raw),"native_calls":0});
        save_json(&directory.join("result.json"), &row)?;
        cases.push(row);
    }
    inputs.verify()?;
    require(
        fs::read(candidate.join("result.json"))? == raw,
        "inspection changed native error result",
    )?;
    let result = json!({"schema":"trnm.generation-native-mutation-error-inspection.v29.2",
        "status":"MUTATION_ERROR_INSPECTION_PASS","cases":cases,"native_calls":0,
        "candidate_result":identity(&raw),"candidate_execution_had_already_completed":true,
        "candidate_evidence_unchanged":true,"inspection_results_supplied_to_native":false,
        "original_prepare_called":false,"all_initial_inputs_unchanged":true,
        "production_activation":false,"whole_chain_native":false});
    save_json(&output.join("result.json"), &result)?;
    Ok(result)
}

// An authoring/runtime failure can stop before its outer result is written.
// Inspect only retained pairs after that process has exited. Missing bytes and
// rejected history remain explicit; this status can never qualify the batch.
fn inspect_partial_mutation_errors(
    inputs: &Inputs,
    candidate: &Path,
    output: &Path,
) -> AnyResult<Value> {
    let mut cases = Vec::new();
    for (index, name) in MUTATION_ERROR_CASES.iter().enumerate() {
        let source = candidate.join(format!("case-{index:02}"));
        if !source.is_dir() {
            continue;
        }
        let directory = output.join(format!("case-{index:02}"));
        new_directory(&directory)?;
        let mut snapshots = Vec::new();
        for label in [
            "final",
            "setup",
            "primary",
            "retry",
            "followup",
            "cold-replay",
        ] {
            let (saved, raw) = if label == "final" {
                (
                    source.join("generation-final.sqlite"),
                    source.join("generation-final.raw"),
                )
            } else {
                (
                    source.join(label).join("generation-after.sqlite"),
                    source.join(label).join("generation-after.raw"),
                )
            };
            if !saved.exists() && !raw.exists() {
                continue;
            }
            let mut row = json!({"directory":label,"sqlite_exists":saved.is_file(),
                "raw_exists":raw.is_file(),"raw_bytes_invented":false});
            if saved.is_file() && raw.is_file() {
                let observed =
                    mutation_snapshot_readback(&saved, &raw, &directory.join(label), inputs);
                match observed {
                    Ok(value) => row["readback"] = value,
                    Err(error) => row["inspection_error"] = json!(error.to_string()),
                }
            }
            snapshots.push(row);
        }
        let row = json!({"case":name,"snapshots":snapshots,
            "candidate_case_result_exists":source.join("result.json").is_file()});
        save_json(&directory.join("partial-result.json"), &row)?;
        cases.push(row);
    }
    inputs.verify()?;
    let result = json!({"schema":"trnm.generation-native-mutation-error-failure-inspection.v29.2",
        "status":"MUTATION_ERROR_FAILURE_INSPECTION_RETAINED","cases":cases,
        "native_calls":0,"candidate_qualification_pass":false,"candidate_result_missing":true,
        "missing_raw_synthesized":false,"inspection_results_supplied_to_native":false,
        "candidate_execution_had_already_completed":true,"all_initial_inputs_unchanged":true,
        "production_activation":false,"whole_chain_native":false});
    save_json(&output.join("result.json"), &result)?;
    Ok(result)
}

impl NativeOwner<'_> {
    fn mutation_error_prepare(
        &mut self,
        external: &External,
        node: &mut Node,
        runtime: &mut ClockRuntime,
        cfg: &ConfigurationV2,
        journal: Hash,
        statement: &GenerationStatementV2,
        case: &str,
        directory: &Path,
    ) -> AnyResult<Value> {
        new_directory(directory)?;
        let before = snapshot(&Connection::open(&self.database)?)?;
        let durable_before = durable_state(&external.path)?;
        let packet = make_request(journal, cfg, statement, &self.database)?;
        let retained = packet.clone();
        let mut output = [0xa5u8; 104];
        self.audit.clear();
        self.flow.lock().unwrap().clear();
        let flags_before = self.current_flags()?;
        let mut borrowed = TracedOwner {
            inner: NodeGenerationOwnerV2::new(node, runtime)?,
            calls: Vec::new(),
        };
        let mut bridge = NodeBridge {
            owner: &mut borrowed,
            directory: directory.to_path_buf(),
            trace: None,
            observations: Vec::new(),
            errors: Vec::new(),
            flow: self.flow.clone(),
        };
        let began = Instant::now();
        let code = unsafe {
            (self.library.prepare)(
                self.owner,
                packet.as_ptr(),
                packet.len(),
                output.as_mut_ptr(),
                72,
                (&mut bridge as *mut NodeBridge<'_, '_>).cast(),
                node_callback,
            )
        };
        let elapsed = began.elapsed();
        let observations = std::mem::take(&mut bridge.observations);
        let errors = std::mem::take(&mut bridge.errors);
        drop(bridge);
        let calls = std::mem::take(&mut borrowed.calls);
        drop(borrowed);
        let fenced = unsafe { (self.library.fenced)(self.owner) };
        let unavailable = unsafe { (self.library.unavailable)(self.owner) };
        fs::write(directory.join("input-before.raw"), &retained)?;
        fs::write(directory.join("input-after.raw"), &packet)?;
        fs::write(directory.join("output.raw"), output)?;
        fs::write(directory.join("generation-before.raw"), before.raw())?;
        save_json(
            &directory.join("raw-return.json"),
            &json!({"status":code,
            "fenced":fenced,"unavailable":unavailable,"elapsed_ns":elapsed.as_nanos(),
            "input_before":identity(&retained),"input_after":identity(&packet),
            "output":identity(&output),"actual_node_calls":calls.len(),"audit_problem":self.audit.problem}),
        )?;
        save_json(
            &directory.join("node.json"),
            &json!({"calls":calls,"observations":observations,"errors":errors}),
        )?;
        let audit_rows = self.audit.retain(directory)?;
        let physical = self.observed_physical()?;
        self.physical_calls += physical.len();
        let flags_after = self.current_flags()?;
        self.retain_transcript(&physical, flags_before, flags_after)?;
        let flow = self.flow.lock().unwrap().clone();
        save_json(&directory.join("physical.json"), &json!(physical))?;
        save_json(&directory.join("flow.json"), &json!(flow))?;
        let after = snapshot(&Connection::open(&self.database)?)?;
        let durable_after = durable_state(&external.path)?;
        fs::write(directory.join("generation-after.raw"), after.raw())?;
        save_json(&directory.join("witness-before.json"), &durable_before)?;
        save_json(&directory.join("witness-after.json"), &durable_after)?;
        save_json(
            &directory.join("call.json"),
            &json!({"status":code,"abi_high_word":code >> 32,
            "input_unchanged":packet == retained,"output_suffix_unchanged":output[72..] == [0xa5;32],
            "fenced":fenced,"unavailable":unavailable,"elapsed_ns":elapsed.as_nanos(),
            "whole_output_unchanged":output == [0xa5;104],"complete_history_unchanged":before.raw() == after.raw(),
            "durable_witness_row_unchanged":durable_before == durable_after,"actual_node_calls":calls.len(),
            "caller_flags_before":flags_before,"caller_flags_after":flags_after,"native_physical_provider":true,
            "host_physical_callback_functions":0}),
        )?;

        let saved = directory.join("generation-after.sqlite");
        clone_generation(&self.database, &saved)?;
        let final_v16 = self
            .audit
            .captures
            .iter()
            .rev()
            .find(|cap| cap.event == 1011 && le64(&cap.state, 0) == 0);
        let observed_cache = final_v16.and_then(|cap| {
            if le64(&cap.state, 56) == 1 {
                Some(cap.state[256..328].to_vec())
            } else {
                None
            }
        });
        if let Some(raw) = &observed_cache {
            self.last_authenticated = Some(point_from_wire(raw)?);
        }
        let checkpoint = self.checkpoint_observation(&directory.join("public-checkpoint"))?;
        writer_released(&self.database)?;
        let sqlite_descriptors = fixture_descriptors(&self.database)?;
        let node_actions: Vec<_> = calls.iter().map(|row| row["action"].clone()).collect();
        let answer = json!({"case":case,"candidate":true,"status":code,"abi_high_word":code >> 32,
            "fenced":fenced,"unavailable":unavailable,"elapsed_ns":elapsed.as_nanos(),
            "before_count":before.sequence,"after_count":after.sequence,
            "input_unchanged":packet == retained,"output_guard_unchanged":output[72..] == [0xa5;32],
            "whole_output_unchanged":output == [0xa5;104],"history_unchanged":before.raw() == after.raw(),
            "witness_unchanged":durable_before == durable_after,"actual_node_actions":node_actions,
            "actual_node_calls":calls.len(),"actual_node_errors":errors,
            "witness_before":durable_before,"witness_after":durable_after,
            "checkpoint":hex::encode(point_wire(checkpoint)),"physical_actions":physical.iter().map(|r|r["action"].clone()).collect::<Vec<_>>(),
            "read_only_native_audit":true,"native_physical_provider":true,"host_physical_callback_functions":0,
            "audit_events":audit_rows.iter().map(|r|r["event"].clone()).collect::<Vec<_>>(),
            "authenticated_checkpoint_observed_in_this_call":observed_cache.is_some(),
            "last_observed_authenticated_checkpoint":self.last_authenticated.map(|p|hex::encode(point_wire(p))),
            "caller_flags_before":flags_before,"caller_flags_after":flags_after,
            "writer_reacquired_with_zero_busy_timeout":true,"sqlite_descriptors_after":sqlite_descriptors,
            "original_oracle_executed":false,"oracle_result_supplied_to_native":false});
        save_json(&directory.join("result.json"), &answer)?;
        require(
            packet == retained
                && output[72..] == [0xa5; 32]
                && sqlite_descriptors.is_empty()
                && flags_before == self.caller_flags
                && flags_after == self.caller_flags,
            "failure observation native input/guard/descriptor invariant",
        )?;
        if code != 0 {
            require(
                output == [0xa5; 104],
                "failed prepare published a success result",
            )?;
        }
        Ok(answer)
    }
}
