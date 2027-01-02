//! Finite local from-zero W1 traffic on the existing public service CPU domain.
//! No WAN, cheapest-producer, saturation, energy or production qualification.
//! CPU intervals are actual calling-thread measurements, never wall estimates.
//! The new source must be compiled and executed; retained binaries do not test it.
use serde_json::{json, Value};
use std::{
    fs,
    net::{SocketAddr, TcpListener},
    sync::{
        atomic::{AtomicBool, AtomicU64, Ordering},
        Arc, Barrier, Mutex,
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};
use trnm_crypto_primitives::{pon_work, sign_hex, signing_key_from_hex};
use trnm_pon_node::{
    development_public,
    ingress::{
        self,
        public_v3::{self, PublicPolicy, PublicServer, Request},
        DevelopmentIdentity,
    },
    maintenance, sequence_root, Node, Packet, PoolLimits, Settings,
};
use trnm_protocol::pon_wire::{hash, Envelope, Hash, Header};

#[path = "../examples/support/w1_from_zero.rs"]
mod w1_from_zero;

const SEARCH_BUDGET: u64 = 4096;
const ATTACKS: usize = 8;
const PROBES: usize = 8;
const CALL_MS: u64 = 2000;

fn identity(n: u8) -> DevelopmentIdentity {
    DevelopmentIdentity::from_secret_hex(&hex::encode([n; 32])).unwrap()
}
fn ns(start: Instant) -> u64 {
    start.elapsed().as_nanos().try_into().unwrap()
}
// Match the existing receiver's checked Linux clock semantics without making a
// private receiver type public or adding a dependency. Missing clocks stay None.
struct ThreadCpuStamp {
    owner: thread::ThreadId,
    value: u64,
}
impl ThreadCpuStamp {
    fn start() -> Option<Self> {
        Some(Self {
            owner: thread::current().id(),
            value: thread_cpu_ns()?,
        })
    }
    fn finish(self) -> Option<u64> {
        if self.owner != thread::current().id() {
            return None;
        }
        thread_cpu_ns()?.checked_sub(self.value)
    }
}
fn cpu_elapsed(stamp: Option<ThreadCpuStamp>) -> Option<u64> {
    stamp.and_then(ThreadCpuStamp::finish)
}
fn checked_cpu_ns(seconds: i64, nanoseconds: i64) -> Option<u64> {
    let seconds = u64::try_from(seconds).ok()?;
    let nanoseconds = u64::try_from(nanoseconds).ok()?;
    if nanoseconds >= 1_000_000_000 {
        return None;
    }
    seconds.checked_mul(1_000_000_000)?.checked_add(nanoseconds)
}
#[cfg(target_os = "linux")]
fn thread_cpu_ns() -> Option<u64> {
    use rustix::time::{clock_gettime_dynamic, ClockId, DynamicClockId};
    let value = clock_gettime_dynamic(DynamicClockId::Known(ClockId::ThreadCPUTime)).ok()?;
    checked_cpu_ns(value.tv_sec, value.tv_nsec)
}
#[cfg(not(target_os = "linux"))]
fn thread_cpu_ns() -> Option<u64> {
    None
}
// Process CPU includes every native mining worker. This is a direct clock
// observation of the complete acquisition interval, not a kernel-only or
// per-actor allocation; unrelated concurrent tests would also be included.
#[cfg(target_os = "linux")]
fn process_cpu_ns() -> Option<u64> {
    use rustix::time::{clock_gettime_dynamic, ClockId, DynamicClockId};
    let value = clock_gettime_dynamic(DynamicClockId::Known(ClockId::ProcessCPUTime)).ok()?;
    checked_cpu_ns(value.tv_sec, value.tv_nsec)
}
#[cfg(not(target_os = "linux"))]
fn process_cpu_ns() -> Option<u64> {
    None
}
fn policy() -> PublicPolicy {
    PublicPolicy::new(8, Duration::from_secs(2)).unwrap()
}

struct Search {
    packet: Option<Packet>,
    observation: Value,
}

// Inputs are public context and task material, never a valid packet, product,
// producer, cached trace or verifier result. Even the claimed C is merely zero
// bytes. Every hash trial (including misses) remains in the returned observation.
fn search_from_zero(header: Header, a: &[u32], b: &[u32], budget: u64) -> Search {
    assert!(budget <= SEARCH_BUDGET);
    let total = Instant::now();
    let total_cpu = ThreadCpuStamp::start();
    let setup = Instant::now();
    let setup_cpu = ThreadCpuStamp::start();
    assert_eq!(pon_work::task_id(a, b).unwrap(), header.work_task);
    let mut proof = w1_from_zero::proof_prefix(a, b).unwrap();
    let challenge = header.challenge();
    let setup_cpu_ns = cpu_elapsed(setup_cpu);
    let setup_ns = ns(setup);
    let mut attempts = Vec::new();
    let mut winner = None;
    let search = Instant::now();
    let search_cpu = ThreadCpuStamp::start();
    for nonce in 0..budget {
        let (trace, ticket) = w1_from_zero::trial(challenge, nonce);
        let hit = header.target != [0; 32] && ticket <= header.target;
        attempts.push(json!({
            "nonce": nonce, "trace": hex::encode(trace),
            "ticket": hex::encode(ticket), "target_hit": hit,
        }));
        if hit {
            proof[pon_work::PROOF_BYTES - 32..].copy_from_slice(&trace);
            winner = Some(nonce);
            break;
        }
    }
    let search_cpu_ns = cpu_elapsed(search_cpu);
    let search_ns = ns(search);
    let header_hex = hex::encode(header.encode());
    let packet = winner.map(|_| Packet {
        header,
        transactions: vec![],
        proof,
    });
    let encoding = Instant::now();
    let encoding_cpu = ThreadCpuStamp::start();
    let packet_hex = packet.as_ref().map(|p| hex::encode(p.encode().unwrap()));
    let packet_encoding_cpu_ns = cpu_elapsed(encoding_cpu);
    let encoding_ns = ns(encoding);
    let attacker_cpu_ns = cpu_elapsed(total_cpu);
    let elapsed_ns = ns(total);
    let observation = json!({
        "header": header_hex, "challenge": hex::encode(challenge),
        "attempt_budget": budget, "attempts": attempts,
        "winner_nonce": winner, "packet": packet_hex,
        "status": if packet.is_some() { "target_hit_unverified" } else { "exhausted" },
        "setup_calls": 1, "setup_ns": setup_ns, "search_ns": search_ns,
        "packet_encoding_ns": encoding_ns, "total_wall_ns": elapsed_ns,
        "attacker_cpu_ns": attacker_cpu_ns,
        "setup_cpu_ns": setup_cpu_ns, "search_cpu_ns": search_cpu_ns,
        "packet_encoding_cpu_ns": packet_encoding_cpu_ns,
        "cpu_clock": "calling-thread CPU; missing or reversed intervals remain null",
        "phase_intervals_nested_in_total": true,
        "scope": "task validation, proof allocation, every trial with its record, header/packet encoding; excludes final observation object and report file serialization; no matrix evaluation or valid proof acquisition",
    });
    Search {
        packet,
        observation,
    }
}

fn genesis_header(
    settings: &Settings,
    target: Hash,
    work_candidate_counter: u64,
    task: Hash,
) -> Header {
    Header {
        network: settings.network(),
        parameters: settings.parameters(),
        parent: settings.genesis(),
        height: 1,
        timestamp: settings.genesis_time() + 1,
        target,
        miner: development_public(0).unwrap(),
        transactions: sequence_root("transactions", &[]),
        // Deliberately untrusted commitments. These must not shortcut the W1
        // replay; the unchanged native admission checks execution after W1.
        state: [0; 32],
        receipts: [0; 32],
        work_task: task,
        nonce: work_candidate_counter,
    }
}

#[derive(Clone)]
struct Client {
    address: SocketAddr,
    settings: Settings,
    epoch: Instant,
}
impl Client {
    fn call(&self, lane: &str, who: u8, request: Request) -> Value {
        self.call_before(lane, who, request, None)
    }
    fn call_before(
        &self,
        lane: &str,
        who: u8,
        request: Request,
        window_end: Option<Instant>,
    ) -> Value {
        let start = Instant::now();
        let client_cpu = ThreadCpuStamp::start();
        let started_ns = ns(self.epoch);
        let (reply, metrics) = public_v3::call_public_protected_v3_with_deadline(
            self.address,
            &request,
            &self.settings,
            identity(71).public_key(),
            &identity(who),
            policy(),
            Some(
                window_end.map_or(start + Duration::from_millis(CALL_MS), |end| {
                    end.min(start + Duration::from_millis(CALL_MS))
                }),
            ),
        );
        let client_thread_cpu_ns = cpu_elapsed(client_cpu);
        let ended_ns = ns(self.epoch);
        let elapsed_ns = ns(start);
        let late = elapsed_ns > CALL_MS * 1_000_000;
        let (status, response, error) = match reply {
            Ok(reply) => (
                if reply.ok { "ok" } else { "refused" },
                Some(serde_json::to_value(reply).unwrap()),
                None,
            ),
            Err(error) => ("error", None, Some(error.to_string())),
        };
        json!({
            "lane": lane, "caller_fixture": who, "request": request,
            "started_ns": started_ns, "ended_ns": ended_ns,
            "elapsed_wall_ns": elapsed_ns, "deadline_ms": CALL_MS,
            "client_thread_cpu_ns": client_thread_cpu_ns,
            "client_cpu_scope": "identity creation, negotiation, ticket search, request encoding, I/O and reply validation on this calling thread; excludes receiver and final diagnostic JSON",
            "returned_after_deadline": late,
            "returned_after_window": window_end.is_some_and(|end| Instant::now() >= end),
            "status": status, "response": response, "error": error,
            // Retain the real transport challenge/search and failure metrics.
            "metrics": metrics,
        })
    }
}

// Local test ownership only. Assertions/unwind cannot leave the listener alive.
struct RunningService {
    stop: Arc<AtomicBool>,
    worker: Option<JoinHandle<Value>>,
}
impl RunningService {
    fn finish(mut self) -> Value {
        self.stop.store(true, Ordering::Release);
        self.worker.take().unwrap().join().unwrap()
    }
}
impl Drop for RunningService {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Release);
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
    }
}

