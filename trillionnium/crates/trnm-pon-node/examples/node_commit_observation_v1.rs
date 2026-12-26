//! One retained normal packet through existing admission, M06 and durable storage.
//! This fixed-fixture observation is not a network TPS or production qualification.
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    fs,
    io::{self, Read, Write},
    path::Path,
    sync::Mutex,
    time::Instant,
};
use trnm_mvcc_fee::{continuity_v1, pon_executor::ExecutionProgress};
use trnm_pon_node::{Error, GrowthPacket, GrowthProgress, Node, Result, Settings};

const NAMESPACE: &str = "pon-native-fullpath-development-v1";
const GENESIS_TIME: u64 = 1_700_000_000;
const NOW: u64 = GENESIS_TIME + 10;
const PACKET_BYTES: usize = 50_010;
const PACKET_SHA256: &str = "a98b792fd1b87d8227149c70e6ca7a87eba27b9e5f2bbd014098a5aaf3e4d22c";
const BLOCK: &str = "a9807a7a2f8b53c0b3a53ddffc8b5b05d6d9d8ed1cd41b0f39441e2bf308b17a";
const FIXTURE: &str = "evidence/pon-native-fullpath-20261108-a1a69c624/processes/candidate.pnp2";
const FIXTURE_BLOB: &str = "e02ec039bc5b3105fea1bd02da294894e1f63d48";
const BASE_COMMIT: &str = "7d056719c2e906337c65ff17c8c95619ab7cf297";
const EVENT_LIMIT: usize = 4_096;

fn require(ok: bool, message: &str) -> Result<()> {
    if ok {
        Ok(())
    } else {
        Err(message.into())
    }
}

fn settings() -> Result<Settings> {
    Settings::development_with_profiles(
        Some(GENESIS_TIME),
        "native-public-evaluation-dev-v1",
        continuity_v1::PROFILE,
    )?
    .with_permanent_account_growth_v2(NAMESPACE)
}

// Only ordinary execution and durable-owner markers are observed. Verification
// remains mandatory and unchanged; no proof generation or work-cost trace exists.
struct CallTrace {
    started: Instant,
    events: Mutex<Vec<Value>>,
}
impl CallTrace {
    fn new() -> Self {
        Self {
            started: Instant::now(),
            events: Mutex::new(Vec::new()),
        }
    }

    fn observe(&self, point: GrowthProgress) -> Result<()> {
        use ExecutionProgress as E;
        let (phase, index) = match point {
            GrowthProgress::Execution(E::BeforeHeaderContext) => ("m06_header_context", None),
            GrowthProgress::Execution(E::BeforeParentBinding) => ("m06_parent_binding", None),
            GrowthProgress::Execution(E::BeforeStateClone) => ("m06_state_clone", None),
            GrowthProgress::Execution(E::AfterMandatory) => ("m06_after_mandatory", None),
            GrowthProgress::Execution(E::BeforePrepare { index }) => {
                ("m06_before_prepare", Some(index))
            }
            GrowthProgress::Execution(E::AfterPrepare { index }) => {
                ("m06_after_prepare", Some(index))
            }
            GrowthProgress::Execution(E::BeforeApply { index }) => {
                ("m06_before_apply", Some(index))
            }
            GrowthProgress::Execution(E::AfterApply { index }) => ("m06_after_apply", Some(index)),
            GrowthProgress::Execution(E::BeforeReward) => ("m06_before_reward", None),
            GrowthProgress::Execution(E::BeforeCommitment) => ("m06_before_commitment", None),
            GrowthProgress::Execution(E::AfterCommitment) => ("m06_after_commitment", None),
            GrowthProgress::Execution(E::BeforeOutput) => ("m06_before_output", None),
            GrowthProgress::BeforePersistence => ("owner_before_persistence", None),
            GrowthProgress::BeforeCommit => ("owner_before_durable_commit", None),
            _ => return Ok(()),
        };
        let elapsed = self.started.elapsed().as_nanos();
        let mut events = self
            .events
            .lock()
            .map_err(|_| Error::from("OBSERVATION_LOCK"))?;
        require(events.len() < EVENT_LIMIT, "OBSERVATION_EVENT_LIMIT")?;
        events.push(json!({"phase":phase,"index":index,"elapsed_ns":elapsed}));
        Ok(())
    }