fn phase(
    number: u64,
    node: Node,
    producer: &mut Node,
    server: PublicServer,
    target: Hash,
    epoch: Instant,
) -> (Node, Value) {
    let complete_phase_start = Instant::now();
    let settings = node.settings().clone();
    let build_start = Instant::now();
    let preparation_cpu = ThreadCpuStamp::start();
    let (a, b) = maintenance();
    let task = pon_work::task_id(&a, &b).unwrap();
    let mut searches = Vec::new();
    for index in 0..ATTACKS {
        // Distinct fresh headers, not repeated accepted-block identities.
        let nonce = 10_000 + number * ATTACKS as u64 + index as u64;
        searches.push(search_from_zero(
            genesis_header(&settings, target, nonce, task),
            &a,
            &b,
            SEARCH_BUDGET,
        ));
    }
    let all_preparation_thread_cpu_ns = cpu_elapsed(preparation_cpu);
    let all_preparation_wall_ns = ns(build_start);
    // Construction above finishes before this phase generates any honest proof.
    let owner = Arc::new(Mutex::new(node));
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    let stop = Arc::new(AtomicBool::new(false));
    let (shared, signal) = (owner.clone(), stop.clone());
    let worker = thread::spawn(move || {
        match public_v3::serve_public_protected_v3(
            listener,
            shared,
            Duration::from_secs(30),
            signal,
            server,
        ) {
            Ok(metrics) => json!({"metrics": metrics, "error": null}),
            Err(error) => json!({"metrics": null, "error": error.to_string()}),
        }
    });
    let service = RunningService {
        stop,
        worker: Some(worker),
    };
    let client = Client {
        address,
        settings: settings.clone(),
        epoch,
    };
    let barrier = Arc::new(Barrier::new(3));
    let (attack_client, attack_barrier) = (client.clone(), barrier.clone());
    let attack = thread::spawn(move || {
        let worker_cpu = ThreadCpuStamp::start();
        attack_barrier.wait();
        let mut records = Vec::new();
        for (index, search) in searches.into_iter().enumerate() {
            let submission_start = Instant::now();
            let wire = search.observation["packet"].as_str().map(str::to_owned);
            // Exhaustion remains None and never starts a submitted proof.
            let call = wire.map(|packet| {
                attack_client.call("from_zero", 100 + index as u8, Request::Submit { packet })
            });
            records.push(json!({"construction": search.observation, "call": call,
                "submission_total_wall_ns": ns(submission_start)}));
        }
        // This enclosing interval also charges request cloning, failures and
        // diagnostic construction between individual client-call intervals.
        let attacker_worker_cpu_ns = cpu_elapsed(worker_cpu);
        (records, attacker_worker_cpu_ns)
    });
    let (read_client, read_barrier) = (client.clone(), barrier.clone());
    let reads = thread::spawn(move || {
        read_barrier.wait();
        (0..PROBES)
            .map(|_| read_client.call("honest_read", 72, Request::Head))
            .collect::<Vec<_>>()
    });
    barrier.wait();
    let honest_start = Instant::now();
    let honest_cpu = ThreadCpuStamp::start();
    let honest = producer.mine(
        vec![],
        settings.genesis_time() + 2 + number,
        ingress::now().unwrap(),
    );
    // Node may use scoped workers. This clock measures only the coordinator;
    // it is not the honest producer's aggregate CPU or a fair attack ratio.
    let honest_build_coordinator_cpu_ns = cpu_elapsed(honest_cpu);
    let honest_build_wall_ns = ns(honest_start);
    let (honest_call, honest_build_error) = match honest {
        Ok(packet) => (
            Some(client.call(
                "honest_submit",
                73,
                Request::Submit {
                    packet: hex::encode(packet.encode().unwrap()),
                },
            )),
            None,
        ),
        Err(error) => (None, Some(error.to_string())),
    };
    let (attack_rows, attacker_worker_cpu_ns) = attack.join().unwrap();
    // Preparation finished before the worker was spawned: these intervals are
    // disjoint. Inner search/call clocks must not be added to this total again.
    let attacker_preparation_and_worker_cpu_ns = all_preparation_thread_cpu_ns
        .zip(attacker_worker_cpu_ns)
        .and_then(|(preparation, worker)| preparation.checked_add(worker));
    let read_rows = reads.join().unwrap();
    let service_outcome = service.finish();
    let node = Arc::try_unwrap(owner).ok().unwrap().into_inner().unwrap();
    let actual = node.read_active().unwrap();
    let expected = producer.read_active().unwrap();
    let state_equal = actual.0 == expected.0 && actual.2 == expected.2;
    let returned_on_time = |r: &Value| r["status"] == "ok" && r["returned_after_deadline"] == false;
    let read_successes = read_rows.iter().filter(|r| returned_on_time(r)).count();
    let no_attack_accepted = attack_rows
        .iter()
        .all(|r| r["call"].is_null() || r["call"]["status"] != "ok");
    let late_rejections = attack_rows
        .iter()
        .filter(|r| {
            r["call"]["status"] == "refused"
                && r["call"]["response"]["value"]["error"] == "WORK:Transcript"
        })
        .count() as u64;
    let metrics = &service_outcome["metrics"];
    // These are measurements from the existing one shared service domain, not
    // estimated operation counts or invented zero measurements on clock failure.
    let cpu_known = metrics["mutation_cpu_clock_failures"] == 0
        && metrics["mutation_full_work_cpu_ns"]
            .as_u64()
            .is_some_and(|n| n > 0)
        && metrics["mutation_cpu_charged_ns"]
            .as_u64()
            .zip(metrics["mutation_full_work_cpu_ns"].as_u64())
            .is_some_and(|(all, work)| all >= work);
    let work_complete = metrics["work_started"]
        .as_u64()
        .is_some_and(|n| n > late_rejections)
        && metrics["work_failed"]
            .as_u64()
            .is_some_and(|n| n >= late_rejections)
        && metrics["work_finished"] == metrics["work_started"];
    let constructed_hits = attack_rows
        .iter()
        .filter(|row| row["construction"]["status"] == "target_hit_unverified")
        .count();
    let exhausted_searches = attack_rows
        .iter()
        .filter(|row| row["construction"]["status"] == "exhausted")
        .count();
    let submitted_attacks = attack_rows
        .iter()
        .filter(|row| !row["call"].is_null())
        .count();
    let construction_cpu_known = attacker_preparation_and_worker_cpu_ns.is_some()
        && attack_rows.iter().all(|row| {
            row["construction"]["attacker_cpu_ns"].as_u64().is_some()
                && (row["call"].is_null() || row["call"]["client_thread_cpu_ns"].as_u64().is_some())
        });
    let client_cpu_known = read_rows
        .iter()
        .all(|row| row["client_thread_cpu_ns"].as_u64().is_some())
        && honest_call
            .as_ref()
            .is_some_and(|row| row["client_thread_cpu_ns"].as_u64().is_some());
    let complete_denominators = attack_rows.len() == ATTACKS
        && constructed_hits + exhausted_searches == ATTACKS
        && submitted_attacks == constructed_hits
        && read_rows.len() == PROBES;
    let passed = service_outcome["error"].is_null()
        && no_attack_accepted
        && late_rejections > 0
        && read_successes == PROBES
        && complete_denominators
        && construction_cpu_known
        && client_cpu_known
        && honest_call.as_ref().is_some_and(returned_on_time)
        && state_equal
        && cpu_known
        && work_complete;
    (
        node,
        json!({
            "phase": number, "construction_count": ATTACKS,
            "complete_phase_wall_ns": ns(complete_phase_start),
            "all_preparation_wall_ns": all_preparation_wall_ns,
            "all_preparation_thread_cpu_ns": all_preparation_thread_cpu_ns,
            "attacker_worker_cpu_ns": attacker_worker_cpu_ns,
            "attacker_preparation_and_worker_cpu_ns": attacker_preparation_and_worker_cpu_ns,
            "attacker_total_scope": "two disjoint preparation/worker intervals; includes inner trial/call diagnostics; excludes parent thread spawn/join, public context acquisition and final report file output",
            "constructed_hits": constructed_hits, "exhausted_searches": exhausted_searches,
            "submitted_attacks": submitted_attacks, "complete_denominators": complete_denominators,
            "attacker_and_client_cpu_known": construction_cpu_known && client_cpu_known,
            "all_preparation_cpu_includes_construction_subintervals": true,
            "from_zero": attack_rows, "honest_reads": read_rows,
            "honest_submit": honest_call, "honest_build_error": honest_build_error,
            "honest_build_wall_ns": honest_build_wall_ns,
            "honest_build_coordinator_cpu_ns": honest_build_coordinator_cpu_ns,
            "honest_build_aggregate_cpu_ns": null,
            "honest_worker_cpu_measured_by_this_clock": false,
            "honest_producer_scope": "unchanged default native producer; not claimed cheapest",
            "late_transcript_rejections": late_rejections, "honest_read_successes": read_successes,
            "no_attack_accepted": no_attack_accepted, "cpu_measurements_known": cpu_known,
            "all_started_work_finished": work_complete, "full_native_state_equal": state_equal,
            "service": service_outcome, "finite_target_met": passed,
        }),
    )
}

#[test]
fn from_zero_service_shares_cpu_with_honest_work_and_reopened_owner() {
    let temporary = tempfile::tempdir().unwrap();
    let output = std::env::var_os("TRNM_PUBLIC_V3_FROM_ZERO_DIR")
        .map(std::path::PathBuf::from)
        .or_else(|| {
            // The full workspace lane does not use the standalone driver.
            // Keep its actual failure reports inside the existing upload root,
            // rather than deleting them with a temporary directory on unwind.
            std::env::var_os("TRNM_CI_RECEIPT_DIR")
                .map(|root| std::path::PathBuf::from(root).join("public-v3-from-zero-suite"))
        });
    let path = if let Some(path) = output {
        fs::create_dir(&path).unwrap(); // Never overwrite an earlier observation.
        path
    } else {
        temporary.path().to_path_buf()
    };
    let settings = Settings::development(Some(ingress::now().unwrap() - 100)).unwrap();
    let receiver = path.join("receiver");
    let mut node = Node::open(&receiver, settings.clone(), 2).unwrap();
    node.enable_local_mempool(PoolLimits {
        max_records: 16,
        max_bytes: 32768,
        max_group_members: 4,
        critical_reserve: 0,
        max_removals: 64,
        preview_miner: development_public(0).unwrap(),
    })
    .unwrap();
    let context_start = Instant::now();
    let target = node.expected_target(settings.genesis()).unwrap();
    let public_context_read_wall_ns = ns(context_start);
    let mut producer = Node::open(&path.join("producer"), settings.clone(), 2).unwrap();
    let server = PublicServer::new(identity(71), policy()).unwrap();
    let domain = server.mutation_cpu_domain();
    let epoch = Instant::now();
    let (node, first) = phase(0, node, &mut producer, server, target, epoch);
    let before = node.read_active().unwrap();
    drop(node);
    let reopen_start = Instant::now();
    let reopened = Node::open(&receiver, settings.clone(), 2).unwrap();
    let after = reopened.read_active().unwrap();
    let reopen_wall_ns = ns(reopen_start);
    let reopen_equal = before == after;
    // Crucially retain the exact CPU domain, rather than mint a fresh service
    // burst on the owner reopen. This is still same-process, not a power cut.
    let server = PublicServer::with_continuous_domain(identity(71), policy(), &domain).unwrap();
    let (node, second) = phase(1, reopened, &mut producer, server, target, epoch);
    let passed =
        reopen_equal && first["finite_target_met"] == true && second["finite_target_met"] == true;
    let report = json!({
        "schema": "public-v3-local-from-zero-service-v2", "network": hex::encode(settings.network()),
        "parameters": hex::encode(settings.parameters()), "genesis": hex::encode(settings.genesis()),
        "target": hex::encode(target), "policy_id": hex::encode(policy().id()),
        "public_context_read_wall_ns": public_context_read_wall_ns,
        "phases": [first, second], "reopen_wall_ns": reopen_wall_ns, "reopen_state_equal": reopen_equal,
        "cpu_domain_retained_across_owner_reopen": true,
        "scope": "finite local TCP; from-zero preparation and calling-thread client CPU, with real shared receiver CPU; zero claimed C; default honest producer; same-process owner reopen; no aggregate honest CPU or global speedup/energy ratio",
        "budget_depletion_demonstrated": false,
        "all_requested_reads_required_on_time": true,
        "public_network_ready": false, "independent_accepted": false,
        "work_profile_qualified": false, "resource_fairness_qualified": false,
        "physical_power_loss": false, "production_activation": false, "finite_target_met": passed,
    });
    fs::write(
        path.join("report.json"),
        serde_json::to_vec_pretty(&report).unwrap(),
    )
    .unwrap();
    drop(node);
    drop(producer);
    println!(
        "{}",
        json!({"schema": report["schema"], "finite_target_met": passed, "public_network_ready": false})
    );
    assert!(
        passed,
        "see retained from-zero trials, request failures and service CPU observations"
    );
    sustained_observation(&path);
}

#[test]
fn from_zero_search_preserves_misses_exhaustion_and_full_replay_rejection() {
    let (a, b) = maintenance();
    let task = pon_work::task_id(&a, &b).unwrap();
    let mut target = [255; 32];
    target[0] = 7;
    // A fixed wire fixture, not a development ledger or a mined parent.
    let header = Header {
        network: [1; 32],
        parameters: [2; 32],
        parent: [3; 32],
        height: 1,
        timestamp: 1_750_000_001,
        target,
        miner: [4; 32],
        transactions: sequence_root("transactions", &[]),
        state: [0; 32],
        receipts: [0; 32],
        work_task: task,
        nonce: 10_000,
    };
    let found = search_from_zero(header.clone(), &a, &b, SEARCH_BUDGET);
    let packet = found
        .packet
        .as_ref()
        .expect("this fixed bounded fixture must hit");
    let trials = found.observation["attempts"].as_array().unwrap();
    // Cross-language fixed bytes; generated by the separate Python scalar reader.
    assert_eq!(
        hex::encode(header.challenge()),
        "dfb0f6857b75ffec4d4260e2cc7a6585684bf7e9a977678b4c49fe067c2b5f9a"
    );
    assert_eq!(trials.len(), 22);
    assert_eq!(
        hex::encode(hash(b"from-zero-fixture", &[&packet.encode().unwrap()])),
        "27ef60d9135b2d228d533fa8f28c473b36e1758433d0638e83bc60e1bba2cbe0"
    );
    for (index, row) in trials.iter().enumerate() {
        assert_eq!(row["nonce"], index as u64);
        assert_eq!(row["target_hit"], index + 1 == trials.len());
    }
    assert_eq!(found.observation["winner_nonce"], (trials.len() - 1) as u64);
    let mut tiles = 0;
    let mut products = 0;
    let mut capabilities = 0;
    let error = pon_work::verify_reference_with_progress(
        header.challenge(),
        task,
        target,
        &packet.proof,
        &mut |point| {
            match point {
                pon_work::VerificationProgress::TranscriptTile { .. } => tiles += 1,
                pon_work::VerificationProgress::BeforeProduct => products += 1,
                pon_work::VerificationProgress::BeforeVerifiedWork => capabilities += 1,
                _ => {}
            }
            Ok::<(), ()>(())
        },
    )
    .unwrap_err();
    assert_eq!(
        error,
        pon_work::VerificationError::Relation(pon_work::WorkError::Transcript)
    );
    assert_eq!(tiles, 512);
    assert_eq!((products, capabilities), (0, 0));
    assert_eq!(
        pon_work::verify(header.challenge(), task, target, &packet.proof).unwrap_err(),
        pon_work::WorkError::Transcript
    );
    assert_eq!(
        pon_work::verify_limb(header.challenge(), task, target, &packet.proof).unwrap_err(),
        pon_work::WorkError::Transcript
    );
    // Nonzero target: genuine bounded misses, not the zero-target admission filter.
    let mut hard = header.clone();
    hard.target = [0; 32];
    hard.target[31] = 1;
    let exhausted = search_from_zero(hard, &a, &b, 64);
    assert!(exhausted.packet.is_none());
    assert_eq!(exhausted.observation["status"], "exhausted");
    assert_eq!(
        exhausted.observation["attempts"].as_array().unwrap().len(),
        64
    );
    assert!(exhausted.observation["winner_nonce"].is_null());
    assert!(exhausted.observation["packet"].is_null());
    let no_budget = search_from_zero(header, &a, &b, 0);
    assert!(no_budget.packet.is_none());
    assert_eq!(no_budget.observation["attempts"], json!([]));
    assert_eq!(no_budget.observation["setup_calls"], 1);
}