    fn report(&self) -> Result<Value> {
        let events = self
            .events
            .lock()
            .map_err(|_| Error::from("OBSERVATION_LOCK"))?;
        let mut counts = BTreeMap::<String, usize>::new();
        for event in events.iter() {
            *counts
                .entry(event["phase"].as_str().ok_or("OBSERVATION_PHASE")?.into())
                .or_default() += 1;
        }
        Ok(json!({"raw_events":*events,"callback_counts":counts,
            "callback_count_is_not_logical_transaction_count":true}))
    }
}

fn emit(event: &str, receipt: &Value, started: Instant) -> Result<()> {
    let mut output = receipt.clone();
    output["schema"] = json!("trnm.node-commit-observation.v1");
    output["event"] = json!(event);
    output["process_elapsed_ns"] = json!(started.elapsed().as_nanos());
    output["pid"] = json!(std::process::id());
    let mut out = io::stdout().lock();
    serde_json::to_writer(&mut out, &output)?;
    writeln!(out)?;
    out.flush()?;
    Ok(())
}

fn run(receipt: &mut Value, started: Instant) -> Result<()> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    require(
        args.len() == 3 && args[0] == "--development",
        "usage: node_commit_observation_v1 --development NEW_STORE RETAINED_PACKET",
    )?;
    let store = Path::new(&args[1]);
    let input = Path::new(&args[2]);
    *receipt = json!({"stage":"read_frozen_packet","base_commit":BASE_COMMIT,
        "fixture_path":FIXTURE,"fixture_git_blob":FIXTURE_BLOB,
        "fixture_sha256":PACKET_SHA256,"fixture_bytes":PACKET_BYTES,
        "namespace":NAMESPACE,"logical_now":NOW,"logical_clock":true,
        "requests_submitted":0,"new_admitted_blocks":0,"new_activated_blocks":0,
        "new_logical_transactions":0,"duplicate_requests":0,
        "fresh_namespace_per_observation":true,"observer_overhead_included":true,
        "measurement_scope":"single-host fixed normal fixture through existing validation and owner commits",
        "network_tps":null,"service_performance_qualified":false,
        "production_activation":false,"whole_chain_native":false});
    emit("started", receipt, started)?;
    let reading = Instant::now();
    let mut bytes = Vec::new();
    fs::File::open(input)?
        .take(PACKET_BYTES as u64 + 1)
        .read_to_end(&mut bytes)?;
    require(
        bytes.len() == PACKET_BYTES && hex::encode(Sha256::digest(&bytes)) == PACKET_SHA256,
        "OBSERVATION_FROZEN_PACKET_IDENTITY",
    )?;
    let packet = GrowthPacket::decode(&bytes)?;
    require(
        packet.encode()? == bytes && hex::encode(packet.id()?) == BLOCK,
        "OBSERVATION_FROZEN_PACKET_CANONICAL",
    )?;
    receipt["read_decode_canonical_ns"] = json!(reading.elapsed().as_nanos());
    receipt["packet_transaction_count"] = json!(packet.transactions.len());
    receipt["block_hex"] = json!(BLOCK);
    emit("packet_read", receipt, started)?;

    receipt["stage"] = json!("open_fresh_owner");
    let opening = Instant::now();
    fs::create_dir(store)?;
    let mut node = Node::open_with_permanent_account_growth_v2(store, settings()?)?;
    let before = node.active()?;
    require(
        before.1 == 0 && before.0 == packet.header.ledger.parent,
        "OBSERVATION_FRESH_PARENT",
    )?;
    receipt["open_ns"] = json!(opening.elapsed().as_nanos());
    receipt["active_before_hex"] = json!(hex::encode(before.0));
    receipt["generation_before"] = json!(before.1);

    receipt["stage"] = json!("ordinary_admission");
    receipt["requests_submitted"] = json!(1);
    let first_request = Instant::now();
    emit("admission_started", receipt, started)?;
    let admission = CallTrace::new();
    let admitted = node.admit_growth_with_progress(&packet, NOW, &|point| admission.observe(point));
    let admission_ns = admission.started.elapsed().as_nanos();
    receipt["admission_call_ns"] = json!(admission_ns);
    receipt["admission_trace"] = admission.report()?;
    let id = admitted?;
    require(
        id == packet.id()? && node.active()? == before,
        "OBSERVATION_ADMISSION_STATE",
    )?;
    require(
        node.growth_packet(id)?.encode()? == bytes,
        "OBSERVATION_RETAINED_PACKET",
    )?;
    receipt["new_admitted_blocks"] = json!(1);
    receipt["new_logical_transactions"] = json!(packet.transactions.len());
    emit("admission_committed_and_read_back", receipt, started)?;

    receipt["stage"] = json!("ordinary_activation");
    let activation = CallTrace::new();
    let active = node.growth_activate_with_progress(id, &|point| activation.observe(point));
    let activation_ns = activation.started.elapsed().as_nanos();
    receipt["activation_call_ns"] = json!(activation_ns);
    receipt["activation_trace"] = activation.report()?;
    require(
        active? == id && node.active()? == (id, 1),
        "OBSERVATION_ACTIVE_COMMIT",
    )?;
    let working = node.growth_current_working()?;
    let observation = node.growth_observe(id)?;
    require(
        working.block == id
            && working.generation == 1
            && working.height == 1
            && working.commitment == observation.commitment,
        "OBSERVATION_WORKING_STATE",
    )?;
    receipt["new_activated_blocks"] = json!(1);
    receipt["generation_after"] = json!(working.generation);
    receipt["working_keys"] = json!(observation.working_keys);
    receipt["permanent_accounts"] = json!(observation.permanent_accounts);
    receipt["ordinary_admit_plus_activate_ns"] = json!(admission_ns + activation_ns);
    receipt["first_request_to_committed_readback_ns"] = json!(first_request.elapsed().as_nanos());
    receipt["process_to_committed_readback_ns"] = json!(started.elapsed().as_nanos());
    receipt["first_request_window"] = json!(
        "request submission through activation commit and state readback; includes observation overhead; excludes store initialization and later duplicate request"
    );
    emit("activation_committed_and_read_back", receipt, started)?;

    // Keep idempotence costs separate; this request grants no additional admitted
    // block, logical transaction or durable activation credit.
    receipt["stage"] = json!("duplicate_idempotence");
    receipt["requests_submitted"] = json!(2);
    let duplicate = CallTrace::new();
    let duplicate_id =
        node.admit_growth_with_progress(&packet, NOW, &|point| duplicate.observe(point));
    receipt["duplicate_call_ns"] = json!(duplicate.started.elapsed().as_nanos());
    receipt["duplicate_trace"] = duplicate.report()?;
    require(
        duplicate_id? == id && node.active()? == (id, 1),
        "OBSERVATION_DUPLICATE_STATE",
    )?;
    receipt["duplicate_requests"] = json!(1);
    emit("duplicate_read_back", receipt, started)?;

    receipt["stage"] = json!("close_and_reopen");
    let closing = Instant::now();
    drop(node);
    receipt["close_writer_ns"] = json!(closing.elapsed().as_nanos());
    let reopening = Instant::now();
    let reopened = Node::open_with_permanent_account_growth_v2(store, settings()?)?;
    receipt["reopen_ns"] = json!(reopening.elapsed().as_nanos());
    let reading = Instant::now();
    require(
        reopened.active()? == (id, 1) && reopened.growth_packet(id)?.encode()? == bytes,
        "OBSERVATION_REOPEN_PACKET_STATE",
    )?;
    let after = reopened.growth_current_working()?;
    let after_observation = reopened.growth_observe(id)?;
    require(
        after.block == working.block
            && after.generation == working.generation
            && after.height == working.height
            && after.commitment == working.commitment
            && after.working == working.working
            && after_observation.block == observation.block
            && after_observation.commitment == observation.commitment
            && after_observation.working_keys == observation.working_keys
            && after_observation.permanent_accounts == observation.permanent_accounts,
        "OBSERVATION_REOPEN_WORKING_STATE",
    )?;
    receipt["reopen_readback_ns"] = json!(reading.elapsed().as_nanos());
    drop(reopened);
    receipt["stage"] = json!("complete");
    receipt["status"] = json!("PASS");
    receipt["persisted_state_reopened"] = json!(true);
    emit("complete", receipt, started)
}

fn main() {
    let started = Instant::now();
    let mut receipt = json!({"stage":"arguments"});
    if let Err(error) = run(&mut receipt, started) {
        receipt["status"] = json!("FAIL");
        receipt["error"] = json!(error.to_string());
        receipt["failure_preserved"] = json!(true);
        let _ = emit("failed", &receipt, started);
        std::process::exit(2);
    }
}