#[test]
fn four_from_zero_w1_traces_keep_native_state_and_chainwork_unchanged() {
    // One actual genesis header/challenge/task/target, four distinct fake traces.
    // None of the four attack submissions acquires a valid work proof.
    let temp = tempfile::tempdir().unwrap();
    let now = ingress::now().unwrap();
    let settings = Settings::development(Some(now - 100)).unwrap();
    let mut node = Node::open(temp.path(), settings.clone(), 2).unwrap();
    let (a, b) = maintenance();
    let task = pon_work::task_id(&a, &b).unwrap();
    let genesis = settings.genesis();
    let target = node.expected_target(genesis).unwrap();
    let mut header = genesis_header(&settings, target, 10_000, task);
    // This must be a fresh valid Node header context, not the legacy fixed
    // 2025 test header that would fail TIME before W1 verification.
    header.timestamp = settings.genesis_time() + 1;
    header.miner = development_public(0).unwrap();
    let challenge = header.challenge();
    let initial_stats = node.stats().unwrap();
    let initial_active = node.read_active().unwrap();
    let construction_started = Instant::now();
    let construction_cpu = ThreadCpuStamp::start();
    let prefix = w1_from_zero::proof_prefix(&a, &b).unwrap();
    let mut cases = Vec::new();
    for nonce in 0..128_u64 {
        let (trace, ticket) = w1_from_zero::trial(challenge, nonce);
        if target != [0; 32] && ticket <= target {
            let mut proof = prefix.clone();
            proof[pon_work::PROOF_BYTES - 32..].copy_from_slice(&trace);
            cases.push((nonce, trace, ticket, proof));
        }
        if cases.len() == 4 {
            break;
        }
    }
    let total_construction_cpu_ns = cpu_elapsed(construction_cpu);
    let total_construction_wall_ns = ns(construction_started);
    assert_eq!(cases.len(), 4, "bounded four-case search must succeed");
    let mut observations = Vec::new();
    for (nonce, trace, ticket, proof) in cases {
        assert_eq!(
            pon_work::precheck_proof_statement(challenge, task, target, &proof),
            Ok(())
        );
        let full_started = Instant::now();
        let full_cpu = ThreadCpuStamp::start();
        let mut tiles = 0;
        let mut post_replay = 0;
        let checked = pon_work::verify_reference_with_progress(
            challenge,
            task,
            target,
            &proof,
            &mut |point| {
                match point {
                    pon_work::VerificationProgress::TranscriptTile { .. } => tiles += 1,
                    pon_work::VerificationProgress::BeforeProduct
                    | pon_work::VerificationProgress::BeforeVerifiedWork => post_replay += 1,
                    _ => {}
                }
                Ok::<(), ()>(())
            },
        );
        let full_cpu_ns = cpu_elapsed(full_cpu);
        let full_wall_ns = ns(full_started);
        assert!(matches!(
            checked,
            Err(pon_work::VerificationError::Relation(
                pon_work::WorkError::Transcript
            ))
        ));
        assert_eq!(
            tiles, 512,
            "reject only after full scalar transcript replay"
        );
        assert_eq!(
            post_replay, 0,
            "forgery must not reach product/VerifiedWork"
        );
        assert!(matches!(
            pon_work::verify(challenge, task, target, &proof),
            Err(pon_work::WorkError::Transcript)
        ));
        assert!(matches!(
            pon_work::verify_limb(challenge, task, target, &proof),
            Err(pon_work::WorkError::Transcript)
        ));
        let packet = Packet {
            header: header.clone(),
            transactions: vec![],
            proof: proof.clone(),
        };
        let admission_started = Instant::now();
        let admission_cpu = ThreadCpuStamp::start();
        let error = node.admit(&packet, now).unwrap_err().to_string();
        let admission_cpu_ns = cpu_elapsed(admission_cpu);
        let admission_wall_ns = ns(admission_started);
        assert_eq!(error, "WORK:Transcript");
        assert_eq!(node.stats().unwrap(), initial_stats);
        assert_eq!(node.read_active().unwrap(), initial_active);
        observations.push(json!({
            "nonce": nonce,
            "trace": hex::encode(trace),
            "ticket": hex::encode(ticket),
            "proof_identity": hex::encode(hash(b"p0-false-proof", &[&proof])),
            "replayed_tiles": tiles,
            "verified_work": false,
            "full_verify_cpu_ns": full_cpu_ns,
            "full_verify_wall_ns": full_wall_ns,
            "native_admission_cpu_ns": admission_cpu_ns,
            "native_admission_wall_ns": admission_wall_ns,
            "native_admission_result": error,
            "state_and_chainwork_unchanged": true,
        }));
    }
    drop(node);
    let reopened = Node::open(temp.path(), settings, 2).unwrap();
    assert_eq!(reopened.stats().unwrap(), initial_stats);
    assert_eq!(reopened.read_active().unwrap(), initial_active);
    let report = json!({
        "schema": "trnm-p0-four-from-zero-native-v1",
        "challenge": hex::encode(challenge),
        "target": hex::encode(target),
        "task": hex::encode(task),
        "header": hex::encode(header.encode()),
        "total_construction_cpu_ns": total_construction_cpu_ns,
        "total_construction_wall_ns": total_construction_wall_ns,
        "proof_search_bound": 128,
        "cases": observations,
        "valid_proof_generation": false,
        "native_state_and_chainwork_unchanged": true,
        "public_network_ready": false,
        "independent_accepted": false,
        "production_activation": false,
    });
    println!("{report}");
    // Create-only raw report prevents overwriting an earlier measurement.
    if let Some(path) = std::env::var_os("TRNM_W1_FOUR_NATIVE_REPORT") {
        use std::io::Write;
        let mut output = fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(path)
            .unwrap();
        output
            .write_all(serde_json::to_string_pretty(&report).unwrap().as_bytes())
            .unwrap();
        output.write_all(b"\n").unwrap();
        output.sync_all().unwrap();
    }
}

#[test]
fn caller_cpu_clock_keeps_missing_overflow_and_wrong_owner_distinct() {
    assert_eq!(checked_cpu_ns(0, 0), Some(0));
    assert_eq!(checked_cpu_ns(1, 999_999_999), Some(1_999_999_999));
    assert_eq!(checked_cpu_ns(-1, 0), None);
    assert_eq!(checked_cpu_ns(0, -1), None);
    assert_eq!(checked_cpu_ns(0, 1_000_000_000), None);
    assert_eq!(checked_cpu_ns(i64::MAX, 0), None);
    assert_eq!(cpu_elapsed(None), None);
    let wrong_owner = ThreadCpuStamp {
        owner: thread::current().id(),
        value: 0,
    };
    assert_eq!(
        thread::spawn(move || wrong_owner.finish()).join().unwrap(),
        None
    );
    #[cfg(target_os = "linux")]
    {
        let actual = ThreadCpuStamp::start().expect("Linux thread CPU clock required");
        let mut bytes = [1u8; 32];
        for _ in 0..128 {
            bytes = hash(b"test-thread-cpu", &[std::hint::black_box(&bytes)]);
        }
        std::hint::black_box(bytes);
        assert!(actual.finish().is_some_and(|value| value > 0));
        let reversed = ThreadCpuStamp {
            owner: thread::current().id(),
            value: u64::MAX,
        };
        assert_eq!(reversed.finish(), None);
    }
}

// Additional mandatory observation in the existing exact-named service test.
// Original finite v2 report and all its assertions remain unchanged.
const PRESSURE_MS: u64 = 4_000;
const PRESSURE_WORKERS: usize = 16;
const PRESSURE_CALLS_PER_WORKER: usize = 1_024;

fn compact_pressure_call(mut row: Value, packet_index: Option<usize>) -> Value {
    // Full immutable packets are retained once in the construction table. Do
    // not retain another 98-KiB hex string for every retransmitted false proof.
    let request = row.as_object_mut().unwrap().remove("request").unwrap();
    let bytes = serde_json::to_vec(&request).unwrap();
    row["recorded_request_digest"] = json!(hex::encode(hash(
        b"pressure-recorded-request-v1",
        &[&bytes]
    )));
    row["recorded_request_bytes"] = json!(bytes.len());
    row["packet_index"] = json!(packet_index);
    row
}

fn sustained_phase(
    number: u64,
    node: Node,
    producer: &mut Node,
    server: PublicServer,
    epoch: Instant,
) -> (Node, Value) {
    let settings = node.settings().clone();
    let target = node.expected_target(settings.genesis()).unwrap();
    let domain = server.mutation_cpu_domain();
    let initial_budget = domain.observe().unwrap();
    let (a, b) = maintenance();
    let task = pon_work::task_id(&a, &b).unwrap();
    let prep_wall = Instant::now();
    let prep_cpu = ThreadCpuStamp::start();
    let searches: Vec<_> = (0..16)
        .map(|i| {
            search_from_zero(
                genesis_header(&settings, target, 50_000 + number * 16 + i, task),
                &a,
                &b,
                SEARCH_BUDGET,
            )
        })
        .collect();
    let preparation_cpu_ns = cpu_elapsed(prep_cpu);
    let preparation_wall_ns = ns(prep_wall);
    let construction: Vec<_> = searches.iter().map(|s| s.observation.clone()).collect();
    let packets: Arc<Vec<Option<String>>> = Arc::new(
        searches
            .iter()
            .map(|s| s.observation["packet"].as_str().map(str::to_owned))
            .collect(),
    );
    // Diagnostic verifications are not attacker preparation and precede the
    // service window. A valid proof was never acquired to build these inputs.
    let diagnostic_start = Instant::now();
    for search in &searches {
        if let Some(packet) = &search.packet {
            for verify in [
                pon_work::verify,
                pon_work::verify_reference,
                pon_work::verify_limb,
            ] {
                assert_eq!(
                    verify(packet.header.challenge(), task, target, &packet.proof).unwrap_err(),
                    pon_work::WorkError::Transcript
                );
            }
        }
    }
    let diagnostic_wall_ns = ns(diagnostic_start);
    let build_start = Instant::now();
    let build_cpu = ThreadCpuStamp::start();
    let honest_packet = producer
        .mine(
            vec![],
            settings.genesis_time() + 10 * (number + 1),
            ingress::now().unwrap(),
        )
        .unwrap();
    let honest_build_calling_thread_cpu_ns = cpu_elapsed(build_cpu);
    let honest_build_wall_ns = ns(build_start);
    let honest_wire = hex::encode(honest_packet.encode().unwrap());
    let expected_id = honest_packet.id().unwrap();

    let owner = Arc::new(Mutex::new(node));
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    let stop = Arc::new(AtomicBool::new(false));
    let metrics = Arc::new(Mutex::new(public_v3::PublicMetrics::default()));
    let observer = public_v3::PublicRequestObserver::new(16_384).unwrap();
    let (shared, signal, metric_owner, capture) = (
        owner.clone(),
        stop.clone(),
        metrics.clone(),
        observer.clone(),
    );
    let service = RunningService {
        stop,
        worker: Some(thread::spawn(move || {
            match public_v3::serve_public_protected_v3_with_request_observer(
                listener,
                shared,
                Duration::from_secs(30),
                signal,
                server,
                metric_owner,
                capture,
            ) {
                Ok(metrics) => json!({"metrics": metrics, "error": null}),
                Err(error) => json!({"metrics": null, "error": error.to_string()}),
            }
        })),
    };
    let client = Client {
        address,
        settings: settings.clone(),
        epoch,
    };
    let barrier = Arc::new(Barrier::new(PRESSURE_WORKERS + 2));
    // One common wall window. Request construction, negotiation, backpressure,
    // ticket search and failures all consume it; no retry renews that window.
    let window_start = Instant::now();
    let window_end = window_start + Duration::from_millis(PRESSURE_MS);
    let mut attacks = Vec::new();
    for worker in 0..PRESSURE_WORKERS {
        let (client, barrier, packets) = (client.clone(), barrier.clone(), packets.clone());
        attacks.push(thread::spawn(move || {
            barrier.wait();
            let cpu = ThreadCpuStamp::start();
            let started_ns = ns(epoch);
            let mut rows = Vec::new();
            for attempt in 0..PRESSURE_CALLS_PER_WORKER {
                if Instant::now() >= window_end {
                    break;
                }
                let index = (attempt * PRESSURE_WORKERS + worker) % packets.len();
                if let Some(packet) = &packets[index] {
                    let who = 80 + ((attempt + worker * 37) % 150) as u8;
                    let call = client.call(
                        "sustained_from_zero",
                        who,
                        Request::Submit {
                            packet: packet.clone(),
                        },
                    );
                    rows.push(compact_pressure_call(call, Some(index)));
                } else {
                    rows.push(json!({"status": "not_submitted_exhausted", "packet_index": index}));
                }
            }
            let cpu_ns = cpu_elapsed(cpu);
            json!({"worker": worker, "started_ns": started_ns, "ended_ns": ns(epoch),
                "calling_thread_cpu_ns": cpu_ns, "attempt_cap": PRESSURE_CALLS_PER_WORKER,
                "attempt_cap_reached": rows.len() == PRESSURE_CALLS_PER_WORKER,
                "calls": rows})
        }));
    }
    let (read_client, read_barrier) = (client.clone(), barrier.clone());
    let reads = thread::spawn(move || {
        read_barrier.wait();
        let cpu = ThreadCpuStamp::start();
        let mut rows = Vec::new();
        while Instant::now() < window_end && rows.len() < 256 {
            rows.push(compact_pressure_call(
                read_client.call("sustained_honest_read", 72, Request::Head),
                None,
            ));
            thread::sleep(
                Duration::from_millis(40).min(window_end.saturating_duration_since(Instant::now())),
            );
        }
        (rows, cpu_elapsed(cpu))
    });
    barrier.wait();
    let mut submissions = Vec::new();
    let mut budget_samples = Vec::new();
    // Retain every refusal of the SAME real packet. Once acknowledged, no
    // duplicate acknowledgement is counted as another successful native block.
    while Instant::now() < window_end && budget_samples.len() < 256 {
        budget_samples
            .push(json!({"elapsed_ns": ns(window_start), "meter": domain.observe().unwrap()}));
        if submissions.len() < 16 && !submissions.iter().any(|r: &Value| r["status"] == "ok") {
            submissions.push(compact_pressure_call(
                client.call(
                    "sustained_honest_submit",
                    73,
                    Request::Submit {
                        packet: honest_wire.clone(),
                    },
                ),
                None,
            ));
        }
        thread::sleep(
            Duration::from_millis(40).min(window_end.saturating_duration_since(Instant::now())),
        );
    }
    let attack_rows: Vec<_> = attacks.into_iter().map(|h| h.join().unwrap()).collect();
    let (read_rows, reader_cpu_ns) = reads.join().unwrap();
    let traffic_wall_ns = ns(window_start);
    let budget_at_traffic_end = domain.observe().unwrap();
    let after_pressure = client.call("post_pressure_head", 72, Request::Head);
    let service_outcome = service.finish();
    let captured = observer.snapshot();
    let node = Arc::try_unwrap(owner).ok().unwrap().into_inner().unwrap();
    let actual = node.read_active().unwrap();
    let expected = producer.read_active().unwrap();
    let no_attack_accepted = attack_rows.iter().all(|w| {
        w["calls"]
            .as_array()
            .unwrap()
            .iter()
            .all(|r| r["status"] != "ok")
    });
    let reads_on_time = read_rows
        .iter()
        .filter(|r| r["status"] == "ok" && r["returned_after_deadline"] == false)
        .count();
    let honest_admitted =
        actual.0 == expected_id && actual.0 == expected.0 && actual.2 == expected.2;
    let honest_ack_on_time = submissions
        .iter()
        .any(|r| r["status"] == "ok" && r["returned_after_deadline"] == false);
    let observations_complete = captured.coverage_complete();
    let m = &service_outcome["metrics"];
    let charged = m["mutation_cpu_charged_ns"].as_u64();
    let work = m["mutation_full_work_cpu_ns"].as_u64();
    let rest = m["mutation_dispatch_excluding_work_cpu_ns"].as_u64();
    let accounting_closed = charged
        .zip(work.zip(rest))
        .is_some_and(|(all, (w, r))| w.checked_add(r) == Some(all))
        && m["mutation_cpu_clock_failures"] == 0
        && m["mutation_cpu_in_flight_after_shutdown"] == 0
        && m["mutation_cpu_unavailable_after_shutdown"] == false
        && m["work_started"] == m["work_finished"];
    let below_start_reserve_observed = budget_samples.iter().any(|r| {
        r["meter"]["stored_credit_ns"]
            .as_i64()
            .is_some_and(|v| v < 100_000_000)
    });
    let observed_debt = budget_samples.iter().any(|r| {
        r["meter"]["stored_credit_ns"]
            .as_i64()
            .is_some_and(|v| v < 0)
    });
    let mutation_cpu_refusals = m["mutation_cpu_refusals"].as_u64().unwrap_or(0);
    let budget_depletion_observed =
        below_start_reserve_observed || observed_debt || mutation_cpu_refusals > 0;
    let attack_cpu = attack_rows.iter().try_fold(0u64, |n, r| {
        n.checked_add(r["calling_thread_cpu_ns"].as_u64()?)
    });
    let attacker_cpu_ns = preparation_cpu_ns
        .zip(attack_cpu)
        .and_then(|(p, w)| p.checked_add(w));
    let caps_not_reached = attack_rows
        .iter()
        .all(|r| r["attempt_cap_reached"] == false);
    let service_target_met = !read_rows.is_empty()
        && reads_on_time == read_rows.len()
        && honest_ack_on_time
        && honest_admitted
        && after_pressure["status"] == "ok";
    let invariant_target_met = no_attack_accepted
        && observations_complete
        && accounting_closed
        && attacker_cpu_ns.is_some()
        && service_outcome["error"].is_null();
    (
        node,
        json!({
            "phase": number, "target": hex::encode(target), "initial_meter": initial_budget,
            "construction": construction, "preparation_cpu_ns": preparation_cpu_ns,
            "preparation_wall_ns": preparation_wall_ns, "diagnostic_verification_wall_ns": diagnostic_wall_ns,
            "honest_packet": hex::encode(honest_packet.encode().unwrap()),
            "honest_build_wall_ns": honest_build_wall_ns,
            "honest_build_calling_thread_cpu_ns": honest_build_calling_thread_cpu_ns,
            "honest_build_aggregate_cpu_ns": null,
            "requested_window_ns": PRESSURE_MS * 1_000_000, "traffic_and_join_wall_ns": traffic_wall_ns,
            "attacks": attack_rows, "attacker_preparation_plus_workers_cpu_ns": attacker_cpu_ns,
            "attacker_cpu_scope": "disjoint preparation plus joined client threads; excludes parent setup/join, diagnostic verifiers, server, energy and final report encoding",
            "honest_reads": read_rows, "reader_cpu_ns": reader_cpu_ns, "reads_on_time": reads_on_time,
            "honest_submissions": submissions, "post_pressure_head": after_pressure,
            "meter_samples": budget_samples, "meter_at_traffic_end": budget_at_traffic_end,
            "stored_credit_below_start_reserve_observed": below_start_reserve_observed,
            "negative_stored_credit_observed": observed_debt,
            "mutation_cpu_refusals": mutation_cpu_refusals,
            "budget_depletion_observed": budget_depletion_observed,
            "attempt_caps_not_reached": caps_not_reached, "observations": captured,
            "service": service_outcome, "no_attack_accepted": no_attack_accepted,
            "accounting_closed": accounting_closed, "full_native_state_equal": honest_admitted,
            "service_target_met": service_target_met, "invariant_target_met": invariant_target_met,
            "client_confirmed_transactions": null, "strongest_honest_producer_used": false,
            "public_network_ready": false, "resource_fairness_qualified": false,
            "work_profile_qualified": false, "production_activation": false,
        }),
    )
}

fn sustained_observation(path: &std::path::Path) {
    let path = path.join("sustained");
    fs::create_dir(&path).unwrap();
    // Fixed material context is identical on both architectures. Concurrency,
    // attempted counts, outcomes and timing remain observations, not equal streams.
    let settings = Settings::development(Some(1_750_000_000)).unwrap();
    let receiver = path.join("receiver");
    let mut node = Node::open(&receiver, settings.clone(), 1).unwrap();
    node.enable_local_mempool(PoolLimits {
        max_records: 16,
        max_bytes: 32768,
        max_group_members: 4,
        critical_reserve: 0,
        max_removals: 64,
        preview_miner: development_public(0).unwrap(),
    })
    .unwrap();
    let mut producer = Node::open(&path.join("producer"), settings.clone(), 1).unwrap();
    let server = PublicServer::new(identity(71), policy()).unwrap();
    let domain = server.mutation_cpu_domain();
    let epoch = Instant::now();
    let (node, first) = sustained_phase(0, node, &mut producer, server, epoch);
    let before = node.read_active().unwrap();
    let meter_before = domain.observe().unwrap();
    drop(node);
    let reopen_start = Instant::now();
    let node = Node::open(&receiver, settings.clone(), 1).unwrap();
    let reopen_equal = before == node.read_active().unwrap();
    let server = PublicServer::with_continuous_domain(identity(71), policy(), &domain).unwrap();
    let meter_after = server.mutation_cpu_domain().observe().unwrap();
    let same_meter =
        meter_before == meter_after && domain.shares_domain_with(&server.mutation_cpu_domain());
    let reopen_wall_ns = ns(reopen_start);
    let (node, second) = sustained_phase(1, node, &mut producer, server, epoch);
    let passed = reopen_equal
        && same_meter
        && first["invariant_target_met"] == true
        && second["invariant_target_met"] == true
        && first["service_target_met"] == true
        && second["service_target_met"] == true
        && first["attempt_caps_not_reached"] == true
        && second["attempt_caps_not_reached"] == true;
    let report = json!({"schema": "public-v3-sustained-local-from-zero-v1",
        "network": hex::encode(settings.network()), "parameters": hex::encode(settings.parameters()),
        "genesis": hex::encode(settings.genesis()), "policy_id": hex::encode(policy().id()),
        "phases": [first, second], "reopen_state_equal": reopen_equal,
        "same_stored_cpu_meter_across_reopen": same_meter,
        "meter_before_reopen": meter_before, "meter_after_reopen": meter_after,
        "reopen_wall_ns": reopen_wall_ns,
        "budget_depletion_demonstrated": first["budget_depletion_observed"] == true
            || second["budget_depletion_observed"] == true,
        "finite_service_target_met": passed, "independent_accepted": false,
        "physical_power_loss": false, "ordinary_hepta_entry": false,
        "public_network_ready": false, "resource_fairness_qualified": false,
        "work_profile_qualified": false, "production_activation": false});
    fs::write(
        path.join("report.json"),
        serde_json::to_vec_pretty(&report).unwrap(),
    )
    .unwrap();
    drop(node);
    drop(producer);
    println!(
        "{}",
        json!({"schema": report["schema"], "finite_service_target_met": passed,
            "report_path": path.join("report.json"),
            "phases": report["phases"].as_array().unwrap().iter().map(|phase| json!({
                "phase": phase["phase"], "service_target_met": phase["service_target_met"],
                "invariant_target_met": phase["invariant_target_met"],
                "accounting_closed": phase["accounting_closed"],
                "full_native_state_equal": phase["full_native_state_equal"],
                "reads_on_time": phase["reads_on_time"],
                "requested_reads": phase["honest_reads"].as_array().unwrap().len(),
                "measurement_failures": phase["observations"]["measurement_failures"],
                "records_not_retained": phase["observations"]["records_not_retained"]
            })).collect::<Vec<_>>()})
    );
    assert!(
        passed,
        "see sustained/report.json; failed attempts and non-depletion are retained"
    );
}

// This successor compares identical signed business packets under two real
// service runs. The independent client owns its own validating ledger; the
// server's Head/History response alone cannot manufacture confirmation.
fn confirmation_transfer(settings: &Settings, account_sequence: u64) -> Vec<u8> {
    let mut payload = development_public(1).unwrap().to_vec();
    payload.extend(1u64.to_le_bytes());
    let mut tx = Envelope {
        network: settings.network(),
        sender: development_public(0).unwrap(),
        nonce: account_sequence,
        expiry: 1000,
        fee_limit: 1_000_000,
        tag: 1,
        payload,
        signature: [0; 64],
    };
    let key =
        signing_key_from_hex(&hex::encode(hash(b"DEV-ONLY-KEY", &[&0u64.to_le_bytes()]))).unwrap();
    tx.signature = hex::decode(sign_hex(&key, &tx.signing_digest().unwrap()))
        .unwrap()
        .try_into()
        .unwrap();
    tx.encode().unwrap()
}

fn signed_confirmation_phase(
    path: &std::path::Path,
    settings: &Settings,
    packets: &[Packet],
    false_wires: Arc<Vec<Option<String>>>,
    pressured: bool,
) -> Value {
    // The original observation retains its exact sixteen-packet replay stream.
    // A separately named diagnostic can supply fresh challenges without
    // changing this test's packets, budgets, deadlines or acceptance criteria.
    let prepare: ConfirmationAttackBuilder = Arc::new(move |worker, attempt| {
        let index = (attempt * PRESSURE_WORKERS + worker) % false_wires.len();
        (index, false_wires[index].clone(), None)
    });
    signed_confirmation_phase_with_builder(path, settings, packets, prepare, pressured)
}

type ConfirmationAttackBuilder =
    Arc<dyn Fn(usize, usize) -> (usize, Option<String>, Option<Value>) + Send + Sync>;

fn signed_confirmation_phase_with_builder(
    path: &std::path::Path,
    settings: &Settings,
    packets: &[Packet],
    prepare: ConfirmationAttackBuilder,
    pressured: bool,
) -> Value {
    // Opt-in diagnostic only; preserve the original default traffic envelope.
    let mut phase_cost = (std::env::var_os("TRNM_CONFIRMATION_PHASE_PROCESS_COST").as_deref()
        == Some(std::ffi::OsStr::new("1")))
    .then(|| phase_cost::PhaseCost::start(path));
    fs::create_dir(path).unwrap();
    let mut verifier = Node::open(&path.join("independent-client"), settings.clone(), 1).unwrap();
    let mut receiver = Node::open(&path.join("receiver"), settings.clone(), 1).unwrap();
    receiver
        .enable_local_mempool(PoolLimits {
            max_records: 16,
            max_bytes: 32768,
            max_group_members: 4,
            critical_reserve: 0,
            max_removals: 64,
            preview_miner: development_public(0).unwrap(),
        })
        .unwrap();
    let initial = receiver.read_active().unwrap();
    let target = receiver.expected_target(settings.genesis()).unwrap();
    let owner = Arc::new(Mutex::new(receiver));
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    let stop = Arc::new(AtomicBool::new(false));
    let metrics = Arc::new(Mutex::new(public_v3::PublicMetrics::default()));
    let observer = public_v3::PublicRequestObserver::new(16_384).unwrap();
    let server = PublicServer::new(identity(71), policy()).unwrap();
    let domain = server.mutation_cpu_domain();
    let initial_meter = domain.observe().unwrap();
    let (shared, signal, measurement, capture) =
        (owner.clone(), stop.clone(), metrics, observer.clone());
    if let Some(cost) = &mut phase_cost {
        cost.mark();
    }
    let service = RunningService {
        stop,
        worker: Some(thread::spawn(move || {
            match public_v3::serve_public_protected_v3_with_request_observer(
                listener,
                shared,
                Duration::from_secs(30),
                signal,
                server,
                measurement,
                capture,
            ) {
                Ok(metrics) => json!({"metrics": metrics, "error": null}),
                Err(error) => json!({"metrics": null, "error": error.to_string()}),
            }
        })),
    };
    let epoch = Instant::now();
    let client = Client {
        address,
        settings: settings.clone(),
        epoch,
    };
    let workers = if pressured { PRESSURE_WORKERS } else { 0 };
    let barrier = Arc::new(Barrier::new(workers + 2));
    let completed = Arc::new(AtomicU64::new(0));
    let end = epoch + Duration::from_millis(PRESSURE_MS);
    let mut attacks = Vec::new();
    for worker in 0..workers {
        let (client, barrier, prepare, completed) = (
            client.clone(),
            barrier.clone(),
            prepare.clone(),
            completed.clone(),
        );
        attacks.push(thread::spawn(move || {
            barrier.wait();
            let cpu = ThreadCpuStamp::start();
            let mut rows = Vec::new();
            for attempt in 0..PRESSURE_CALLS_PER_WORKER {
                if Instant::now() >= end {
                    break;
                }
                let (index, packet, construction) = prepare(worker, attempt);
                let mut row = if let Some(packet) = packet {
                    let row = compact_pressure_call(
                        client.call_before(
                            "confirmation_from_zero",
                            80 + ((attempt + worker * 37) % 150) as u8,
                            Request::Submit { packet },
                            Some(end),
                        ),
                        Some(index),
                    );
                    completed.fetch_add(1, Ordering::AcqRel);
                    row
                } else {
                    json!({"status": "not_submitted_exhausted", "packet_index": index})
                };
                if let Some(construction) = construction {
                    row["from_zero_construction"] = construction;
                }
                rows.push(row);
            }
            json!({"worker": worker, "calling_thread_cpu_ns": cpu_elapsed(cpu),
                "attempt_cap_reached": rows.len() == PRESSURE_CALLS_PER_WORKER, "calls": rows})
        }));
    }
    let (reader, read_barrier) = (client.clone(), barrier.clone());
    let reads = thread::spawn(move || {
        read_barrier.wait();
        let cpu = ThreadCpuStamp::start();
        let mut rows = Vec::new();
        while Instant::now() < end && rows.len() < 256 {
            rows.push(compact_pressure_call(
                reader.call_before("confirmation_honest_head", 72, Request::Head, Some(end)),
                None,
            ));
            thread::sleep(
                Duration::from_millis(40).min(end.saturating_duration_since(Instant::now())),
            );
        }
        (rows, cpu_elapsed(cpu))
    });
    barrier.wait();
    while pressured && completed.load(Ordering::Acquire) == 0 && Instant::now() < end {
        thread::sleep(Duration::from_millis(1));
    }
    let completed_before_business = completed.load(Ordering::Acquire);
    let business_started_ns = ns(epoch);
    let mut submissions = Vec::new();
    let mut next_packet = 0;
    while next_packet < packets.len() && Instant::now() < end && submissions.len() < 64 {
        let mut row = compact_pressure_call(
            client.call_before(
                "confirmation_honest_submit",
                73,
                Request::Submit {
                    packet: hex::encode(packets[next_packet].encode().unwrap()),
                },
                Some(end),
            ),
            Some(next_packet),
        );
        row["height"] = json!(packets[next_packet].header.height);
        if row["status"] == "ok" && row["returned_after_window"] == false {
            next_packet += 1;
        }
        submissions.push(row);
    }
    let tip = packets.last().unwrap().id().unwrap();
    let included = packets[0].id().unwrap();
    let transaction = hash(b"tx-id", &[&packets[0].transactions[0]]);
    let mut history_calls = Vec::new();
    // One actual independent-client replay interval for each successful
    // on-time History response. Failed network calls remain in history_calls.
    let mut independent_history_page_replay = Vec::new();
    let mut independent_final_confirmation_stage = None;
    let mut confirmation = None;
    let mut verification_errors = Vec::new();
    let replay_started = Instant::now();
    let replay_cpu = ThreadCpuStamp::start();
    let mut after = settings.genesis();
    let mut confirmation_ended_ns = None;
    while next_packet == packets.len() && Instant::now() < end && history_calls.len() < 16 {
        let row = client.call_before(
            "confirmation_honest_history",
            74,
            Request::History {
                tip: hex::encode(tip),
                after: hex::encode(after),
            },
            Some(end),
        );
        if row["status"] == "ok" && row["returned_after_window"] == false {
            let replay_started_ns = ns(epoch);
            let page_cpu = ThreadCpuStamp::start();
            let import_observer =
                ingress::HistoryImportObserver::new_with_kernel_cpu_observation_at(epoch);
            let (imported, replay_counter_window) = request_cost::observe_sync(epoch, || {
                serde_json::from_value::<ingress::Page>(row["response"]["value"].clone())
                    .map_err(|error| error.to_string())
                    .and_then(|page| {
                        ingress::receive_public_page_from_before_observed(
                            &mut verifier,
                            client.address,
                            page,
                            tip,
                            after,
                            ingress::now().unwrap(),
                            end,
                            Some(&import_observer),
                        )
                        .map_err(|error| error.to_string())
                    })
            });
            let replay_ended_ns = ns(epoch);
            // Capture the actual calling-thread CPU once. Wall intervals may
            // overlap other threads; these two totals must not be summed.
            let replay_thread_cpu_ns = cpu_elapsed(page_cpu);
            let runtime_attribution = import_observer.snapshot_with_runtime_attribution();
            independent_history_page_replay.push(json!({
                "history_call_index": history_calls.len(),
                "history_request_ended_ns": row["ended_ns"].clone(),
                "replay_started_ns": replay_started_ns,
                "replay_ended_ns": replay_ended_ns,
                "replay_wall_ns": replay_ended_ns - replay_started_ns,
                "replay_thread_cpu_ns": replay_thread_cpu_ns,
                "prior_after": hex::encode(after),
                "next_after": imported.as_ref().ok().map(hex::encode),
                "replay_accepted": imported.is_ok(),
                "replay_error": imported.as_ref().err(),
                "native_import_observation": runtime_attribution.native,
                "runtime_attribution": {
                    "schema": "pon-confirmation-replay-runtime-attribution-v1",
                    "shared_clock_binding": runtime_attribution.clock_binding,
                    "phase_sample_coverage": runtime_attribution.phase_sample_coverage,
                    "counter_window": replay_counter_window,
                    "exact_request_cpu_ns": null,
                    "qualification": false,
                },
                "clock_scope": "independent verifier caller thread; wall spans all waits, CPU only this thread",
            }));
            match imported {
                Ok(next) => {
                    after = next;
                    if after == tip {
                        let final_started_ns = ns(epoch);
                        let final_cpu = ThreadCpuStamp::start();
                        let observed =
                            verifier.confirmation(transaction, included, ingress::now().unwrap());
                        let final_ended_ns = ns(epoch);
                        independent_final_confirmation_stage = Some(json!({
                            "confirmation_started_ns": final_started_ns,
                            "confirmation_ended_ns": final_ended_ns,
                            "confirmation_wall_ns": final_ended_ns - final_started_ns,
                            "confirmation_thread_cpu_ns": cpu_elapsed(final_cpu),
                            "observation_returned": observed.is_ok(),
                            "clock_scope": "independent verifier caller thread; no consensus/host time claim",
                        }));
                        match observed {
                            Ok(observation) => {
                                confirmation = Some(observation);
                                confirmation_ended_ns = Some(ns(epoch));
                            }
                            Err(error) => verification_errors.push(error.to_string()),
                        }
                    }
                }
                Err(error) => verification_errors.push(error),
            }
        }
        history_calls.push(row);
        if confirmation.is_some() {
            break;
        }
    }
    let independent_replay_cpu_ns = cpu_elapsed(replay_cpu);
    let independent_replay_wall_ns = ns(replay_started);
    let completed_at_confirmation = completed.load(Ordering::Acquire);
    let client_confirmed_in_window = confirmation.as_ref().is_some_and(|observation| {
        observation.confirmed
            && !observation.finalized
            && !observation.execution_authority
            && observation.depth == Some(6)
    }) && Instant::now() < end;
    let attack_rows: Vec<_> = attacks
        .into_iter()
        .map(|worker| worker.join().unwrap())
        .collect();
    let (read_rows, reader_cpu_ns) = reads.join().unwrap();
    // Shutdown follows the original window. No post-attack replay, retry or drain
    // can turn an unconfirmed business request into a successful observation.
    let service_outcome = service.finish();
    if let Some(cost) = &mut phase_cost {
        cost.mark();
    }
    let captured = observer.snapshot();
    let receiver = Arc::try_unwrap(owner).ok().unwrap().into_inner().unwrap();
    let actual = receiver.read_active().unwrap();
    let checked = verifier.read_active().unwrap();
    // Active generations count local publication events; page replay can publish
    // seven complete blocks in one activation and need not share that counter.
    let full_state_equal = actual.0 == checked.0 && actual.2 == checked.2;
    let actual_root = trnm_mvcc_fee::pon_executor::root(&actual.2).unwrap();
    let receiver_matches_valid_honest_prefix = if actual.0 == initial.0 {
        actual.2 == initial.2
    } else {
        packets
            .iter()
            .any(|packet| packet.id().unwrap() == actual.0 && packet.header.state == actual_root)
    };
    let call_rows: Vec<_> = attack_rows
        .iter()
        .flat_map(|worker| worker["calls"].as_array().unwrap())
        .collect();
    let overlapping_false_calls = confirmation_ended_ns.map_or(0, |ended| {
        call_rows
            .iter()
            .filter(|row| {
                row["started_ns"]
                    .as_u64()
                    .is_some_and(|started| started < ended)
                    && row["ended_ns"]
                        .as_u64()
                        .is_some_and(|finished| finished > business_started_ns)
            })
            .count()
    });
    let no_attack_accepted = call_rows.iter().all(|row| row["status"] != "ok");
    let attacker_workers_cpu_ns = attack_rows.iter().try_fold(0u64, |sum, worker| {
        sum.checked_add(worker["calling_thread_cpu_ns"].as_u64()?)
    });
    let read_successes = read_rows
        .iter()
        .filter(|row| {
            row["status"] == "ok"
                && row["returned_after_deadline"] == false
                && row["returned_after_window"] == false
        })
        .count();
    let mut prior_success = 0;
    let mut maximum_honest_head_gap_ns = 0;
    for row in &read_rows {
        if row["status"] == "ok" && row["returned_after_window"] == false {
            let ended = row["ended_ns"].as_u64().unwrap();
            maximum_honest_head_gap_ns = maximum_honest_head_gap_ns.max(ended - prior_success);
            prior_success = ended;
        }
    }
    maximum_honest_head_gap_ns = maximum_honest_head_gap_ns
        .max(PRESSURE_MS * 1_000_000 - prior_success.min(PRESSURE_MS * 1_000_000));
    let m = &service_outcome["metrics"];
    let accounting_closed = m["mutation_cpu_charged_ns"]
        .as_u64()
        .zip(
            m["mutation_full_work_cpu_ns"]
                .as_u64()
                .zip(m["mutation_dispatch_excluding_work_cpu_ns"].as_u64()),
        )
        .is_some_and(|(all, (work, rest))| work.checked_add(rest) == Some(all))
        && m["work_started"] == m["work_finished"]
        && m["mutation_cpu_clock_failures"] == 0;
    let observations_complete = captured.coverage_complete();
    let invariant_target_met = no_attack_accepted
        && observations_complete
        && accounting_closed
        && service_outcome["error"].is_null()
        && receiver_matches_valid_honest_prefix;
    let overlap_demonstrated = !pressured
        || (completed_before_business > 0
            && overlapping_false_calls > 0
            && completed_at_confirmation > completed_before_business);
    let finite_business_target_met =
        client_confirmed_in_window && overlap_demonstrated && verification_errors.is_empty();
    let mut report = json!({"mode": if pressured { "from-zero-pressure" } else { "attack-free-baseline" },
        "target": hex::encode(target), "task": hex::encode(packets[0].header.work_task),
        "initial_tip": hex::encode(initial.0),
        "initial_state_root": hex::encode(trnm_mvcc_fee::pon_executor::root(&initial.2).unwrap()),
        "requested_window_ns": PRESSURE_MS * 1_000_000, "workers": workers,
        "initial_meter": initial_meter, "final_meter": domain.observe().unwrap(),
        "attacks": attack_rows, "completed_false_calls_before_business": completed_before_business,
        "attacker_workers_cpu_ns": attacker_workers_cpu_ns,
        "attacker_workers_cpu_scope": "disjoint joined client threads; includes every failed negotiation, resource-ticket search, encoding and output record; excludes receiver and separately recorded from-zero setup",
        "completed_false_calls_at_confirmation": completed_at_confirmation,
        "overlapping_false_calls": overlapping_false_calls, "overlap_demonstrated": overlap_demonstrated});
    report.as_object_mut().unwrap().extend(json!({
        "honest_submissions": submissions, "honest_history": history_calls,
        "business_started_ns": business_started_ns, "confirmation_ended_ns": confirmation_ended_ns,
        "client_confirmation_latency_ns": confirmation_ended_ns.map(|ended| ended - business_started_ns),
        "independent_client_confirmation": confirmation, "client_confirmed_transactions": usize::from(client_confirmed_in_window),
        "client_confirmed_before_original_window_end": client_confirmed_in_window,
        "independent_replay_and_confirmation_cpu_ns": independent_replay_cpu_ns,
        "independent_replay_and_confirmation_wall_ns": independent_replay_wall_ns,
        "independent_history_page_replay": independent_history_page_replay,
        "independent_final_confirmation_stage": independent_final_confirmation_stage,
        "verification_errors": verification_errors, "honest_heads": read_rows,
        "honest_head_successes_in_window": read_successes, "maximum_honest_head_gap_ns": maximum_honest_head_gap_ns,
        "reader_cpu_ns": reader_cpu_ns, "service": service_outcome, "observations": captured,
        "no_attack_accepted": no_attack_accepted, "accounting_closed": accounting_closed,
        "full_native_state_equal": full_state_equal, "invariant_target_met": invariant_target_met,
        "receiver_matches_valid_honest_prefix": receiver_matches_valid_honest_prefix,
        "finite_business_target_met": finite_business_target_met,
        "scope": "one host, same operator; separate native verifying client; six depth/work confirmations during unchanged four-second traffic window; no post-pressure drain credit",
        "public_network_ready": false, "independent_operator_accepted": false,
        "work_profile_qualified": false, "resource_fairness_qualified": false, "production_activation": false})
        .as_object().unwrap().clone());
    // Convert the retained original traffic epoch after the run. No new clock
    // origin, deadline, retry or confirmation drain is introduced. The peer's
    // Hello digest is only a claimed request identity until actual body checks;
    // unknown/pre-Hello or unretained connections must remain in the denominator.
    let traffic_epoch_in_observer_ns = observer.timestamp_ns(epoch);
    let first_business_body = serde_json::to_vec(&Request::Submit {
        packet: hex::encode(packets[0].encode().unwrap()),
    })
    .unwrap();
    report["business_receive_clock"] = json!({
        "schema": "public-v3-business-receive-clock-v1",
        "clock_scope": "same-process-monotonic-observer",
        "traffic_epoch_in_observer_ns": traffic_epoch_in_observer_ns,
        "first_business_packet_body_digest": hex::encode(hash(b"public-request-body-v3", &[&first_business_body])),
        "independent_confirmation_in_observer_ns": traffic_epoch_in_observer_ns
            .zip(confirmation_ended_ns).and_then(|(offset, ended)| offset.checked_add(ended)),
        "request_binding_stage": "hello-claimed-body-digest",
        "has_control_authority": false,
    });
    if let Some(cost) = phase_cost {
        report["phase_process_cost"] = cost.finish(path);
    }
    report
}

#[path = "public_v3_from_zero/phase_cost.rs"]
mod phase_cost;
#[path = "public_v3_from_zero/request_cost.rs"]
mod request_cost;

#[path = "public_v3_from_zero/fresh_challenge.rs"]
mod fresh_challenge;

#[path = "public_v3_from_zero/sp27_receiver_controls.rs"]
mod sp27_receiver_controls;

#[path = "public_v3_from_zero/sp27_receiver_strata.rs"]
mod sp27_receiver_strata;

#[path = "public_v3_from_zero/sp27_receiver_campaign.rs"]
mod sp27_receiver_campaign;

#[test]
fn from_zero_signed_business_reports_confirmation_in_original_pressure_window_against_same_packet_baseline(
) {
    let temporary = tempfile::tempdir().unwrap();
    let output = std::env::var_os("TRNM_PUBLIC_V3_CONFIRMATION_DIR")
        .map(std::path::PathBuf::from)
        .or_else(|| {
            std::env::var_os("TRNM_CI_RECEIPT_DIR")
                .map(|root| std::path::PathBuf::from(root).join("public-v3-confirmation-pressure"))
        });
    let path = output.unwrap_or_else(|| temporary.path().join("confirmation-pressure"));
    fs::create_dir(&path).unwrap();
    let settings = Settings::development(Some(1_750_000_000)).unwrap();
    let mut producer = Node::open(&path.join("producer"), settings.clone(), 1).unwrap();
    let target = producer.expected_target(settings.genesis()).unwrap();
    let (a, b) = maintenance();
    let task = pon_work::task_id(&a, &b).unwrap();
    // False proof acquisition precedes all honest production and never consumes
    // an honest trace, product, prepared object or verifier result.
    let construction_cpu = ThreadCpuStamp::start();
    let construction_started = Instant::now();
    let searches: Vec<_> = (0..16)
        .map(|i| {
            search_from_zero(
                genesis_header(&settings, target, 100_000 + i, task),
                &a,
                &b,
                SEARCH_BUDGET,
            )
        })
        .collect();
    let attacker_construction_cpu_ns = cpu_elapsed(construction_cpu);
    let attacker_construction_wall_ns = ns(construction_started);
    let false_wires = Arc::new(
        searches
            .iter()
            .map(|search| search.observation["packet"].as_str().map(str::to_owned))
            .collect::<Vec<_>>(),
    );
    let construction = searches
        .iter()
        .map(|search| search.observation.clone())
        .collect::<Vec<_>>();
    let tx = confirmation_transfer(
        &settings,
        producer.next_nonce(development_public(0).unwrap()).unwrap(),
    );
    let honest_started = Instant::now();
    let honest_process_cpu_started = process_cpu_ns();
    let mut packets = Vec::new();
    for height in 1..=7 {
        let packet = producer
            .mine(
                if height == 1 {
                    vec![tx.clone()]
                } else {
                    vec![]
                },
                settings.genesis_time() + height * 10,
                ingress::now().unwrap(),
            )
            .unwrap();
        assert_eq!(packet.header.target, target);
        assert_eq!(packet.header.work_task, task);
        packets.push(packet);
    }
    let honest_chain_acquisition_wall_ns = ns(honest_started);
    let honest_chain_process_cpu_ns = honest_process_cpu_started
        .zip(process_cpu_ns())
        .and_then(|(start, end)| end.checked_sub(start));
    let baseline = signed_confirmation_phase(
        &path.join("baseline"),
        &settings,
        &packets,
        false_wires.clone(),
        false,
    );
    let pressure = signed_confirmation_phase(
        &path.join("pressure"),
        &settings,
        &packets,
        false_wires,
        true,
    );
    let passed = baseline["invariant_target_met"] == true
        && baseline["finite_business_target_met"] == true
        && pressure["invariant_target_met"] == true
        && pressure["finite_business_target_met"] == true;
    let invariants_passed =
        baseline["invariant_target_met"] == true && pressure["invariant_target_met"] == true;
    let report = json!({"schema": "public-v3-signed-confirmation-pressure-v1",
        "network": hex::encode(settings.network()), "parameters": hex::encode(settings.parameters()),
        "genesis": hex::encode(settings.genesis()), "target": hex::encode(target), "task": hex::encode(task),
        "policy_id": hex::encode(policy().id()), "same_packet_sequence_in_both_runs": true,
        "signed_honest_packets": packets.iter().map(|packet| hex::encode(packet.encode().unwrap())).collect::<Vec<_>>(),
        "from_zero_construction": construction, "attacker_construction_cpu_ns": attacker_construction_cpu_ns,
        "attacker_construction_wall_ns": attacker_construction_wall_ns,
        "honest_chain_acquisition_wall_ns": honest_chain_acquisition_wall_ns,
        "honest_chain_process_cpu_ns": honest_chain_process_cpu_ns,
        "honest_chain_process_cpu_scope": "all threads of this test process during seven-block mining and durable acquisition, before service/traffic start; includes search/setup/execution/storage, not pure W1 cost or exclusive actor attribution",
        "honest_chain_aggregate_cpu_ns": null, "strongest_honest_producer_used": false,
        "phases": [baseline, pressure], "finite_target_met": passed, "invariant_target_met": invariants_passed,
        "test_success_scope": "native protocol/accounting invariants; finite business target is a separately retained actual outcome and cannot be inferred from cargo exit zero",
        "scope": "same-source, task, target and signed business; attack-free versus independently driven loopback attack clients; shared controller, not independent operators or a saturated WAN benchmark",
        "public_network_ready": false, "work_profile_qualified": false, "production_activation": false});
    fs::write(
        path.join("report.json"),
        serde_json::to_vec_pretty(&report).unwrap(),
    )
    .unwrap();
    println!(
        "{}",
        json!({"schema": report["schema"], "finite_target_met": passed, "report_path": path.join("report.json")})
    );
    assert!(
        invariants_passed,
        "retain signed-confirmation report; native safety/accounting failed; finite service outcomes are recorded separately"
    );
}
