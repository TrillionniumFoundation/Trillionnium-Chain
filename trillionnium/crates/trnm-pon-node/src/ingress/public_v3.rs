//! Public development intake: resource tickets confer no ledger/source authority.
//! Explicit development profile. No guest identity/replay row is persisted.
//! Pool writes are exact signed transaction facts, under the existing shared Node owner.
//! V2 retains separate signed domains; both select the current derived-index resource bound.
//! Work and bounded M06 transaction boundaries check cancellation; deep State/root/history/SQLite are not preempted.
use super::{
    digest, elapsed_ns, ensure, hash, lock_owner, DevelopmentIdentity, Node, Result, Settings,
    WorkCheckedPacket,
};
#[cfg(test)]
mod input_decode_tests;
mod intake;
#[cfg(test)]
mod output_reservation_tests;
mod pq_identity;
use intake::{CallerMutationPermit, ConnectionLease, ListenerIntake};
pub use pq_identity::{call_public_history_pq_v4, PqPublicIdentity, PQ_HISTORY_PROFILE};
use pq_identity::{Caller, ServerPin, SigningIdentity};
mod canonical_packet;
mod growth;
mod history_response;
pub(super) mod request_observation;
#[cfg(test)]
mod response_signing_tests;
pub mod scalar_cpu;
mod work_arithmetic;
mod work_rejection;
use canonical_packet::{CanonicalPacketText, DecodedTaskBody, SubmitPacketText};
use growth::ClientProfile;
pub use growth::{call_public_protected_growth_v1, GROWTH_PROFILE};
pub use request_observation::{
    ApplicationFrameBytes, ApplicationFramePhase, PublicCpuSettlementObservation,
    PublicRequestObservation, PublicRequestObservationSnapshot, PublicRequestObserver, SubmitPhase,
    SubmitPhaseObservation, MAX_REQUEST_OBSERVATION_RECORDS,
};
use request_observation::{ConnectionObservation, ReactorIoStamp, TaskObservation, ThreadCpuStamp};
#[cfg(test)]
use scalar_cpu::ScopedWorkerInterval;
use scalar_cpu::{
    LiveRequestCpu, PaidMutationCpuBudget, ScopedWorkerCpu, MUTATION_CPU_BURST_NS,
    MUTATION_CPU_REFILL_NS_PER_SECOND, MUTATION_CPU_START_RESERVE_NS, MUTATION_CPU_WORKERS,
};
pub use scalar_cpu::{
    ServiceCompletionWorkObservation, ServiceMutationCpuCheckpoint, ServiceMutationCpuDomain,
    ServiceMutationCpuOperation, ServiceMutationCpuSettlement,
};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    cell::{Cell, RefCell},
    collections::BTreeMap,
    io::{Read, Write},
    net::{SocketAddr, TcpListener, TcpStream},
    sync::{
        atomic::{AtomicBool, AtomicU64, Ordering},
        mpsc::{self, RecvTimeoutError, TryRecvError, TrySendError},
        Arc, Mutex, OnceLock,
    },
    thread,
    time::{Duration, Instant},
};
use trnm_crypto_primitives::verify_hex_strict;
use trnm_mvcc_fee::pon_executor::{ExecutionControl, ExecutionWorkerAccounting};
use trnm_protocol::pon_wire::Hash;
pub use work_arithmetic::{
    call_public_protected_v3_with_arithmetic_facts, PublicArithmeticFactObservation,
    PublicArithmeticWorkObservation,
};
pub use work_rejection::{PublicRejectionFactObservation, PublicRejectionWorkObservation};

/// Fresh signed/wire successor. V2 remains a separate unchanged byte contract.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(tag = "op", rename_all = "snake_case", deny_unknown_fields)]
pub enum Request {
    Submit {
        packet: String,
    },
    Head,
    History {
        tip: String,
        after: String,
    },
    PoolSubmitBundle {
        pool_context: String,
        transactions: Vec<String>,
    },
    PoolStatus,
    GrowthSubmitV1 {
        packet: String,
    },
    GrowthPacketStatusV1 {
        packet: String,
    },
    GrowthHeadV1,
}
pub const PROFILE: &str = "public-protected-development-v3";
const HELLO_BYTES: usize = 108;
const SOLUTION_BYTES: usize = 108;
const MAX_PACKET: usize = 1_048_576;
const MAX_BODY: usize = 2 * MAX_PACKET + 64;
const MAX_READ_BODY: usize = 512;
const MIN_POOL_RAW: usize = 159;
const MAX_POOL_RAW: usize = 2048;
const MAX_POOL_MEMBERS: usize = 16;
const MAX_POOL_BUNDLE_BYTES: usize = MAX_POOL_RAW * MAX_POOL_MEMBERS;
const MAX_POOL_BODY: usize = MAX_POOL_BUNDLE_BYTES * 2 + 512;
const MAX_SERVICE_SECONDS: u64 = 72 * 3600;
const MAX_RESPONSE: usize = 2 * MAX_PACKET + 4096;
const MAX_CONNECTIONS: usize = 64;
// Each active V3 listener starts three worker threads and bounded proof/read
// channels; cap aggregate count per already-pinned Node service domain.
const MAX_LISTENERS_PER_CPU_DOMAIN: usize = 4;
const MAX_PAID_BODY_BYTES: usize = 8 * 1024 * 1024;
// Reservations partition the existing totals; they add no socket/worker/queue.
const READ_BODY_RESERVE: usize = 128 * 1024;
const CONTROL_OUTPUT_RESERVE: usize = 512 * 1024;
// A refusal may borrow only this slice of the existing control reserve. It is
// still charged to the one output pool, leaving 448 KiB for control responses.
const REFUSAL_OUTPUT_HEADROOM: usize = 64 * 1024;
const CLASSICAL_REFUSAL_FRAME: usize = 2 * 1024;
const PQ_REFUSAL_FRAME: usize = 8 * 1024;
const MAX_MUTATING_GRANTS: usize = 8;
const MAX_READ_GRANTS: usize = 8;
const MAX_SPENT: usize = 1024;
const MAX_HISTORY_STEPS: u64 = 1024;
const PREFIX_MS: u64 = 2000;
const CHALLENGE_MS: u64 = 2000;
const BODY_MS: u64 = 5000;
const OVERALL_MS: u64 = 30000;
const MAX_OUTPUT_BYTES: usize = 32 * 1024 * 1024;
const OUTPUT_MS: u64 = 5000;
const WORK_MS: u64 = 10_000;
const CHALLENGES_PER_SECOND: u64 = 128;
const CHALLENGE_BURST: u64 = 32;
const READ_CHALLENGE_RESERVE: u64 = 8;
const IO_QUANTUM: usize = 64 * 1024;
#[derive(Default)]
struct MutationCpuMeasurement {
    full_work_ns: Cell<Option<u64>>,
    body_decode_ns: Cell<Option<u64>>,
    response_ns: Cell<Option<u64>>,
    unavailable: Cell<bool>,
    workers: ScopedWorkerCpu,
    continuous_scope: RefCell<Option<crate::store::PublicContinuousScope>>,
}
impl MutationCpuMeasurement {
    fn for_permit(permit: Option<&PaidMutationCpuPermit>) -> Self {
        Self {
            workers: ScopedWorkerCpu {
                budget: permit.map(|permit| permit.budget.clone()),
                live: permit.map(|permit| permit.live.clone()),
                ..ScopedWorkerCpu::default()
            },
            ..Self::default()
        }
    }

    fn record_phase(&self, phase: &Cell<Option<u64>>, cpu: Option<u64>) {
        phase.set(cpu);
        if cpu.is_none() {
            self.unavailable.set(true);
            self.workers.unknown();
        }
    }
}
struct PaidMutationCpuPermit {
    budget: Arc<Mutex<PaidMutationCpuBudget>>,
    stamp: Option<ThreadCpuStamp>,
    live: Arc<LiveRequestCpu>,
    settled: bool,
}
impl PaidMutationCpuPermit {
    /// Keep this task's position in the existing mutation queue while waiting
    /// for the original shared epoch to refill. The caller holds only the
    /// dequeue-order lock, never the Node, CPU account, socket reactor or read
    /// queue. No new queue, reservation, caller preference or deadline is made.
    fn acquire_before(
        server: &PublicServer,
        metrics: &Mutex<PublicMetrics>,
        deadline: Instant,
        stop: &AtomicBool,
        cancelled: &AtomicBool,
    ) -> Result<Self> {
        loop {
            task_alive(deadline, stop, cancelled)?;
            let now = Instant::now();
            let mut budget = server
                .mutation_cpu
                .lock()
                .map_err(|_| "PUBLIC_MUTATION_CPU_UNAVAILABLE")?;
            budget.refill(now);
            let shortage = i128::from(MUTATION_CPU_START_RESERVE_NS)
                .saturating_sub(budget.credit_ns)
                .max(0);
            let remaining = deadline.saturating_duration_since(now).as_nanos();
            let possible_refill = remaining
                .saturating_mul(u128::from(MUTATION_CPU_REFILL_NS_PER_SECOND))
                / 1_000_000_000;
            let retry = !budget.unavailable
                && (budget.completion_pending()
                    || budget.in_flight >= MUTATION_CPU_WORKERS || shortage > 0)
                // With no live reservation to return, an impossible refill
                // should retain the original immediate budget refusal.
                && (budget.in_flight > 0 || shortage as u128 <= possible_refill);
            if retry {
                drop(budget);
                thread::sleep(
                    Duration::from_millis(1).min(deadline.saturating_duration_since(now)),
                );
                continue;
            }

            // Linearize readiness and ownership of the just-refilled start
            // reserve under one shared-account lock. Otherwise another active
            // mutation worker can consume that credit after this FIFO task
            // decides it is ready but before Self::acquire locks the account.
            // The lock is released before any native verification/dispatch.
            task_alive(deadline, stop, cancelled)?;
            let stamp = ThreadCpuStamp::start();
            #[cfg(test)]
            let stamp = if server.fail_next_cpu_start.swap(false, Ordering::AcqRel) {
                None
            } else {
                stamp
            };
            if stamp.is_none() {
                budget.unavailable = true;
            }
            let result = budget.reserve(now);
            drop(budget);
            if let Ok(mut m) = metrics.lock() {
                if result.is_err() {
                    m.mutation_cpu_refusals += 1;
                    m.mutation_cpu_clock_failures += u64::from(stamp.is_none());
                } else {
                    m.mutation_cpu_reservations += 1;
                }
            }
            result?;
            let owner = stamp
                .as_ref()
                .ok_or("PUBLIC_MUTATION_CPU_UNAVAILABLE")?
                .clone();
            return Ok(Self {
                budget: server.mutation_cpu.clone(),
                stamp,
                live: Arc::new(LiveRequestCpu::new(server.mutation_cpu.clone(), owner)),
                settled: false,
            });
        }
    }

    #[cfg(test)]
    fn acquire(server: &PublicServer, metrics: &Mutex<PublicMetrics>) -> Result<Self> {
        let stamp = ThreadCpuStamp::start();
        #[cfg(test)]
        let stamp = if server.fail_next_cpu_start.swap(false, Ordering::AcqRel) {
            None
        } else {
            stamp
        };
        let mut budget = server
            .mutation_cpu
            .lock()
            .map_err(|_| "PUBLIC_MUTATION_CPU_UNAVAILABLE")?;
        if stamp.is_none() {
            budget.unavailable = true;
        }
        let result = budget.reserve(Instant::now());
        drop(budget);
        if let Ok(mut m) = metrics.lock() {
            if result.is_err() {
                m.mutation_cpu_refusals += 1;
                m.mutation_cpu_clock_failures += u64::from(stamp.is_none());
            } else {
                m.mutation_cpu_reservations += 1;
            }
        }
        result?;
        // reserve refused a missing start clock, so this is a real owner stamp.
        let owner = stamp
            .as_ref()
            .ok_or("PUBLIC_MUTATION_CPU_UNAVAILABLE")?
            .clone();
        Ok(Self {
            budget: server.mutation_cpu.clone(),
            stamp,
            live: Arc::new(LiveRequestCpu::new(server.mutation_cpu.clone(), owner)),
            settled: false,
        })
    }
    #[cfg(test)]
    fn finish(
        self,
        measurement: &MutationCpuMeasurement,
        server: &PublicServer,
        metrics: &Mutex<PublicMetrics>,
    ) -> Option<u64> {
        self.finish_observed(measurement, server, metrics, None)
    }
    // Settlement cannot replace an already completed native outcome or ACK.
    // Observe the original finalization exactly once, including the original
    // durable journal write. Neither the phase nor its facts grants CPU credit.
    fn finish_observed(
        mut self,
        measurement: &MutationCpuMeasurement,
        server: &PublicServer,
        metrics: &Mutex<PublicMetrics>,
        observation: Option<&TaskObservation>,
    ) -> Option<u64> {
        let phase = observation.map(|record| record.phase(SubmitPhase::CpuSettle));
        #[cfg(test)]
        if server
            .fail_next_live_cpu_finish
            .swap(false, Ordering::AcqRel)
        {
            self.live.fail_next_sample.store(true, Ordering::Release);
        }
        self.live.finish_thread();
        let already_charged = self.live.complete();
        let outer = self.stamp.take().and_then(ThreadCpuStamp::finish);
        #[cfg(test)]
        let outer = if server.fail_next_cpu_finish.swap(false, Ordering::AcqRel) {
            None
        } else {
            outer
        };
        #[cfg(not(test))]
        let _ = server;
        let work = measurement.full_work_ns.get().unwrap_or(0);
        let children = measurement.workers.complete();
        let remainder = outer
            .and_then(|n| n.checked_sub(work))
            .zip(children)
            .and_then(|(owner_nonwork, workers)| owner_nonwork.checked_add(workers));
        let charged = if measurement.unavailable.get() || remainder.is_none() {
            None
        } else {
            outer
                .zip(children)
                .and_then(|(owner, workers)| owner.checked_add(workers))
        };
        let residual = charged
            .zip(already_charged)
            .and_then(|(total, paid)| total.checked_sub(paid));
        let live_refused = self.live.was_refused();
        self.live.release_completion();
        let budget_settled = if let Ok(mut budget) = self.budget.lock() {
            budget.settle_observed(Instant::now(), residual, charged, already_charged)
        } else {
            false
        };
        self.settled = true;
        if let Ok(mut m) = metrics.lock() {
            m.mutation_cpu_clock_failures += u64::from(residual.is_none() || !budget_settled);
            m.mutation_cpu_refusals += u64::from(live_refused);
            if let (Some(total), Some(dispatch)) = (residual.and(charged), remainder) {
                m.mutation_cpu_charged_ns = m.mutation_cpu_charged_ns.saturating_add(total);
                m.mutation_full_work_cpu_ns = m.mutation_full_work_cpu_ns.saturating_add(work);
                m.mutation_dispatch_excluding_work_cpu_ns = m
                    .mutation_dispatch_excluding_work_cpu_ns
                    .saturating_add(dispatch);
                // These are nested subphases of the same outer owner sample,
                // never additional debits or substitutes for actual CPU.
                m.mutation_body_decode_cpu_ns = m
                    .mutation_body_decode_cpu_ns
                    .saturating_add(measurement.body_decode_ns.get().unwrap_or(0));
                m.mutation_response_cpu_ns = m
                    .mutation_response_cpu_ns
                    .saturating_add(measurement.response_ns.get().unwrap_or(0));
            }
        }
        let journal_persisted =
            if let Some(scope) = measurement.continuous_scope.borrow_mut().take() {
                let actual = ServiceMutationCpuSettlement {
                    schema: "service-owner-scoped-thread-cpu-settlement-v1",
                    owner_cpu_ns: outer,
                    scoped_worker_cpu_ns: children,
                    total_cpu_ns: charged,
                    live_paid_cpu_ns: already_charged,
                    residual_cpu_ns: residual,
                    spawned_workers: measurement.workers.spawned.load(Ordering::Acquire),
                    started_workers: measurement.workers.started.load(Ordering::Acquire),
                    finished_workers: measurement.workers.finished.load(Ordering::Acquire),
                    known_workers: measurement.workers.known.load(Ordering::Acquire),
                    live_refused,
                    accounting_unavailable: residual.is_none() || !budget_settled,
                };
                // Journal failure latches future mutation. Native outcome/ACK remain factual.
                Some(scope.finish(&actual))
            } else {
                None
            };
        if let (Some(record), Some(phase)) = (observation, phase) {
            let actual = PublicCpuSettlementObservation::capture(
                outer,
                children,
                charged,
                already_charged,
                residual,
                budget_settled,
                journal_persisted,
            );
            // This bool is the observed settlement result, not the earlier
            // native result. A known owner clock alone does not establish it.
            // No typed Err is invented from the journal's boolean return.
            phase.finish(actual.succeeded());
            record.settlement_finished(actual);
        }
        // The existing dispatch observer measures only its own actual thread.
        outer
    }
}
impl Drop for PaidMutationCpuPermit {
    fn drop(&mut self) {
        if !self.settled {
            self.live.finish_thread();
            self.live.release_completion();
            if let Ok(mut budget) = self.budget.lock() {
                budget.settle(Instant::now(), None);
            }
        }
    }
}

// Only immutable wire framing and code constants are cached. Each call appends
// all six original suffix parts to its own unfinalized SHA-256 state.
const PUBLIC_RESOURCE_CONTRACT: &[u8] = b"resource-revision-r20-authenticated-caller-grants-v1/authenticated-caller-mutation-grants2-per-shared-intake-epoch/original-global8-read8-lane-body-reservations-unchanged/caller-rows-only-after-valid-solution-signature-and-spent-reservation/shared-arc-lane-lease-until-last-connection-or-task-owner-release/immediate-caller-capacity-refusal-no-pending-head-block/failed-global-or-body-reserve-no-caller-row/fixed-caller-map64-no-live-eviction-or-guest-persistence/no-new-deadline-worker-credit-or-identity-authority/no-anonymous-or-Sybil-fairness/output-refusal-reserved-original-pool-before-encoding/fallback-frame-classical2048-pq8192-factor4/refusal-headroom65536-within-original-control524288/control-floor458752/no-output-reserve-no-signature-no-bytes/local-capacity-no-native-dispatch/reorg-lifecycle-v1-reserve25ms-same-original-account-before-intent/cancel-only-unpublished-staging-two-metadata-updates-no-active-state-audit-nonce-write/zero-busy-wait-sql-authorizer-and20000-vdbe-ops/cleanup-paid-original-scope-no-new-deadline/continuous-four-ceilings-headroom/same-live-operation-mining-continuous/no-resume-unpermitted-target/reclaim-unused-staging-only-next-original-native-intent/max-one-inactive-copy/shared64-unpaid-input-idle250ms-pressure-cancel-no-slot-refund/hello-and-incomplete-solution-only/server-owed-and-paid-protected/no-deadline-renewal/connection-local-ready-fifo-challenge-and-grant-split-read-mutation/pending64-no-extra-queue-or-worker/hello-wait-original-accept2s/paid-grant-wait-original-cookie-expiry-no-renewal/spent-reserve-once/lane-and-body-together-rollback-on-full/bounded-paid-enqueue-fifo-by-connection-with-unchanged-absolute-work-and-total-deadlines/hello108/solution108/conn64/paid-raw-json-canonical8MiB-factor3/read-body-reserve131072/output-conservative32MiB/control-output-reserve524288/grants-mutation8-read8-held-until-connection-and-task-release/queueproof2-read2/workers2-read1/spent1024-no-live-eviction/packet1048576/body2097216/read512/response2101248/history1/error2KiB/hello2s/challenge2s/solution-policy/body5s/work10s/output5s/overall30s/quantum64KiB/derived-jump-v1-levels63-sql1024-local-integrity-only/challenge128-burst32-read-reserve8-exact-nanosecond-fraction-full-bucket-discards-surplus/await-write-half-close-cancels-request-operation-stage-fences/ops1-block-2-head-3-history-4-poolbundle-5-poolsnapshot/poolraw159..2048-members1..16-sum32768-body66048-contextpin64hex/scalarstatus16KiB-no-reconcile-cachegc4scalars-localdiagnostic/no-guest-policy-prune-reset/shared-node-miner-operatorenabled/service72h-m05-cooperative-noise-row-tile-final-m06-envelope-prepare-canonical-apply-precommit-deadline-cancel-deep-state-root-history-sqlite-nonpreemptive/no-durable-guest-rows/global-paid-mutation-thread-cpu-bucket-reserve-before-paid-body-digest-and-canonical-decode-through-signed-response-charge-outer-plus-all-scoped-worker-thread-intervals-once-work-body-response-nested-no-double-debit/scoped-start-end-same-thread-all-started-joined-exact-counts-panic-cancel-partial-spawn/unknown-scoped-clock-disables-future-mutations/sequential-pool-preview-no-scoped-workers/read-not-charged/clock-unavailable-disables-future-mutations/native-success-preserved/two-inflight-m05-m06-boundary-cooperative-deep-stages-nonpreemptive-debt-no-caller-reset/available-plus-outstanding-start-reserves-ceiling/live-same-thread-owner-and-scoped-progress-increments/global-immediate-debit/original-full-outer-plus-children-minus-paid-residual-once/unverified-sticky-request-budget-cancel/full-native-W1-parent-task-M06-State-receipts-completion-priority-within-original-shared-bucket/held-detached-growth-History-original-owner-only-completion-token/precommit-only-no-added-W1-State-or-M06-replay/current-epoch-clock-BEGIN-IMMEDIATE-commit-fences-unchanged/no-new-probe-starts-until-verified-request-settles/existing-probes-own-original-start-quantum-only/verified-owner-scoped-checkpoints-await-original-refill-original-absolute-task-deadline-stop-cancel/no-added-credit-or-worker-or-identity-preference/complete-work-key-domain-public-v3-complete-work-identity-v1-canonical-whole-packet-sha256/fixed4096-digests131072bytes-per-shared-live-cpu-owner-epoch/atomic-claim-and-promotion-paid-hash-max4096-exact-probes/monotone-no-ttl-no-eviction-unknown-cancel-failure-success-retain/listener-clones-share-epoch/process-restart-clears-keys-original-zero-credit-no-permanent-once/repeat-or-capacity-full-only-denies-extra-priority-ordinary-paid-validation-and-recovery-continue/no-general-distinct-valid-native-work-fairness/existing-packet-no-promotion-cooperative-history-each-row-reorg-steps-delta-rows-precommit/exact-stored-pending-intent-target-can-resume-original-time-owner-state-checks/committed-partial-staging-termination-by-original-reserved-owner-no-active-state-rewrite/unknown-live-clock-denies-future/deep-root-and-sql-no-preemption/native-durable-outcome-preserved/controlled-pool-full-prefix-cancel-propagation-reconcile-relation-only-blocking/precommit-only-fences";

fn hash_public_policy(dynamic_parts: [&[u8]; 6]) -> Hash {
    static PREFIX: OnceLock<Sha256> = OnceLock::new();
    let mut digest = PREFIX
        .get_or_init(|| {
            let tag = b"public-protected-profile-v3";
            let mut prefix = Sha256::new();
            prefix.update(b"TRNM-PON1\0");
            prefix.update((tag.len() as u16).to_le_bytes());
            prefix.update(tag);
            for part in [PROFILE.as_bytes(), PUBLIC_RESOURCE_CONTRACT] {
                prefix.update((part.len() as u32).to_le_bytes());
                prefix.update(part);
            }
            prefix
        })
        .clone();
    for part in dynamic_parts {
        digest.update((part.len() as u32).to_le_bytes());
        digest.update(part);
    }
    digest.finalize().into()
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PublicPolicy {
    pub bits: u8,
    pub lifetime_ms: u64,
}
impl PublicPolicy {
    pub fn new(bits: u8, lifetime: Duration) -> Result<Self> {
        let lifetime_ms = u64::try_from(lifetime.as_millis()).map_err(|_| "PUBLIC_POLICY")?;
        ensure(
            (8..=20).contains(&bits) && (100..=2000).contains(&lifetime_ms),
            "PUBLIC_POLICY",
        )?;
        Ok(Self { bits, lifetime_ms })
    }
    pub fn development() -> Self {
        Self {
            bits: 16,
            lifetime_ms: 2000,
        }
    }
    pub fn id(self) -> Hash {
        hash_public_policy([
            &[self.bits],
            &self.lifetime_ms.to_le_bytes(),
            &MUTATION_CPU_BURST_NS.to_le_bytes(),
            &MUTATION_CPU_REFILL_NS_PER_SECOND.to_le_bytes(),
            &MUTATION_CPU_START_RESERVE_NS.to_le_bytes(),
            &(MUTATION_CPU_WORKERS as u32).to_le_bytes(),
        ])
    }
}
#[derive(Default, Clone, Debug, Serialize)]
pub struct PublicMetrics {
    pub mutation_cpu_reservations: u64,
    pub mutation_cpu_refusals: u64,
    pub mutation_cpu_clock_failures: u64,
    pub mutation_cpu_charged_ns: u64,
    pub mutation_full_work_cpu_ns: u64,
    // Includes body decoding and response construction within the owner sample.
    // The two named subphase counters below are nested, not additional CPU.
    pub mutation_dispatch_excluding_work_cpu_ns: u64,
    pub mutation_body_decode_cpu_ns: u64,
    pub mutation_response_cpu_ns: u64,
    pub mutation_cpu_in_flight_after_shutdown: usize,
    pub mutation_cpu_credit_ns_after_shutdown: u64,
    pub mutation_cpu_debt_ns_after_shutdown: u64,
    pub mutation_cpu_unavailable_after_shutdown: bool,
    pub accepted_connections: u64,
    pub capacity_refusals: u64,
    // Request is counted at the pressured listener; actual close at the owner.
    pub unpaid_pressure_cancel_requests: u64,
    pub unpaid_pressure_connections_closed: u64,
    pub preface_refusals: u64,
    pub challenge_budget_refusals: u64,
    pub pending_challenge_entered: u64,
    pub pending_challenge_granted: u64,
    pub pending_challenge_closed: u64,
    pub pending_challenge_wait_ns: u64,
    pub peak_pending_challenge: usize,
    pub issued_challenges: u64,
    pub ticket_refusals: u64,
    pub signature_refusals: u64,
    pub pq_authentication_attempts: u64,
    pub pq_authentication_bytes: u64,
    pub pq_authentication_thread_cpu_ns: u64,
    pub pq_authentication_unavailable: bool,
    pub spent_capacity_refusals: u64,
    pub paid_body_capacity_refusals: u64,
    pub lane_capacity_refusals: u64,
    pub caller_mutation_capacity_refusals: u64,
    pub pending_grant_entered: u64,
    pub pending_grant_granted: u64,
    pub pending_grant_closed: u64,
    pub pending_grant_wait_ns: u64,
    pub peak_pending_grant: usize,
    pub disconnected_await_requests: u64,
    pub tasks_skipped_before_dispatch: u64,
    pub abandoned_tasks: u64,
    pub tasks_enqueued: u64,
    pub tasks_dequeued: u64,
    pub replay_refusals: u64,
    pub queue_refusals: u64,
    pub queue_backpressure_events: u64,
    pub enqueued_after_backpressure: u64,
    pub queue_wait_ns: u64,
    pub peak_pending_enqueue: usize,
    pub disconnected_before_enqueue: u64,
    pub parse_refusals: u64,
    pub work_started: u64,
    pub work_finished: u64,
    pub work_failed: u64,
    pub work_ns: u64,
    pub executor_refusals: u64,
    pub completed_submit: u64,
    pub completed_pool_submit: u64,
    pub completed_pool_status: u64,
    pub pool_submit_started: u64,
    pub pool_submit_finished: u64,
    pub pool_submit_failed: u64,
    pub pool_submit_ns: u64,
    pub completed_read: u64,
    pub expired_connections: u64,
    pub expired_phase_counts: BTreeMap<String, u64>,
    pub connections_closed_on_shutdown: usize,
    pub response_write_failures: u64,
    pub output_serialization_failures: u64,
    pub output_admission_refusals: u64,
    pub output_refusal_reservations: u64,
    pub peak_connections: usize,
    pub peak_paid_body_bytes: usize,
    pub peak_mutating_grants: usize,
    pub peak_read_grants: usize,
    pub peak_spent: usize,
    pub spent_reservations: u64,
    pub peak_output_reserved_bytes: usize,
    pub delivered_response_frames: u64,
    pub retained_phase_errors: BTreeMap<String, u64>,
    pub body_bytes_received: u64,
    pub response_bytes_written: u64,
    pub cleanup_scans: u64,
    pub unknown_caller_durable_rows: u64,
    pub paid_body_reserved_bytes_after_shutdown: usize,
    pub output_reserved_bytes_after_shutdown: usize,
    pub mutating_grants_after_shutdown: usize,
    pub read_grants_after_shutdown: usize,
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Cookie {
    schema: String,
    profile: String,
    network: String,
    parameters: String,
    genesis: String,
    server: String,
    epoch: String,
    connection_nonce: String,
    peer_binding: String,
    caller: String,
    client_nonce: String,
    op: u8,
    body_len: u32,
    body_digest: String,
    bits: u8,
    lifetime_ms: u64,
    issued_tick_ms: u64,
    expires_tick_ms: u64,
    mac: String,
    signature: String,
}
#[derive(Serialize)]
struct CookieWire<'a> {
    schema: &'a str,
    profile: &'a str,
    network: &'a str,
    parameters: &'a str,
    genesis: &'a str,
    server: &'a str,
    epoch: &'a str,
    connection_nonce: &'a str,
    peer_binding: &'a str,
    caller: &'a str,
    client_nonce: &'a str,
    op: u8,
    body_len: u32,
    body_digest: &'a str,
    bits: u8,
    lifetime_ms: u64,
    issued_tick_ms: u64,
    expires_tick_ms: u64,
    mac: &'a str,
    signature: &'a str,
}
impl Cookie {
    fn wire(&self) -> CookieWire<'_> {
        // No "..": adding a Cookie field must also revisit this wire view.
        let Self {
            schema,
            profile,
            network,
            parameters,
            genesis,
            server,
            epoch,
            connection_nonce,
            peer_binding,
            caller,
            client_nonce,
            op,
            body_len,
            body_digest,
            bits,
            lifetime_ms,
            issued_tick_ms,
            expires_tick_ms,
            mac,
            signature,
        } = self;
        CookieWire {
            schema,
            profile,
            network,
            parameters,
            genesis,
            server,
            epoch,
            connection_nonce,
            peer_binding,
            caller,
            client_nonce,
            op: *op,
            body_len: *body_len,
            body_digest,
            bits: *bits,
            lifetime_ms: *lifetime_ms,
            issued_tick_ms: *issued_tick_ms,
            expires_tick_ms: *expires_tick_ms,
            mac,
            signature,
        }
    }
    fn unsigned(&self) -> Result<Vec<u8>> {
        let mut wire = self.wire();
        wire.mac = "";
        wire.signature = "";
        Ok(serde_json::to_vec(&wire)?)
    }
    fn server_message(&self) -> Result<Vec<u8>> {
        let mut wire = self.wire();
        wire.signature = "";
        let raw = serde_json::to_vec(&wire)?;
        if self.schema == "public-resource-cookie-pq-v4" {
            let mut out = b"TRNM/PoN/PaidHistory/Cookie/PQ/v4\0".to_vec();
            out.extend_from_slice(&sha2::Sha384::digest(&raw));
            Ok(out)
        } else {
            Ok(hash(b"public-cookie-server-sign-v3", &[&raw]).to_vec())
        }
    }
    fn id(&self) -> Result<Hash> {
        Ok(hash(b"public-cookie-id-v3", &[&serde_json::to_vec(self)?]))
    }
}
fn hmac(secret: &[u8; 32], message: &[u8]) -> Hash {
    let mut inner = [0x36; 64];
    let mut outer = [0x5c; 64];
    for i in 0..32 {
        inner[i] ^= secret[i];
        outer[i] ^= secret[i];
    }
    let mut h = Sha256::new();
    h.update(inner);
    h.update(message);
    let first = h.finalize();
    let mut h = Sha256::new();
    h.update(outer);
    h.update(first);
    h.finalize().into()
}
fn equal_mac(a: Hash, b: Hash) -> bool {
    a.iter().zip(b).fold(0u8, |acc, (x, y)| acc | (x ^ y)) == 0
}
fn winner(cookie: Hash, nonce: u64, bits: u8) -> bool {
    let h = hash(b"public-ticket-v3", &[&cookie, &nonce.to_le_bytes()]);
    u32::from_be_bytes(h[..4].try_into().expect("fixed hash")).leading_zeros() >= u32::from(bits)
}
fn entropy<const N: usize>() -> Result<[u8; N]> {
    let mut xs = [0; N];
    std::fs::File::open("/dev/urandom")?.read_exact(&mut xs)?;
    Ok(xs)
}
fn request_op(request: &Request) -> Result<u8> {
    match request {
        Request::Submit { .. } => Ok(1),
        Request::Head => Ok(2),
        Request::History { .. } => Ok(3),
        Request::PoolSubmitBundle { .. } => Ok(4),
        Request::PoolStatus => Ok(5),
        Request::GrowthSubmitV1 { .. } => Ok(6),
        Request::GrowthPacketStatusV1 { .. } => Ok(7),
        Request::GrowthHeadV1 => Ok(8),
    }
}
fn response_maximum(op: u8) -> usize {
    if op == 3 {
        MAX_RESPONSE
    } else {
        16384
    }
}
// Historical name denotes the paid resource lane; growth exact reads also pay.
fn mutating_operation(op: u8) -> bool {
    matches!(op, 1 | 4 | 6 | 7)
}
fn body_maximum(op: u8) -> Result<usize> {
    match op {
        1 | 6 | 7 => Ok(MAX_BODY),
        4 => Ok(MAX_POOL_BODY),
        2 | 3 | 5 | 8 => Ok(MAX_READ_BODY),
        _ => Err("PUBLIC_OPERATION".into()),
    }
}
fn lower_hex(text: &[u8]) -> bool {
    // Reduce fixed small chunks to allow vectorization, then short-circuit
    // between them: an invalid prefix never scans the rest of a large body.
    // Wrapping ranges preserve the exact lowercase ASCII grammar, including
    // rejection of non-ASCII, without unchecked access or wider input bounds.
    text.chunks(64).all(|chunk| {
        chunk.iter().fold(true, |valid, &byte| {
            valid & ((byte.wrapping_sub(b'0') < 10) | (byte.wrapping_sub(b'a') < 6))
        })
    })
}
/// Check cardinality and every hex row before serde can allocate a Vec<String>.
fn pool_bundle_body_guard(bytes: &[u8]) -> Result<()> {
    ensure(bytes.len() <= MAX_POOL_BODY, "PUBLIC_POOL_BODY")?;
    let prefix = br#"{"op":"pool_submit_bundle","pool_context":""#;
    let payload = bytes
        .strip_prefix(prefix)
        .and_then(|b| b.strip_suffix(b"]}"))
        .ok_or("PUBLIC_POOL_CANONICAL")?;
    let (context, rest) = payload.split_at_checked(64).ok_or("PUBLIC_POOL_CONTEXT")?;
    ensure(lower_hex(context), "PUBLIC_POOL_CONTEXT")?;
    let mut rest = rest
        .strip_prefix(b"\",\"transactions\":[")
        .ok_or("PUBLIC_POOL_CANONICAL")?;
    let mut count = 0;
    let mut total = 0usize;
    while !rest.is_empty() {
        ensure(count < MAX_POOL_MEMBERS, "PUBLIC_POOL_MEMBERS")?;
        rest = rest.strip_prefix(b"\"").ok_or("PUBLIC_POOL_CANONICAL")?;
        let end = rest
            .iter()
            .position(|b| *b == b'"')
            .ok_or("PUBLIC_POOL_CANONICAL")?;
        let text = &rest[..end];
        ensure(
            text.len().is_multiple_of(2)
                && (2 * MIN_POOL_RAW..=2 * MAX_POOL_RAW).contains(&text.len())
                && lower_hex(text),
            "PUBLIC_POOL_RAW",
        )?;
        total = total
            .checked_add(text.len() / 2)
            .ok_or("PUBLIC_POOL_BYTES")?;
        ensure(total <= MAX_POOL_BUNDLE_BYTES, "PUBLIC_POOL_BYTES")?;
        count += 1;
        rest = &rest[end + 1..];
        if !rest.is_empty() {
            rest = rest.strip_prefix(b",").ok_or("PUBLIC_POOL_CANONICAL")?;
            ensure(!rest.is_empty(), "PUBLIC_POOL_CANONICAL")?;
        }
    }
    ensure(
        (1..=MAX_POOL_MEMBERS).contains(&count),
        "PUBLIC_POOL_MEMBERS",
    )
}
#[derive(Clone, Copy)]
struct Hello {
    op: u8,
    len: usize,
    caller: Hash,
    digest: Hash,
    client_nonce: Hash,
}
impl Hello {
    #[cfg(test)]
    fn parse(raw: &[u8]) -> Result<Self> {
        Self::parse_for(raw, false)
    }
    fn parse_for(raw: &[u8], pq: bool) -> Result<Self> {
        ensure(
            raw.len() == HELLO_BYTES
                && raw[..4] == *if pq { b"PPH4" } else { b"PPH3" }
                && raw[5..8] == [0; 3],
            "PUBLIC_HELLO",
        )?;
        let op = raw[4];
        let len = u32::from_le_bytes(raw[8..12].try_into().map_err(|_| "PUBLIC_HELLO")?) as usize;
        ensure(
            matches!(op, 1..=8) && len > 0 && len <= body_maximum(op)?,
            "PUBLIC_BODY_LIMIT",
        )?;
        Ok(Self {
            op,
            len,
            caller: raw[12..44].try_into().map_err(|_| "PUBLIC_HELLO")?,
            digest: raw[44..76].try_into().map_err(|_| "PUBLIC_HELLO")?,
            client_nonce: raw[76..108].try_into().map_err(|_| "PUBLIC_HELLO")?,
        })
    }
    #[cfg(test)]
    fn encode(self) -> Vec<u8> {
        self.encode_for(false)
    }
    fn encode_for(self, pq: bool) -> Vec<u8> {
        let mut xs = if pq { b"PPH4" } else { b"PPH3" }.to_vec();
        xs.push(self.op);
        xs.extend([0; 3]);
        xs.extend((self.len as u32).to_le_bytes());
        xs.extend(self.caller);
        xs.extend(self.digest);
        xs.extend(self.client_nonce);
        xs
    }
}
pub struct PublicServer {
    identity: SigningIdentity,
    policy: PublicPolicy,
    native_growth: bool,
    secret: Hash,
    epoch: Hash,
    started: Instant,
    mutation_cpu: Arc<Mutex<PaidMutationCpuBudget>>,
    arithmetic_facts:
        Option<trnm_crypto_primitives::pon_work::arithmetic_facts::ArithmeticFactCache>,
    w1_rejection_cache: Option<trnm_crypto_primitives::pon_work::rejection_cache::RejectionCache>,
    #[cfg(test)]
    fail_next_output: AtomicBool,
    #[cfg(test)]
    fail_next_cpu_start: AtomicBool,
    #[cfg(test)]
    fail_next_cpu_finish: AtomicBool,
    #[cfg(test)]
    fail_next_worker_cpu_finish: AtomicBool,
    #[cfg(test)]
    fail_next_live_cpu_finish: AtomicBool,
}
impl PublicServer {
    pub fn new(identity: DevelopmentIdentity, policy: PublicPolicy) -> Result<Self> {
        Self::new_identity(SigningIdentity::Classical(Box::new(identity)), policy)
    }
    fn new_identity(identity: SigningIdentity, policy: PublicPolicy) -> Result<Self> {
        PublicPolicy::new(policy.bits, Duration::from_millis(policy.lifetime_ms))?;
        Ok(Self {
            identity,
            policy,
            native_growth: false,
            secret: entropy()?,
            epoch: entropy()?,
            started: Instant::now(),
            mutation_cpu: Arc::new(Mutex::new(PaidMutationCpuBudget::new())),
            arithmetic_facts: None,
            w1_rejection_cache: None,
            #[cfg(test)]
            fail_next_output: AtomicBool::new(false),
            #[cfg(test)]
            fail_next_cpu_start: AtomicBool::new(false),
            #[cfg(test)]
            fail_next_cpu_finish: AtomicBool::new(false),
            #[cfg(test)]
            fail_next_worker_cpu_finish: AtomicBool::new(false),
            #[cfg(test)]
            fail_next_live_cpu_finish: AtomicBool::new(false),
        })
    }
    /// Explicit exact invalid-math suppression settings for one V3 service.
    /// Does not alter W1 validity, signed profile, caller admission budgets or
    /// the complete verifier; NEW bogus traces still consume one full replay.
    /// Ordinary classical service startup otherwise installs the fixed bounded
    /// default. Explicit settings and the separate arithmetic profile are exclusive.
    pub fn with_w1_rejection_cache(mut self, slots: usize, ttl: Duration) -> Result<Self> {
        ensure(
            self.arithmetic_facts.is_none() && self.w1_rejection_cache.is_none(),
            "PUBLIC_W1_CACHE_MODE",
        )?;
        self.w1_rejection_cache = Some(
            trnm_crypto_primitives::pon_work::rejection_cache::RejectionCache::new(slots, ttl)
                .ok_or("PUBLIC_W1_CACHE_LIMIT")?,
        );
        Ok(self)
    }
    /// Actual fresh native CLI process: zero initial CPU and challenge credit.
    /// It remains a development-unqualified service, not a host CPU proof.
    /// PublicPolicy signature bytes are unchanged; the local cost policy is
    /// strictly less permissive at startup.
    pub fn new_process_cold(identity: DevelopmentIdentity, policy: PublicPolicy) -> Result<Self> {
        let mut server = Self::new(identity, policy)?;
        server.mutation_cpu = Arc::new(Mutex::new(PaidMutationCpuBudget::cold_start()));
        Ok(server)
    }
    /// The returned handle shares this exact service CPU epoch with a trusted
    /// local owner. It is a meter, not task or packet admission authority.
    pub fn mutation_cpu_domain(&self) -> ServiceMutationCpuDomain {
        ServiceMutationCpuDomain::from_shared(self.mutation_cpu.clone())
    }
    /// Trusted same-operator service binds the Node's existing scalar domain,
    /// including zero credit after clean cold reopen. No fresh burst is minted.
    pub fn with_continuous_domain(
        identity: DevelopmentIdentity,
        policy: PublicPolicy,
        domain: &ServiceMutationCpuDomain,
    ) -> Result<Self> {
        let mut server = Self::new(identity, policy)?;
        server.mutation_cpu = domain.shared_budget();
        Ok(server)
    }
    fn tick(&self) -> Result<u64> {
        u64::try_from(self.started.elapsed().as_millis()).map_err(|_| "PUBLIC_CLOCK".into())
    }
    fn cookie(&self, s: &Settings, h: Hello, peer: SocketAddr) -> Result<Cookie> {
        ensure(self.operation_allowed(h.op), "PUBLIC_OPERATION_PROFILE")?;
        let tick = self.tick()?;
        let mut c = Cookie {
            schema: pq_identity::schema(
                self.identity.is_pq(),
                "public-resource-cookie-v3",
                "public-resource-cookie-pq-v4",
            )
            .into(),
            profile: hex::encode(self.resource_profile()),
            network: hex::encode(s.network()),
            parameters: hex::encode(s.parameters()),
            genesis: hex::encode(s.genesis()),
            server: self.identity.public_key().into(),
            epoch: hex::encode(self.epoch),
            connection_nonce: hex::encode(entropy::<32>()?),
            peer_binding: hex::encode(hash(
                b"public-peer-binding-v3",
                &[peer.to_string().as_bytes()],
            )),
            caller: hex::encode(h.caller),
            client_nonce: hex::encode(h.client_nonce),
            op: h.op,
            body_len: h.len as u32,
            body_digest: hex::encode(h.digest),
            bits: self.policy.bits,
            lifetime_ms: self.policy.lifetime_ms,
            issued_tick_ms: tick,
            expires_tick_ms: tick
                .checked_add(self.policy.lifetime_ms)
                .ok_or("PUBLIC_CLOCK")?,
            mac: String::new(),
            signature: String::new(),
        };
        c.mac = hex::encode(hmac(&self.secret, &c.unsigned()?));
        c.signature = self.sign_authentication(&c.server_message()?)?;
        Ok(c)
    }
    fn validate(&self, c: &Cookie, s: &Settings, check_expiry: bool) -> Result<()> {
        ensure(self.operation_allowed(c.op), "PUBLIC_OPERATION_PROFILE")?;
        ensure(
            c.schema
                == pq_identity::schema(
                    self.identity.is_pq(),
                    "public-resource-cookie-v3",
                    "public-resource-cookie-pq-v4",
                )
                && c.profile == hex::encode(self.resource_profile())
                && c.network == hex::encode(s.network())
                && c.parameters == hex::encode(s.parameters())
                && c.genesis == hex::encode(s.genesis())
                && c.server == self.identity.public_key()
                && c.epoch == hex::encode(self.epoch)
                && c.bits == self.policy.bits
                && c.lifetime_ms == self.policy.lifetime_ms,
            "PUBLIC_COOKIE_CONTEXT",
        )?;
        ensure(
            c.issued_tick_ms <= self.tick()?
                && (!check_expiry || self.tick()? < c.expires_tick_ms)
                && c.expires_tick_ms.checked_sub(c.issued_tick_ms) == Some(self.policy.lifetime_ms),
            "PUBLIC_COOKIE_EXPIRED",
        )?;
        ensure(
            equal_mac(digest(&c.mac)?, hmac(&self.secret, &c.unsigned()?)),
            "PUBLIC_COOKIE_MAC",
        )
    }
}
struct Spent {
    rows: BTreeMap<Hash, u64>,
}
impl Spent {
    fn new() -> Self {
        Self {
            rows: BTreeMap::new(),
        }
    }
    fn cleanup(&mut self, tick: u64) {
        self.rows.retain(|_, expiry| *expiry > tick);
    }
    fn reserve(&mut self, id: Hash, expiry: u64, tick: u64) -> Result<()> {
        ensure(expiry > tick, "PUBLIC_COOKIE_EXPIRED")?;
        ensure(!self.rows.contains_key(&id), "PUBLIC_TICKET_REPLAY")?;
        ensure(self.rows.len() < MAX_SPENT, "PUBLIC_SPENT_CAPACITY")?;
        self.rows.insert(id, expiry);
        Ok(())
    }
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Response {
    schema: String,
    profile: String,
    network: String,
    parameters: String,
    genesis: String,
    server: String,
    cookie_digest: String,
    request_digest: String,
    ok: bool,
    value: Value,
    signature: String,
}
impl Response {
    fn signing_bytes(&self) -> Result<Vec<u8>> {
        // Preserve Response's field order and empty signature without cloning
        // its strings or the bounded response value into a second owned tree.
        #[derive(Serialize)]
        struct UnsignedResponse<'a> {
            schema: &'a str,
            profile: &'a str,
            network: &'a str,
            parameters: &'a str,
            genesis: &'a str,
            server: &'a str,
            cookie_digest: &'a str,
            request_digest: &'a str,
            ok: bool,
            value: &'a Value,
            signature: &'a str,
        }
        // Exhaustive matching makes a new Response field require an explicit
        // signing-view review instead of silently excluding it from the bytes.
        let Self {
            schema,
            profile,
            network,
            parameters,
            genesis,
            server,
            cookie_digest,
            request_digest,
            ok,
            value,
            signature: _,
        } = self;
        Ok(serde_json::to_vec(&UnsignedResponse {
            schema,
            profile,
            network,
            parameters,
            genesis,
            server,
            cookie_digest,
            request_digest,
            ok: *ok,
            value,
            signature: "",
        })?)
    }
    fn message(&self) -> Result<Vec<u8>> {
        let raw = self.signing_bytes()?;
        if self.schema == "public-protected-response-pq-v4" {
            let mut out = b"TRNM/PoN/PaidHistory/Response/PQ/v4\0".to_vec();
            out.extend_from_slice(&sha2::Sha384::digest(&raw));
            Ok(out)
        } else {
            Ok(hash(b"public-response-sign-v3", &[&raw]).to_vec())
        }
    }
}
fn framed(bytes: Vec<u8>, maximum: usize) -> Result<Vec<u8>> {
    ensure(
        !bytes.is_empty() && bytes.len() <= maximum,
        "PUBLIC_OUTPUT_LIMIT",
    )?;
    let mut xs = (bytes.len() as u32).to_be_bytes().to_vec();
    xs.extend(bytes);
    Ok(xs)
}
fn response(
    server: &PublicServer,
    s: &Settings,
    c: &Cookie,
    outcome: Result<Value>,
    progress: &dyn Fn() -> Result<()>,
) -> Result<Vec<u8>> {
    progress()?;
    let (ok, value) = match outcome {
        Ok(v) => (true, v),
        Err(e) => (
            false,
            json!({"error":e.to_string().chars().take(128).collect::<String>()}),
        ),
    };
    let mut r = Response {
        schema: pq_identity::schema(
            server.identity.is_pq(),
            "public-protected-response-v3",
            "public-protected-response-pq-v4",
        )
        .into(),
        profile: hex::encode(server.resource_profile()),
        network: hex::encode(s.network()),
        parameters: hex::encode(s.parameters()),
        genesis: hex::encode(s.genesis()),
        server: server.identity.public_key().into(),
        cookie_digest: hex::encode(c.id()?),
        request_digest: c.body_digest.clone(),
        ok,
        value,
        signature: String::new(),
    };
    let message = r.message()?;
    // Hashing/serializing the bounded value can outlive its original operation.
    // Do not start a fresh signature after that deadline or cancellation.
    progress()?;
    r.signature = server.sign_authentication(&message)?;
    // One signature is nonpreemptible, but its return must not start another
    // allocation/serialization phase for an operation that has already ended.
    progress()?;
    let bytes = framed(
        serde_json::to_vec(&r)?,
        pq_identity::response_maximum_for(c.op, server.identity.is_pq()),
    )?;
    progress()?;
    Ok(bytes)
}
/// Streaming canonical equality avoids another body-sized serialization Vec.
struct ExactCanonical<'a> {
    bytes: &'a [u8],
    cursor: usize,
}
impl Write for ExactCanonical<'_> {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        let end = self
            .cursor
            .checked_add(bytes.len())
            .ok_or_else(|| std::io::Error::other("canonical overflow"))?;
        if self.bytes.get(self.cursor..end) != Some(bytes) {
            return Err(std::io::Error::other("noncanonical request"));
        }
        self.cursor = end;
        Ok(bytes.len())
    }
    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}
fn canonical_request(bytes: &[u8], op: u8) -> Result<Request> {
    ensure(
        !bytes.is_empty() && bytes.len() <= body_maximum(op)?,
        "PUBLIC_BODY_LIMIT",
    )?;
    if op == 4 {
        pool_bundle_body_guard(bytes)?;
    }
    if matches!(op, 1 | 6 | 7) {
        // Every packet-bearing profile rejects noncanonical hex before allocation.
        let prefix: &[u8] = match op {
            1 => br#"{"op":"submit","packet":""#,
            6 => br#"{"op":"growth_submit_v1","packet":""#,
            7 => br#"{"op":"growth_packet_status_v1","packet":""#,
            _ => unreachable!(),
        };
        let text = bytes
            .strip_prefix(prefix)
            .and_then(|b| b.strip_suffix(br#""}"#))
            .ok_or("PUBLIC_REQUEST_CANONICAL")?;
        ensure(
            text.len() <= 2 * MAX_PACKET && text.len().is_multiple_of(2) && lower_hex(text),
            "PUBLIC_PACKET_TEXT",
        )?;
        // The exact envelope and complete lowercase ASCII grammar already
        // establish the same serde representation. Avoid a second JSON parse
        // and streaming re-serialization of this potentially 2-MiB string.
        // Nothing has established Packet, Work, current owner or State validity;
        // those original checks still execute after this transport-only decode.
        let packet = std::str::from_utf8(text)
            .map_err(|_| "PUBLIC_PACKET_TEXT")?
            .to_owned();
        return Ok(match op {
            1 => Request::Submit { packet },
            6 => Request::GrowthSubmitV1 { packet },
            7 => Request::GrowthPacketStatusV1 { packet },
            _ => unreachable!(),
        });
    }
    let request: Request = serde_json::from_slice(bytes)?;
    let mut writer = ExactCanonical { bytes, cursor: 0 };
    serde_json::to_writer(&mut writer, &request).map_err(|_| "PUBLIC_REQUEST_CANONICAL")?;
    ensure(
        writer.cursor == bytes.len() && request_op(&request)? == op,
        "PUBLIC_REQUEST_CANONICAL",
    )?;
    Ok(request)
}
struct BufferPermit {
    pool: Arc<Mutex<usize>>,
    bytes: usize,
}
impl BufferPermit {
    fn acquire(pool: Arc<Mutex<usize>>, bytes: usize, maximum: usize) -> Result<Self> {
        Self::try_acquire(pool, bytes, maximum)?.ok_or_else(|| "PUBLIC_BUFFER_CAPACITY".into())
    }
    fn try_acquire(pool: Arc<Mutex<usize>>, bytes: usize, maximum: usize) -> Result<Option<Self>> {
        let mut used = pool.lock().map_err(|_| "PUBLIC_BUFFER_POOL")?;
        if bytes > maximum.saturating_sub(*used) {
            return Ok(None);
        }
        *used += bytes;
        drop(used);
        Ok(Some(Self { pool, bytes }))
    }
}
impl Drop for BufferPermit {
    fn drop(&mut self) {
        if let Ok(mut used) = self.pool.lock() {
            *used = used.saturating_sub(self.bytes);
        }
    }
}
fn try_paid_permits(
    cookie: &Cookie,
    mutating_grants: &Arc<Mutex<usize>>,
    read_grants: &Arc<Mutex<usize>>,
    body_pool: &Arc<Mutex<usize>>,
) -> Result<Option<(BufferPermit, BufferPermit)>> {
    let mutation = mutating_operation(cookie.op);
    let grant_pool = if mutation {
        mutating_grants
    } else {
        read_grants
    };
    let Some(lane) = BufferPermit::try_acquire(
        grant_pool.clone(),
        1,
        if mutation {
            MAX_MUTATING_GRANTS
        } else {
            MAX_READ_GRANTS
        },
    )?
    else {
        return Ok(None);
    };
    let bytes = (cookie.body_len as usize)
        .checked_mul(3)
        .ok_or("PUBLIC_BODY_LIMIT")?;
    let Some(body) = BufferPermit::try_acquire(
        body_pool.clone(),
        bytes,
        if mutation {
            MAX_PAID_BODY_BYTES - READ_BODY_RESERVE
        } else {
            MAX_PAID_BODY_BYTES
        },
    )?
    else {
        // Dropping this temporary lane is mandatory: a waiting connection
        // cannot hold a grant while the shared body budget is unavailable.
        return Ok(None);
    };
    Ok(Some((lane, body)))
}
// The existing lane lifetime follows both its connection and task. Keep the
// authenticated-caller reservation in the very same Arc so a disconnect cannot
// release it while queued or native work still owns that original grant.
struct PaidLanePermit {
    _global: BufferPermit,
    _caller: Option<CallerMutationPermit>,
}
fn try_authenticated_paid_permits(
    cookie: &Cookie,
    intake: &ListenerIntake,
) -> Result<Option<(PaidLanePermit, BufferPermit)>> {
    // Only WaitGrant reaches this function after full cookie/target/signature
    // validation and the spent reservation. Unauthenticated Hello keys never
    // allocate a caller row or consume another caller's grant allowance.
    let caller = mutating_operation(cookie.op)
        .then(|| digest(&cookie.caller))
        .transpose()?;
    if let Some(caller) = caller {
        intake.caller_mutation_capacity(caller)?;
    }
    let Some((lane, body)) = try_paid_permits(
        cookie,
        &intake.mutating_grants,
        &intake.read_grants,
        &intake.body_pool,
    )?
    else {
        return Ok(None);
    };
    let caller = caller
        .map(|caller| intake.reserve_caller_mutation(caller))
        .transpose()?;
    Ok(Some((
        PaidLanePermit {
            _global: lane,
            _caller: caller,
        },
        body,
    )))
}
struct Task {
    id: u64,
    cookie: Cookie,
    // Keep the already-reserved, bounded paid bytes until the worker owns the
    // original CPU reservation. Hashing/JSON allocation do not run in reactor.
    raw_body: Vec<u8>,
    ready_at: Instant,
    backpressure_seen: bool,
    last_full_generation: Option<u64>,
    deadline: Instant,
    cancelled: Arc<AtomicBool>,
    // Buffered/queued task disposal must free the actual bytes before another
    // request may reuse their body or lane allowance.
    _permit: BufferPermit,
    _lane_permit: Arc<PaidLanePermit>,
    // Mark task closure only after its resources have actually been released.
    observation: Option<TaskObservation>,
}

// This tracks publication of capacity changes after actual lane receives.
// It never admits a task: every enqueue still belongs to SyncSender::try_send.
// Each existing lane has its own counter; no task, permit or queue is added.
#[derive(Default)]
struct QueueDequeueGeneration(AtomicU64);
impl QueueDequeueGeneration {
    fn observed(&self) -> Option<u64> {
        let value = self.0.load(Ordering::Acquire);
        // Saturation or any worker exit permanently restores ordinary retries.
        (value != u64::MAX).then_some(value)
    }

    fn dequeued(&self, reactor: &thread::Thread) {
        let _ = self
            .0
            .fetch_update(Ordering::Release, Ordering::Relaxed, |value| {
                value.checked_add(1)
            });
        // Wake the existing reactor park. Tokens may coalesce or be consumed
        // elsewhere; this counter persists and the original timed poll remains.
        reactor.unpark();
    }

    fn worker_scope<'a>(&'a self, reactor: &'a thread::Thread) -> QueueWorkerGuard<'a> {
        QueueWorkerGuard {
            generation: self,
            reactor,
        }
    }
}

struct QueueWorkerGuard<'a> {
    generation: &'a QueueDequeueGeneration,
    reactor: &'a thread::Thread,
}
impl Drop for QueueWorkerGuard<'_> {
    fn drop(&mut self) {
        // Every return and unwinding path disables stale Full hints. In
        // particular, a failed lane must still observe a real Disconnected
        // result rather than retain a request until its deadline.
        self.generation.0.store(u64::MAX, Ordering::Release);
        self.reactor.unpark();
    }
}

struct Finished {
    id: u64,
    bytes: Result<Vec<u8>>,
    // A dropped receiver/completion keeps its allowance until its bytes die.
    permit: Option<BufferPermit>,
    // A disconnected request stays open while the completion queue still owns
    // its output allocation. A live Output stage has its connection observer.
    _observation: Option<TaskObservation>,
}

fn join_public_workers(
    workers: Vec<thread::ScopedJoinHandle<'_, Result<()>>>,
    proof_rx: Arc<Mutex<mpsc::Receiver<Task>>>,
    read_rx: Arc<Mutex<mpsc::Receiver<Task>>>,
) -> Result<()> {
    let mut outcome = Ok(());
    for worker in workers {
        // A previous error must not skip another explicit join and let a later
        // panic escape through the scope's implicit join instead of this Result.
        let result = worker
            .join()
            .unwrap_or_else(|_| Err("PUBLIC_WORKER_PANIC".into()));
        if outcome.is_ok() {
            outcome = result;
        }
    }
    // A failed worker may leave buffered tasks. Their original permits and
    // observations must be released before the final resource snapshot.
    drop(proof_rx);
    drop(read_rx);
    outcome
}

#[derive(Clone, Copy)]
struct PendingOrder {
    sequence: u64,
    entered_at: Instant,
}
impl PendingOrder {
    fn next(sequence: &mut u64) -> Result<Self> {
        *sequence = sequence.checked_add(1).ok_or("PUBLIC_PENDING_ORDER")?;
        Ok(Self {
            sequence: *sequence,
            entered_at: Instant::now(),
        })
    }
}
#[derive(Clone, Copy)]
enum PendingKind {
    Challenge,
    Grant,
}
enum Stage {
    Hello(Vec<u8>),
    WaitChallenge {
        hello: Hello,
        pending: PendingOrder,
    },
    Challenge {
        cookie: Cookie,
        bytes: Vec<u8>,
        cursor: usize,
    },
    Solution {
        cookie: Cookie,
        bytes: Vec<u8>,
    },
    // A private state entered only after the original full Solution checks and
    // one spent reservation. It owns no body, lane grant or canonical Task.
    WaitGrant {
        cookie: Cookie,
        pending: PendingOrder,
    },
    Ready {
        cookie: Cookie,
        bytes: Vec<u8>,
        cursor: usize,
    },
    Body {
        cookie: Cookie,
        bytes: Vec<u8>,
    },
    Enqueue(Box<Task>),
    Await,
    Output {
        bytes: Vec<u8>,
        cursor: usize,
        _permit: Option<BufferPermit>,
    },
}
impl Stage {
    // This describes only work made visible during one complete reactor pass.
    // It retains neither an I/O readiness verdict nor any authority decision.
    fn progress_key(&self) -> (std::mem::Discriminant<Self>, usize) {
        let cursor = match self {
            Self::Hello(bytes) | Self::Solution { bytes, .. } | Self::Body { bytes, .. } => {
                bytes.len()
            }
            Self::Challenge { cursor, .. }
            | Self::Ready { cursor, .. }
            | Self::Output { cursor, .. } => *cursor,
            _ => 0,
        };
        (std::mem::discriminant(self), cursor)
    }
    fn phase(&self) -> &'static str {
        match self {
            Self::Hello(_) | Self::WaitChallenge { .. } => "hello",
            Self::Challenge { .. } => "challenge",
            Self::Solution { .. } | Self::WaitGrant { .. } => "solution",
            Self::Ready { .. } => "ready",
            Self::Body { .. } => "body",
            Self::Enqueue(_) => "queue",
            Self::Await => "work",
            Self::Output { .. } => "output",
        }
    }
    fn pending(&self) -> Option<(PendingKind, PendingOrder)> {
        match self {
            Self::WaitChallenge { pending, .. } => Some((PendingKind::Challenge, *pending)),
            Self::WaitGrant { pending, .. } => Some((PendingKind::Grant, *pending)),
            _ => None,
        }
    }
}
// Four logical FIFO heads refer only to the existing bounded Connection map.
// A partial prefix or unsolved cookie has no order and cannot block a ready item.
#[derive(Default)]
struct PendingHeads {
    challenge: [Option<(u64, u64)>; 2],
    grant: [Option<(u64, u64)>; 2],
}
impl PendingHeads {
    fn collect(connections: &BTreeMap<u64, Connection>, now: Instant) -> Self {
        let mut heads = Self::default();
        for (id, conn) in connections {
            if now >= conn.deadline {
                continue;
            }
            let (slots, op, order) = match &conn.stage {
                Stage::WaitChallenge { hello, pending } => {
                    (&mut heads.challenge, hello.op, pending.sequence)
                }
                Stage::WaitGrant { cookie, pending } => {
                    (&mut heads.grant, cookie.op, pending.sequence)
                }
                _ => continue,
            };
            let slot = &mut slots[usize::from(mutating_operation(op))];
            let candidate = (order, *id);
            if slot.is_none_or(|head| candidate < head) {
                *slot = Some(candidate);
            }
        }
        heads
    }
    fn is_head(&self, kind: PendingKind, op: u8, id: u64) -> bool {
        let slots = match kind {
            PendingKind::Challenge => &self.challenge,
            PendingKind::Grant => &self.grant,
        };
        slots[usize::from(mutating_operation(op))].is_some_and(|(_, head)| head == id)
    }
}
fn close_pending(metrics: &mut PublicMetrics, pending: Option<(PendingKind, PendingOrder)>) {
    if let Some((kind, order)) = pending {
        let waited = elapsed_ns(order.entered_at);
        match kind {
            PendingKind::Challenge => {
                metrics.pending_challenge_closed += 1;
                metrics.pending_challenge_wait_ns =
                    metrics.pending_challenge_wait_ns.saturating_add(waited);
            }
            PendingKind::Grant => {
                metrics.pending_grant_closed += 1;
                metrics.pending_grant_wait_ns =
                    metrics.pending_grant_wait_ns.saturating_add(waited);
            }
        }
    }
}
// Own the accepted socket before any fallible setup or capacity decision. A
// local `?` must close it before returning its slot and recording closure.
struct AcceptedConnection {
    socket: TcpStream,
    intake_lease: Option<ConnectionLease>,
    connection_permit: Option<BufferPermit>,
    observation: Option<ConnectionObservation>,
}
impl AcceptedConnection {
    fn into_connection(
        mut self,
        peer: SocketAddr,
        next_id: &mut u64,
        intake: &ListenerIntake,
    ) -> Result<Connection> {
        self.socket.set_nonblocking(true)?;
        self.socket.set_nodelay(true)?;
        *next_id = next_id.checked_add(1).ok_or("PUBLIC_CONNECTION_ID")?;
        if let Some(record) = &self.observation {
            record.identity(*next_id);
        }
        let accepted_at = Instant::now();
        let cancelled = Arc::new(AtomicBool::new(false));
        let permit = self
            .connection_permit
            .as_ref()
            .ok_or("PUBLIC_INTAKE_UNAVAILABLE")?;
        self.intake_lease =
            Some(intake.connection_lease(permit, cancelled.clone(), accepted_at)?);
        let prefix = Vec::with_capacity(HELLO_BYTES);
        Ok(Connection {
            id: *next_id,
            socket: self.socket,
            peer,
            deadline: accepted_at + Duration::from_millis(PREFIX_MS),
            stage: Stage::Hello(prefix),
            total_deadline: accepted_at + Duration::from_millis(OVERALL_MS),
            permit: None,
            lane_permit: None,
            cancelled,
            intake_lease: self.intake_lease,
            _connection_permit: self.connection_permit,
            observation: self.observation,
        })
    }
}

struct Connection {
    id: u64,
    socket: TcpStream,
    peer: SocketAddr,
    deadline: Instant,
    stage: Stage,
    total_deadline: Instant,
    permit: Option<BufferPermit>,
    lane_permit: Option<Arc<PaidLanePermit>>,
    cancelled: Arc<AtomicBool>,
    // Metadata is retired before its original connection permit. It does not
    // release capacity when another listener requests pressure cancellation.
    intake_lease: Option<ConnectionLease>,
    // Release after the socket, stage buffers and lane/body references.
    // New listeners cannot reuse this slot while those resources still live.
    _connection_permit: Option<BufferPermit>,
    // Closure is an observation of completed cleanup, including the slot.
    observation: Option<ConnectionObservation>,
}
impl Drop for Connection {
    fn drop(&mut self) {
        cancel_request_observed(
            &self.cancelled,
            self.observation.as_ref(),
            "connection_cleanup",
            "cleanup",
        );
    }
}
fn cancel_request_observed(
    cancelled: &AtomicBool,
    observation: Option<&ConnectionObservation>,
    source: &'static str,
    phase: &'static str,
) {
    if let Some(record) = observation {
        record.cancel_request(cancelled, source, phase);
    } else {
        // No new clocks, allocations or observer atomics when disabled.
        cancelled.store(true, Ordering::Release);
    }
}
fn record_stage_error(
    conn: &Connection,
    phase: &'static str,
    pending: Option<(PendingKind, PendingOrder)>,
    error: &crate::Error,
    metrics: &Mutex<PublicMetrics>,
    stop: &AtomicBool,
    now: Instant,
) -> Result<()> {
    // A late observation cannot reconstruct the ordering of shutdown and
    // expiry. The owner's monotonic stop takes precedence for Deadline errors.
    let expired = now >= conn.deadline
        && ((error.is(crate::ErrorCode::PublicRequestDeadline) && !stop.load(Ordering::Acquire))
            || error.is(crate::ErrorCode::PublicCookieExpired));
    if let Some(record) = &conn.observation {
        record.terminal_error(phase, error);
    }
    let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
    close_pending(&mut m, pending);
    m.caller_mutation_capacity_refusals +=
        u64::from(error.is(crate::ErrorCode::PublicCallerMutationCapacity));
    *m.retained_phase_errors.entry(phase.into()).or_default() += 1;
    // A stage can cross the original deadline after the reactor's scan. Keep
    // the returned error and closure while accounting for that same expiry.
    // The error alone is insufficient: task_alive also uses Deadline for an
    // early stop, and cookie validation uses CookieExpired for invalid times.
    if expired {
        m.expired_connections += 1;
        *m.expired_phase_counts.entry(phase.into()).or_default() += 1;
    }
    match phase {
        "hello" => m.preface_refusals += 1,
        "output" => m.response_write_failures += 1,
        "body" => m.parse_refusals += 1,
        _ => {}
    }
    Ok(())
}
// Completions are drained before the reactor's ordinary deadline scan. The
// original work/total/service bounds therefore belong to this transition too;
// worker-side response checks cannot cover settlement, send or queue delay.
fn apply_finished_connection(
    connections: &mut BTreeMap<u64, Connection>,
    mut done: Finished,
    metrics: &Mutex<PublicMetrics>,
    now: Instant,
    service_end: Instant,
    stop: &AtomicBool,
) -> Result<()> {
    let Some(conn) = connections.get_mut(&done.id) else {
        // Preserve the already-recorded connection terminal and existing
        // orphan counter semantics. The full request observer, not the subset
        // abandoned_tasks counter, retains this undelivered completion.
        drop(done);
        return Ok(());
    };
    ensure(
        matches!(conn.stage, Stage::Await),
        "PUBLIC_COMPLETION_STATE",
    )?;
    // Defense at the final owner boundary: even an internal worker mistake
    // cannot move materialized response bytes into Output without its permit.
    if done.permit.is_none() && done.bytes.is_ok() {
        done.bytes = Err(crate::Error::new(crate::ErrorCode::PublicBufferCapacity));
    }
    let refusal = if stop.load(Ordering::Acquire) {
        Some(("shutdown", "PUBLIC_REQUEST_CANCELLED", false))
    } else if conn.cancelled.load(Ordering::Acquire) {
        Some(("work", "PUBLIC_REQUEST_CANCELLED", false))
    } else if now >= conn.deadline || now >= conn.total_deadline || now >= service_end {
        Some(("work", "PUBLIC_REQUEST_DEADLINE", true))
    } else {
        None
    };
    if let Some((phase, code, expired)) = refusal {
        cancel_request_observed(
            &conn.cancelled,
            conn.observation.as_ref(),
            "completion_refusal",
            phase,
        );
        if let Some(record) = &conn.observation {
            record.terminal_error(phase, &code.into());
        }
        let id = done.id;
        let output_admission_refused = done.permit.is_none();
        let serialization_failed = done.bytes.is_err() && !output_admission_refused;
        // The native result/CPU observations remain factual. Dispose of bytes,
        // output allowance and TaskObservation before closing the connection.
        // Expiry/cancellation remains the primary resource refusal. An actual
        // encoding failure is a separate overlapping event, not another request
        // or a consensus verdict; existing worker phase observations stay intact.
        drop(done);
        drop(connections.remove(&id));
        let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
        if output_admission_refused {
            m.output_admission_refusals += 1;
            *m.retained_phase_errors
                .entry("output_admission".into())
                .or_default() += 1;
        }
        if serialization_failed {
            m.output_serialization_failures += 1;
            *m.retained_phase_errors.entry("output".into()).or_default() += 1;
        }
        m.abandoned_tasks += 1;
        if expired {
            m.expired_connections += 1;
            *m.expired_phase_counts.entry(phase.into()).or_default() += 1;
        } else {
            *m.retained_phase_errors.entry(phase.into()).or_default() += 1;
        }
        return Ok(());
    }
    if let Err(error) = &done.bytes {
        let output_admission_refused = done.permit.is_none();
        let phase = if output_admission_refused {
            "output_admission"
        } else {
            "serialization"
        };
        if let Some(record) = &conn.observation {
            record.terminal_error(phase, error);
        }
        let id = done.id;
        drop(done);
        drop(connections.remove(&id));
        let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
        if output_admission_refused {
            m.output_admission_refusals += 1;
            *m.retained_phase_errors
                .entry("output_admission".into())
                .or_default() += 1;
        } else {
            m.output_serialization_failures += 1;
            *m.retained_phase_errors.entry("output".into()).or_default() += 1;
        }
        return Ok(());
    }
    let bytes = done.bytes?;
    if let Some(record) = &conn.observation {
        record.response_started();
    }
    conn.stage = Stage::Output {
        bytes,
        cursor: 0,
        _permit: done.permit,
    };
    // This is the first output-stage budget of an on-time completion; neither
    // the original overall bound nor the original service lifetime is renewed.
    conn.deadline = conn
        .total_deadline
        .min(service_end)
        .min(now + Duration::from_millis(OUTPUT_MS));
    Ok(())
}

fn task_alive(deadline: Instant, stop: &AtomicBool, cancelled: &AtomicBool) -> Result<()> {
    ensure(
        !cancelled.load(Ordering::Acquire),
        "PUBLIC_REQUEST_CANCELLED",
    )?;
    ensure(
        !stop.load(Ordering::Acquire) && Instant::now() < deadline,
        "PUBLIC_REQUEST_DEADLINE",
    )
}
fn read_available(socket: &mut impl Read, bytes: &mut Vec<u8>, expected: usize) -> Result<bool> {
    ensure(bytes.len() <= expected, "PUBLIC_READ_OVERFLOW")?;
    let remaining = expected - bytes.len();
    if remaining == 0 {
        return Ok(true);
    }
    // Hello/Solution and paid Body already own their bounded capacity. Read
    // into that initialized storage instead of zeroing a 64-KiB temporary for
    // every small/idle frame and then copying each received byte a second time.
    // Truncate on every outcome: unreceived padding never becomes input and
    // observation counters continue to report only actual received bytes.
    let before = bytes.len();
    let limit = remaining.min(IO_QUANTUM);
    bytes.resize(before + limit, 0);
    let result = socket.read(&mut bytes[before..]);
    let received = result.as_ref().copied().unwrap_or(0);
    bytes.truncate(before + received);
    match result {
        Ok(0) => Err("PUBLIC_EOF".into()),
        Ok(_) => Ok(bytes.len() == expected),
        Err(e)
            if matches!(
                e.kind(),
                std::io::ErrorKind::WouldBlock | std::io::ErrorKind::Interrupted
            ) =>
        {
            Ok(false)
        }
        Err(e) => Err(e.into()),
    }
}
fn write_available(socket: &mut TcpStream, bytes: &[u8], cursor: &mut usize) -> Result<bool> {
    match socket.write(&bytes[*cursor..bytes.len().min(*cursor + IO_QUANTUM)]) {
        Ok(0) => Err("PUBLIC_EOF".into()),
        Ok(n) => {
            *cursor += n;
            Ok(*cursor == bytes.len())
        }
        Err(e)
            if matches!(
                e.kind(),
                std::io::ErrorKind::WouldBlock | std::io::ErrorKind::Interrupted
            ) =>
        {
            Ok(false)
        }
        Err(e) => Err(e.into()),
    }
}
fn read_available_observed(
    socket: &mut TcpStream,
    bytes: &mut Vec<u8>,
    expected: usize,
    observation: Option<&ConnectionObservation>,
    phase: usize,
) -> Result<bool> {
    let before = bytes.len();
    let attempt = observation.map(|record| (record, ReactorIoStamp::start()));
    let result = read_available(socket, bytes, expected);
    if let Some((record, stamp)) = attempt {
        let sample = stamp.finish(result.is_err());
        record.frame_attempt(
            phase,
            bytes.len() - before,
            0,
            matches!(&result, Ok(true)),
            sample,
        );
    }
    result
}
fn write_available_observed(
    socket: &mut TcpStream,
    bytes: &[u8],
    cursor: &mut usize,
    observation: Option<&ConnectionObservation>,
    phase: usize,
) -> Result<bool> {
    let before = *cursor;
    let attempt = observation.map(|record| (record, ReactorIoStamp::start()));
    let result = write_available(socket, bytes, cursor);
    if let Some((record, stamp)) = attempt {
        let sample = stamp.finish(result.is_err());
        record.frame_attempt(
            phase,
            0,
            *cursor - before,
            matches!(&result, Ok(true)),
            sample,
        );
    }
    result
}
// A full channel retains this already paid request in its bounded connection.
// Existing body/lane permits own every pending task. Reactor iteration order is
// connection ID order. Retries preserve the original work and overall deadlines.
fn enqueue_paid_task(
    task: Box<Task>,
    sender: &mpsc::SyncSender<Task>,
    metrics: &Mutex<PublicMetrics>,
    dequeues: &QueueDequeueGeneration,
) -> Result<Stage> {
    // This sample MUST precede try_send. Reading it after Full could hide a
    // dequeue that released capacity between that Full and the later sample.
    let generation = dequeues.observed();
    if generation.is_some() && task.last_full_generation == generation {
        // The caller still checks the original deadline, stop, cancellation
        // and socket EOF on every pass. Keep the same bounded Task allocation.
        return Ok(Stage::Enqueue(task));
    }
    let waited = elapsed_ns(task.ready_at);
    let backpressure_seen = task.backpressure_seen;
    finish_paid_enqueue(
        sender.try_send(*task),
        generation,
        waited,
        backpressure_seen,
        metrics,
    )
}

fn finish_paid_enqueue(
    sent: std::result::Result<(), TrySendError<Task>>,
    generation: Option<u64>,
    waited: u64,
    backpressure_seen: bool,
    metrics: &Mutex<PublicMetrics>,
) -> Result<Stage> {
    match sent {
        Ok(()) => {
            let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
            m.tasks_enqueued += 1;
            m.queue_wait_ns = m.queue_wait_ns.saturating_add(waited);
            m.enqueued_after_backpressure += u64::from(backpressure_seen);
            Ok(Stage::Await)
        }
        Err(TrySendError::Full(mut task)) => {
            task.backpressure_seen = true;
            task.last_full_generation = generation;
            metrics
                .lock()
                .map_err(|_| "PUBLIC_METRICS")?
                .queue_backpressure_events += 1;
            Ok(Stage::Enqueue(Box::new(task)))
        }
        Err(TrySendError::Disconnected(_)) => Err("PUBLIC_QUEUE_CLOSED".into()),
    }
}
fn caller_write_half_alive(
    socket: &TcpStream,
    cancelled: &AtomicBool,
    metrics: &Mutex<PublicMetrics>,
    observation: Option<&ConnectionObservation>,
    phase: &'static str,
) -> Result<()> {
    let open = match caller_write_half_open(socket, true) {
        Ok(open) => open,
        Err(error) => {
            // A complete request has no further client frame. In particular,
            // one unread byte must not hide a FIN from every later peek. Keep
            // the original task/CPU obligations until their owners settle.
            cancel_request_observed(cancelled, observation, "peer_input_failure", phase);
            return Err(error);
        }
    };
    if !open {
        metrics
            .lock()
            .map_err(|_| "PUBLIC_METRICS")?
            .disconnected_await_requests += 1;
        cancel_request_observed(cancelled, observation, "peer_write_closed", phase);
        return Err("PUBLIC_EOF".into());
    }
    Ok(())
}
fn caller_write_half_open(socket: &TcpStream, body_complete: bool) -> Result<bool> {
    match socket.peek(&mut [0; 1]) {
        Ok(0) => Ok(false),
        Ok(_) if body_complete => Err("PUBLIC_TRAILING_INPUT".into()),
        Err(e)
            if !matches!(
                e.kind(),
                std::io::ErrorKind::WouldBlock | std::io::ErrorKind::Interrupted
            ) =>
        {
            Err(e.into())
        }
        _ => Ok(true),
    }
}
fn pending_alive(conn: &Connection, stop: &AtomicBool, phase: &'static str) -> Result<()> {
    task_alive(conn.deadline, stop, &conn.cancelled)?;
    // Pending Challenge/Ready input may already contain the next legal frame.
    // It is not trailing input until the declared body has been fully read.
    if !caller_write_half_open(&conn.socket, false)? {
        cancel_request_observed(
            &conn.cancelled,
            conn.observation.as_ref(),
            "pending_peer_write_closed",
            phase,
        );
        return Err("PUBLIC_EOF".into());
    }
    Ok(())
}
fn decode_task_body<'a>(
    task: &'a Task,
    server: &PublicServer,
    settings: &Settings,
    mutation_cpu: Option<&MutationCpuMeasurement>,
) -> Result<DecodedTaskBody<'a>> {
    let stamp = mutation_cpu.and_then(|_| ThreadCpuStamp::start());
    if let Some(cpu) = mutation_cpu {
        if stamp.is_none() {
            cpu.record_phase(&cpu.body_decode_ns, None);
            return Err("PUBLIC_MUTATION_CPU_UNAVAILABLE".into());
        }
    }
    let decoded = (|| {
        ensure(
            task.raw_body.len() == task.cookie.body_len as usize,
            "PUBLIC_BODY_LIMIT",
        )?;
        ensure(
            task.cookie.body_digest
                == hex::encode(hash(b"public-request-body-v3", &[&task.raw_body])),
            "PUBLIC_BODY_DIGEST",
        )?;
        let request = if task.cookie.op == 1 && !server.identity.is_pq() && !server.native_growth {
            // This borrow cannot outlive or mutate the original paid body.
            // It proves transport grammar only; Packet decoding stays after
            // the original cookie checks, inside the original Decode phase.
            DecodedTaskBody::CanonicalSubmit(CanonicalPacketText::from_body(&task.raw_body)?)
        } else {
            DecodedTaskBody::Owned(canonical_request(&task.raw_body, task.cookie.op)?)
        };
        server.validate(&task.cookie, settings, false)?;
        Ok(request)
    })();
    if let Some(cpu) = mutation_cpu {
        cpu.record_phase(&cpu.body_decode_ns, stamp.and_then(ThreadCpuStamp::finish));
        ensure(!cpu.unavailable.get(), "PUBLIC_MUTATION_CPU_UNAVAILABLE")?;
    }
    decoded
}
struct PublicDispatchObservation<'a> {
    observation: Option<&'a TaskObservation>,
    mutation_cpu: Option<&'a MutationCpuMeasurement>,
    arithmetic_facts:
        Option<&'a trnm_crypto_primitives::pon_work::arithmetic_facts::ArithmeticFactCache>,
    w1_rejection_cache:
        Option<&'a trnm_crypto_primitives::pon_work::rejection_cache::RejectionCache>,
}
fn public_dispatch_submit(
    node: &Mutex<Node>,
    packet: SubmitPacketText<'_>,
    deadline: Instant,
    stop: &AtomicBool,
    cancelled: &AtomicBool,
    metrics: &Mutex<PublicMetrics>,
    observation: PublicDispatchObservation<'_>,
) -> Result<Value> {
    let PublicDispatchObservation {
        observation,
        mutation_cpu,
        arithmetic_facts,
        w1_rejection_cache,
    } = observation;
    let live_cpu = mutation_cpu.map(|cpu| &cpu.workers);
    let mut progress = |steps: u64| {
        task_alive(deadline, stop, cancelled)?;
        if let Some(cpu) = live_cpu {
            cpu.checkpoint()?;
        }
        ensure(steps <= MAX_HISTORY_STEPS, "PUBLIC_HISTORY_STEPS")
    };
    let continuous_progress = {
        let owner = lock_owner(node, &mut progress)?;
        if owner.is_continuous() {
            let measurement =
                mutation_cpu.ok_or("OWNER_CONTINUOUS_ORIGINAL_PUBLIC_CPU_REQUIRED")?;
            let live = measurement
                .workers
                .live
                .as_ref()
                .ok_or("OWNER_CONTINUOUS_ORIGINAL_PUBLIC_CPU_REQUIRED")?;
            let decoded = packet.decode()?;
            let scope = owner.begin_continuous_public_scope(
                &decoded,
                ServiceMutationCpuCheckpoint::from_actual_live(live.clone()),
            )?;
            let checkpoint = scope.as_ref().map(|scope| scope.checkpoint()).transpose()?;
            let has_scope = scope.is_some();
            *measurement.continuous_scope.borrow_mut() = scope;
            if has_scope {
                owner.check_continuous_public_packet_binding(&decoded)?;
            }
            checkpoint
        } else {
            None
        }
    };
    super::dispatch_shared_submit_with_execution_observation(
        node,
        || packet.decode(),
        &mut progress,
        |packet| {
            // The context check may have waited for the only Node owner.
            // An abandoned caller must not start a fresh full work replay.
            task_alive(deadline, stop, cancelled)?;
            if let Some(checkpoint) = &continuous_progress {
                checkpoint.check()?;
            }
            if let Some(cpu) = live_cpu {
                cpu.checkpoint()?;
            }
            let cpu = (observation.is_some() || mutation_cpu.is_some())
                .then(ThreadCpuStamp::start)
                .flatten();
            if let Some(charge) = mutation_cpu {
                if cpu.is_none() {
                    charge.unavailable.set(true);
                    charge.workers.unknown();
                    return Err("PUBLIC_MUTATION_CPU_UNAVAILABLE".into());
                }
            }
            let start = Instant::now();
            metrics.lock().map_err(|_| "PUBLIC_METRICS")?.work_started += 1;
            if let Some(record) = observation {
                record.work_started();
            }
            let mut checkpoint = |_| {
                task_alive(deadline, stop, cancelled)?;
                if let Some(checkpoint) = &continuous_progress {
                    checkpoint.check()?;
                }
                live_cpu.map_or(Ok(()), ScopedWorkerCpu::checkpoint)
            };
            let result = match arithmetic_facts {
                None => match w1_rejection_cache {
                    Some(cache) => {
                        work_rejection::verify(packet, cache, &mut checkpoint, observation)
                    }
                    None => WorkCheckedPacket::verify_with_progress(packet, &mut checkpoint),
                },
                Some(facts) => {
                    if let Some(record) = observation {
                        record.work_arithmetic(PublicArithmeticWorkObservation::started(facts));
                    }
                    let mut actual = trnm_crypto_primitives::pon_work::arithmetic_facts::ArithmeticObservation::default();
                    let result = WorkCheckedPacket::verify_with_arithmetic_facts(
                        packet,
                        facts,
                        &mut checkpoint,
                        &mut actual,
                    );
                    if let Some(record) = observation {
                        record.work_arithmetic(PublicArithmeticWorkObservation::finished(
                            facts, actual,
                        ));
                    }
                    result
                }
            };
            let cpu = cpu.and_then(ThreadCpuStamp::finish);
            if let Some(charge) = mutation_cpu {
                charge.full_work_ns.set(cpu);
                charge
                    .unavailable
                    .set(charge.unavailable.get() || cpu.is_none());
                if cpu.is_none() {
                    charge.workers.unknown();
                }
            }
            if let Some(record) = observation {
                record.work_finished(cpu, result.is_ok());
            }
            let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
            m.work_ns = m.work_ns.saturating_add(elapsed_ns(start));
            m.work_finished += 1;
            if result.is_err() {
                m.work_failed += 1;
            }
            drop(m);
            // W1 alone grants no completion priority. The original native
            // owner signals its full parent/task/State/output relation through
            // this same operation's checkpoint at the precommit boundary.
            result
        },
        &ExecutionControl::new(
            &|_| {
                task_alive(deadline, stop, cancelled)?;
                if let Some(checkpoint) = &continuous_progress {
                    checkpoint.check()?;
                }
                live_cpu.map_or(Ok(()), ScopedWorkerCpu::checkpoint)
            },
            mutation_cpu.map_or(&() as &dyn ExecutionWorkerAccounting, |cpu| &cpu.workers),
        ),
        super::SubmitDispatchContext {
            observation,
            packet_settings: None,
            public_proof_before_unowned_task: true,
            termination_cpu: live_cpu
                .and_then(|cpu| cpu.live.as_ref())
                .map(|live| ServiceMutationCpuCheckpoint::from_actual_live(live.clone()))
                .as_ref(),
        },
    )
}

fn public_dispatch<'a>(
    node: &Mutex<Node>,
    request: impl Into<DecodedTaskBody<'a>>,
    deadline: Instant,
    stop: &AtomicBool,
    cancelled: &AtomicBool,
    metrics: &Mutex<PublicMetrics>,
    observation: PublicDispatchObservation<'_>,
) -> Result<Value> {
    let request = match request.into() {
        DecodedTaskBody::CanonicalSubmit(packet) => {
            return public_dispatch_submit(
                node,
                SubmitPacketText::Canonical(packet),
                deadline,
                stop,
                cancelled,
                metrics,
                observation,
            );
        }
        DecodedTaskBody::Owned(Request::Submit { packet }) => {
            return public_dispatch_submit(
                node,
                SubmitPacketText::Owned(packet),
                deadline,
                stop,
                cancelled,
                metrics,
                observation,
            );
        }
        DecodedTaskBody::Owned(request) => request,
    };
    let PublicDispatchObservation {
        observation,
        mutation_cpu,
        ..
    } = observation;
    if matches!(
        &request,
        Request::GrowthSubmitV1 { .. }
            | Request::GrowthPacketStatusV1 { .. }
            | Request::GrowthHeadV1
    ) {
        return growth::dispatch(
            node,
            request,
            deadline,
            stop,
            cancelled,
            metrics,
            observation,
            mutation_cpu,
        );
    }
    let live_cpu = mutation_cpu.map(|cpu| &cpu.workers);
    let mut progress = |steps: u64| {
        task_alive(deadline, stop, cancelled)?;
        if let Some(cpu) = live_cpu {
            cpu.checkpoint()?;
        }
        ensure(steps <= MAX_HISTORY_STEPS, "PUBLIC_HISTORY_STEPS")
    };
    match request {
        Request::Submit { .. } => unreachable!("Submit dispatched above"),
        Request::GrowthSubmitV1 { .. }
        | Request::GrowthPacketStatusV1 { .. }
        | Request::GrowthHeadV1 => unreachable!("growth dispatched above"),
        Request::Head => {
            let owner = lock_owner(node, &mut progress)?;
            owner.public_head_metadata()
        }
        Request::History { tip, after } => history_response::read(node, tip, after, &mut progress),
        Request::PoolSubmitBundle {
            pool_context,
            transactions,
        } => {
            progress(0)?;
            let mut owner = lock_owner(node, &mut progress)?;
            // The canonical body guard already capped the vector before serde allocation.
            let raws = transactions
                .iter()
                .map(|text| hex::decode(text).map_err(|_| "PUBLIC_POOL_RAW".into()))
                .collect::<Result<Vec<_>>>()?;
            let continuous_progress = if owner.is_continuous() {
                let measurement =
                    mutation_cpu.ok_or("OWNER_CONTINUOUS_ORIGINAL_PUBLIC_CPU_REQUIRED")?;
                let live = measurement
                    .workers
                    .live
                    .as_ref()
                    .ok_or("OWNER_CONTINUOUS_ORIGINAL_PUBLIC_CPU_REQUIRED")?;
                let scope = owner.begin_continuous_public_pool_scope(
                    &raws,
                    crate::digest(&pool_context)?,
                    ServiceMutationCpuCheckpoint::from_actual_live(live.clone()),
                )?;
                let checkpoint = scope.as_ref().map(|scope| scope.checkpoint()).transpose()?;
                *measurement.continuous_scope.borrow_mut() = scope;
                if checkpoint.is_some() {
                    owner.check_continuous_public_pool_binding()?;
                }
                checkpoint
            } else {
                None
            };
            let snapshot = owner.pool_status_snapshot()?;
            ensure(pool_context == snapshot.context, "PUBLIC_POOL_CONTEXT")?;
            // Check again before starting the nonpreemptive mutable native stage.
            progress(0)?;
            let start = Instant::now();
            metrics
                .lock()
                .map_err(|_| "PUBLIC_METRICS")?
                .pool_submit_started += 1;
            let outcome = owner.pool_submit_bundle_with_control(
                raws,
                &ExecutionControl::new(
                    &|_| {
                        task_alive(deadline, stop, cancelled)?;
                        live_cpu.map_or(Ok(()), ScopedWorkerCpu::checkpoint)?;
                        continuous_progress
                            .as_ref()
                            .map_or(Ok(()), |checkpoint| checkpoint.check())
                    },
                    mutation_cpu.map_or(&() as &dyn ExecutionWorkerAccounting, |cpu| &cpu.workers),
                ),
            );
            let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
            m.pool_submit_finished += 1;
            m.pool_submit_ns = m.pool_submit_ns.saturating_add(elapsed_ns(start));
            if outcome.is_err() {
                m.pool_submit_failed += 1;
            }
            drop(m);
            let receipt = outcome?;
            Ok(
                json!({"pool_context":pool_context,"receipt":receipt,"adoption_authority":false,
                "reward_authority":false,"exact_inclusion_proof":false,"public_network_ready":false}),
            )
        }
        Request::PoolStatus => {
            let owner = lock_owner(node, &mut progress)?;
            let snapshot = owner.pool_status_snapshot()?;
            ensure(
                snapshot.groups.len() <= 256
                    && snapshot.retained_records <= 256
                    && snapshot.retained_bytes <= 524288,
                "PUBLIC_POOL_SNAPSHOT_BOUND",
            )?;
            let mut counts = [0usize; 4];
            for group in &snapshot.groups {
                ensure(
                    group.reason.len() <= 128 && group.digests.len() <= 16,
                    "PUBLIC_POOL_SNAPSHOT_BOUND",
                )?;
                let index = match group.state {
                    crate::PoolState::Queued => 0,
                    crate::PoolState::SequenceConsumed => 1,
                    crate::PoolState::Expired => 2,
                    crate::PoolState::Blocked => 3,
                };
                counts[index] += 1;
            }
            progress(0)?;
            Ok(
                json!({"schema":"public-pool-scalar-snapshot-v3","profile":snapshot.profile,"context":snapshot.context,
                "parent":snapshot.parent,"generation":snapshot.generation,"checked_parent":snapshot.checked_parent,
                "checked_generation":snapshot.checked_generation,"classification_current":snapshot.classification_current,
                "retained_records":snapshot.retained_records,"retained_bytes":snapshot.retained_bytes,
                "local_removals":snapshot.local_removals,"gc":snapshot.gc,"queued_groups":counts[0],"sequence_consumed_groups":counts[1],
                "expired_groups":counts[2],"blocked_groups":counts[3],
                "classification_scope":"last local branch-relative classification; sequence consumed is not exact inclusion",
                "snapshot_does_not_reconcile":true,"adoption_authority":false,"reward_authority":false,
                "exact_inclusion_proof":false,"public_network_ready":false}),
            )
        }
    }
}

/// Dedicated successor. No authentication roster or durable guest operation table.
/// A finite engineering service; global saturation can still deny honest callers.
pub fn serve_public_protected_v3(
    listener: TcpListener,
    node: Arc<Mutex<Node>>,
    lifetime: Duration,
    stop: Arc<AtomicBool>,
    server: PublicServer,
) -> Result<PublicMetrics> {
    serve_public_protected_v3_with_metrics(
        listener,
        node,
        lifetime,
        stop,
        server,
        Arc::new(Mutex::new(PublicMetrics::default())),
    )
}

/// Trusted local observer only. Holding or modifying its mutex can affect this
/// process; these counters never authorize a guest or prove an economic bound.
pub fn serve_public_protected_v3_with_metrics(
    listener: TcpListener,
    node: Arc<Mutex<Node>>,
    lifetime: Duration,
    stop: Arc<AtomicBool>,
    server: PublicServer,
    metrics: Arc<Mutex<PublicMetrics>>,
) -> Result<PublicMetrics> {
    serve_public_protected_v3_inner(listener, node, lifetime, stop, server, (metrics, None))
}

/// Optional trusted local measurements, bounded by observer capacity. Never guest
/// authority. Default service paths do not allocate optional records. R5 mutation
/// admission uses mandatory checked thread clocks independently of capture.
pub fn serve_public_protected_v3_with_request_observer(
    listener: TcpListener,
    node: Arc<Mutex<Node>>,
    lifetime: Duration,
    stop: Arc<AtomicBool>,
    server: PublicServer,
    metrics: Arc<Mutex<PublicMetrics>>,
    observer: PublicRequestObserver,
) -> Result<PublicMetrics> {
    serve_public_protected_v3_inner(
        listener,
        node,
        lifetime,
        stop,
        server,
        (metrics, Some(observer)),
    )
}

// One ordinary Node's existing durable SQLite metadata owns the crash
// fence. Unlike a service result, Drop also runs on a local error/unwind.
// The already-active row is never cleared unless *all* original workers
// joined, settlement is complete and the last listener closes normally.
// Continuous mode retains its original authenticated owner/journal instead.
struct OrdinaryPublicServiceCrashFence {
    node: Arc<Mutex<Node>>,
    ordinary: bool,
    finished: bool,
}
impl OrdinaryPublicServiceCrashFence {
    fn begin(node: Arc<Mutex<Node>>, startup_deadline: Instant, stop: &AtomicBool) -> Result<Self> {
        // This is the same original startup attempt as profile validation.
        // Contention after that first owner scope must not become an unbounded
        // mutex wait or publish a new durable epoch after cancellation.
        let mut progress = |_: u64| public_startup_alive(startup_deadline, stop);
        let mut owner = lock_owner(&node, &mut progress)?;
        let ordinary = owner.begin_ordinary_public_service_epoch()?;
        drop(owner);
        Ok(Self {
            node,
            ordinary,
            finished: false,
        })
    }

    fn complete(&mut self, clean: bool) -> Result<()> {
        if self.ordinary {
            self.node
                .lock()
                .map_err(|_| "PUBLIC_OWNER")?
                .finish_ordinary_public_service_epoch(clean)?;
        }
        self.finished = true;
        Ok(())
    }
}
impl Drop for OrdinaryPublicServiceCrashFence {
    fn drop(&mut self) {
        if self.ordinary && !self.finished {
            // A poisoned owner cannot silently revoke an unknown active
            // service. The durable active marker was committed BEFORE workers.
            let mut owner = self
                .node
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            owner.mark_ordinary_public_service_epoch_unknown();
        }
    }
}

fn public_startup_alive(deadline: Instant, stop: &AtomicBool) -> Result<()> {
    ensure(
        !stop.load(Ordering::Acquire) && Instant::now() < deadline,
        "PUBLIC_STARTUP_DEADLINE",
    )
}

fn serve_public_protected_v3_inner(
    listener: TcpListener,
    node: Arc<Mutex<Node>>,
    lifetime: Duration,
    stop: Arc<AtomicBool>,
    mut server: PublicServer,
    observations: (Arc<Mutex<PublicMetrics>>, Option<PublicRequestObserver>),
) -> Result<PublicMetrics> {
    let (metrics, observer) = observations;
    ensure(
        lifetime > Duration::ZERO && lifetime <= Duration::from_secs(MAX_SERVICE_SECONDS),
        "PUBLIC_LIFETIME",
    )?;
    // This guard must be in the exported library service itself, not only the
    // CLI. Direct embedders with a wildcard/nonloopback listener cannot bypass
    // the one fixed kernel parent by avoiding binary argument parsing.
    let host_kernel = crate::host_kernel_parent::require_for_listener(listener.local_addr()?)?;
    listener.set_nonblocking(true)?;
    let startup_deadline = Instant::now() + Duration::from_millis(WORK_MS);
    let intake = server.listener_intake()?;
    // Reserve the existing whole-service slot before waiting for the Node or
    // allocating its queues. A fifth listener cannot contend with an admitted
    // service's profile/State work before discovering that its domain is full.
    // RAII returns this slot on every pre-worker error; no new budget is made.
    let _listener_permit =
        BufferPermit::try_acquire(intake.listeners.clone(), 1, MAX_LISTENERS_PER_CPU_DOMAIN)?
            .ok_or_else(|| crate::Error::from("PUBLIC_LISTENER_DOMAIN_CAPACITY"))?;
    let settings = {
        let mut progress = |_: u64| public_startup_alive(startup_deadline, &stop);
        let mut owner = lock_owner(&node, &mut progress)?;
        owner.require_continuous_public_authentication(server.identity.is_pq())?;
        if server.identity.is_pq() {
            owner.require_pq_history_transport()?;
        } else {
            owner.require_classical_network_profile()?;
        }
        if server.native_growth {
            owner.growth_head_observation_with_progress(&|_| {
                public_startup_alive(startup_deadline, &stop)
            })?;
            ensure(!owner.is_continuous(), "PUBLIC_GROWTH_OWNER")?;
        } else if !owner.is_continuous() && !server.identity.is_pq() {
            owner.pool_status_snapshot()?;
        } // Never enable a pool from the guest listener.
        progress(0)?;
        // The first trusted service binds this actual Node owner. A second
        // independent PublicServer cannot mint new CPU or intake budgets.
        owner.bind_public_service_cpu_domain(&server.mutation_cpu_domain())?;
        owner.settings().clone()
    };
    server.install_default_w1_rejection_cache()?;
    let end = Instant::now() + lifetime;
    let (proof_tx, proof_rx) = mpsc::sync_channel::<Task>(2);
    let (read_tx, read_rx) = mpsc::sync_channel::<Task>(2);
    let proof_dequeues = QueueDequeueGeneration::default();
    let read_dequeues = QueueDequeueGeneration::default();
    let proof_rx = Arc::new(Mutex::new(proof_rx));
    let read_rx = Arc::new(Mutex::new(read_rx));
    let (finished_tx, finished_rx) = mpsc::sync_channel::<Finished>(8);
    let mut connections = BTreeMap::<u64, Connection>::new();
    let mut next_id = 0u64;
    let mut spent = Spent::new();
    let body_pool = intake.body_pool.clone();
    let output_pool = intake.output_pool.clone();
    let mutating_grants = intake.mutating_grants.clone();
    let read_grants = intake.read_grants.clone();
    // Persistent local crash fence before the first V3 worker starts. This
    // is a single metadata row in the original Node store, not a parallel
    // per-request or reward journal. A previously unclean plain-Node process
    // cannot reset CPU debt by opening a new PublicServer/process.
    let mut epoch_fence =
        OrdinaryPublicServiceCrashFence::begin(node.clone(), startup_deadline, &stop)?;
    let mut next_pending_order = 0u64;
    let mut last_cleanup = Instant::now();
    let mut last_kernel_check = Instant::now();
    thread::scope(|scope| -> Result<()> {
        let mut workers = Vec::new();
        let reactor_thread = thread::current();
        for index in 0..3 {
            let queue = if index < 2 {
                proof_rx.clone()
            } else {
                read_rx.clone()
            };
            let dequeues = if index < 2 {
                &proof_dequeues
            } else {
                &read_dequeues
            };
            let finished = finished_tx.clone();
            let node = node.clone();
            let metrics = metrics.clone();
            let stop = stop.clone();
            let output_pool = output_pool.clone();
            let server = &server;
            let settings = &settings;
            let kernel_for_worker = host_kernel.as_ref();
            let reactor_thread = reactor_thread.clone();
            workers.push(scope.spawn(move || -> Result<()> {
                let _queue_worker = dequeues.worker_scope(&reactor_thread);
                loop {
                    // Its drop is last in this iteration, after the dequeued
                    // Task, scoped native work, CPU settlement and output handoff.
                    // It measures this request's worker return, not process exit.
                    let mut _worker_observation = None;
                    // Retain FIFO admission order while an already-dequeued
                    // task awaits CPU. Release before any native dispatch. The
                    // separate read queue and active workers remain independent.
                    let mut dequeue_order = Some(queue.lock().map_err(|_| "PUBLIC_QUEUE")?);
                    // Wake on the bounded queue while retaining the original
                    // one-millisecond stop/deadline poll and FIFO CPU admission.
                    let task = dequeue_order
                        .as_ref()
                        .unwrap()
                        .recv_timeout(Duration::from_millis(1));
                    match task {
                        Ok(mut task) => {
                            // recv has released capacity. Publish before any
                            // observation, CPU wait, native work or early exit.
                            dequeues.dequeued(&reactor_thread);
                            _worker_observation = task
                                .observation
                                .as_ref()
                                .and_then(TaskObservation::worker_scope);
                            metrics.lock().map_err(|_| "PUBLIC_METRICS")?.tasks_dequeued += 1;
                            let alive = task_alive(task.deadline, &stop, &task.cancelled);
                            if let Some(record) = &task.observation {
                                record.queue_finished(&alive);
                            }
                            if alive.is_err() {
                                let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
                                m.tasks_skipped_before_dispatch += 1;
                                if task.cancelled.load(Ordering::Acquire) {
                                    m.abandoned_tasks += 1;
                                }
                                continue;
                            }
                            let response_max = pq_identity::response_maximum_for(
                                task.cookie.op,
                                server.identity.is_pq(),
                            );
                            let permit = BufferPermit::acquire(
                                output_pool.clone(),
                                response_max * 4,
                                if matches!(task.cookie.op, 2 | 5 | 8) {
                                    MAX_OUTPUT_BYTES
                                } else {
                                    MAX_OUTPUT_BYTES - CONTROL_OUTPUT_RESERVE
                                },
                            );
                            let mut accounting = None;
                            let mut read_cpu = None;
                            let mut dispatch_started = false;
                            let mut refusal_frame_maximum = None;
                            let (permit, outcome) = match permit {
                                Ok(permit) => {
                                    let cpu_permit = if mutating_operation(task.cookie.op) {
                                        super::observe_submit_phase(
                                            task.observation.as_ref(),
                                            SubmitPhase::CpuWait,
                                            || {
                                                PaidMutationCpuPermit::acquire_before(
                                                    server,
                                                    &metrics,
                                                    task.deadline.min(end),
                                                    &stop,
                                                    &task.cancelled,
                                                )
                                                .map(Some)
                                            },
                                        )
                                    } else {
                                        Ok(None)
                                    };
                                    drop(dequeue_order.take());
                                    let outcome = match cpu_permit {
                                        Err(e) => Err(e),
                                        Ok(cpu_permit) => {
                                            if let Some(record) = &task.observation {
                                                record.dispatch_started();
                                            }
                                            dispatch_started = true;
                                            if cpu_permit.is_none() {
                                                read_cpu = task
                                                    .observation
                                                    .as_ref()
                                                    .and_then(|_| ThreadCpuStamp::start());
                                            }
                                            let measurement = MutationCpuMeasurement::for_permit(
                                                cpu_permit.as_ref(),
                                            );
                                            #[cfg(test)]
                                            measurement.workers.fail_next_finish.store(
                                                server
                                                    .fail_next_worker_cpu_finish
                                                    .swap(false, Ordering::AcqRel),
                                                Ordering::Release,
                                            );
                                            // The same original CPU reservation covers
                                            // bounded body authentication/decoding,
                                            // native dispatch and response signing.
                                            // Socket reads/writes and queue waits remain
                                            // outside this worker-thread interval.
                                            let mutation_cpu =
                                                cpu_permit.as_ref().map(|_| &measurement);
                                            let outcome = (|| {
                                                if let Some(permit) = cpu_permit.as_ref() {
                                                    permit.live.bind_public_request(
                                                        task.deadline.min(end),
                                                        stop.clone(),
                                                        task.cancelled.clone(),
                                                    )?;
                                                }
                                                // Recheck this worker's own kernel
                                                // cgroup after its original FIFO wait.
                                                kernel_for_worker
                                                    .map_or(Ok(()), |kernel| kernel.verify())?;
                                                task_alive(task.deadline, &stop, &task.cancelled)?;
                                                if let Some(cpu) = mutation_cpu {
                                                    cpu.workers.checkpoint()?;
                                                }
                                                let decoded = super::observe_submit_phase(
                                                    task.observation.as_ref(),
                                                    SubmitPhase::BodyDecode,
                                                    || {
                                                        decode_task_body(
                                                            &task,
                                                            server,
                                                            settings,
                                                            mutation_cpu,
                                                        )
                                                    },
                                                );
                                                if decoded.is_err() {
                                                    metrics
                                                        .lock()
                                                        .map_err(|_| "PUBLIC_METRICS")?
                                                        .parse_refusals += 1;
                                                }
                                                let request = decoded?;
                                                task_alive(task.deadline, &stop, &task.cancelled)?;
                                                if let Some(cpu) = mutation_cpu {
                                                    cpu.workers.checkpoint()?;
                                                }
                                                public_dispatch(
                                                    &node,
                                                    request,
                                                    task.deadline,
                                                    &stop,
                                                    &task.cancelled,
                                                    &metrics,
                                                    PublicDispatchObservation {
                                                        observation: task.observation.as_ref(),
                                                        mutation_cpu,
                                                        arithmetic_facts: server
                                                            .arithmetic_facts
                                                            .as_ref(),
                                                        w1_rejection_cache: server
                                                            .w1_rejection_cache
                                                            .as_ref(),
                                                    },
                                                )
                                            })(
                                            );
                                            // Releasing the bounded raw body also belongs
                                            // to the same actual owner CPU interval.
                                            drop(std::mem::take(&mut task.raw_body));
                                            accounting =
                                                cpu_permit.map(|permit| (permit, measurement));
                                            outcome
                                        }
                                    };
                                    // Accounting failure after native dispatch never rewrites outcome.
                                    (Some(permit), outcome)
                                }
                                Err(e) => {
                                    // A failed large-response reservation grants no
                                    // native dispatch or unaccounted signed output.
                                    // Only the exact local capacity refusal may use
                                    // a small part of the same original output pool.
                                    if e.kind() == crate::ErrorKind::Capacity
                                        && e.is(crate::ErrorCode::PublicBufferCapacity)
                                    {
                                        let maximum = if server.identity.is_pq() {
                                            PQ_REFUSAL_FRAME
                                        } else {
                                            CLASSICAL_REFUSAL_FRAME
                                        };
                                        refusal_frame_maximum = Some(maximum);
                                        match BufferPermit::acquire(
                                            output_pool.clone(),
                                            maximum * 4,
                                            MAX_OUTPUT_BYTES - CONTROL_OUTPUT_RESERVE
                                                + REFUSAL_OUTPUT_HEADROOM,
                                        ) {
                                            Ok(permit) => {
                                                metrics
                                                    .lock()
                                                    .map_err(|_| "PUBLIC_METRICS")?
                                                    .output_refusal_reservations += 1;
                                                (Some(permit), Err(e))
                                            }
                                            Err(error) => (None, Err(error)),
                                        }
                                    } else {
                                        (None, Err(e))
                                    }
                                }
                            };
                            let reserved = *output_pool.lock().map_err(|_| "PUBLIC_BUFFER_POOL")?;
                            let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
                            m.peak_output_reserved_bytes =
                                m.peak_output_reserved_bytes.max(reserved);
                            if outcome.is_ok() {
                                match task.cookie.op {
                                    1 | 6 => m.completed_submit += 1,
                                    4 => m.completed_pool_submit += 1,
                                    5 => m.completed_pool_status += 1,
                                    _ => m.completed_read += 1,
                                }
                            } else if mutating_operation(task.cookie.op) {
                                m.executor_refusals += 1;
                            }
                            drop(m);
                            let accepted = outcome.is_ok();
                            if let (Some(record), Err(error)) = (&task.observation, &outcome) {
                                record.dispatch_error(error);
                            }
                            let response_progress =
                                || task_alive(task.deadline.min(end), &stop, &task.cancelled);
                            let bytes = if response_progress().is_err() {
                                // Release the bounded native result before settling
                                // the original worker CPU interval. A completed
                                // native success remains success in the observation.
                                drop(outcome);
                                None
                            } else if permit.is_none() {
                                // No serialization, signature, or response bytes
                                // without a live reservation. The reactor closes
                                // this local refusal and retains no validity fact.
                                drop(outcome);
                                Some(Err(crate::Error::new(
                                    crate::ErrorCode::PublicBufferCapacity,
                                )))
                            } else {
                                // Output memory was reserved before admission. Keep
                                // the CPU permit until this bounded signed response
                                // has been built, including refusal/error responses.
                                let response_cpu =
                                    accounting.as_ref().and_then(|_| ThreadCpuStamp::start());
                                let bytes = super::observe_submit_phase(
                                    task.observation.as_ref(),
                                    SubmitPhase::ResponseEncoding,
                                    || {
                                        let bytes = response(
                                            server,
                                            settings,
                                            &task.cookie,
                                            outcome,
                                            &response_progress,
                                        )?;
                                        if let Some(maximum) = refusal_frame_maximum {
                                            ensure(bytes.len() <= maximum, "PUBLIC_OUTPUT_LIMIT")?;
                                        }
                                        Ok(bytes)
                                    },
                                );
                                // Fault injection cannot skip the actual signing work.
                                #[cfg(test)]
                                let bytes = if server.fail_next_output.swap(false, Ordering::AcqRel)
                                {
                                    Err("TEST_OUTPUT_SERIALIZATION_FAILURE".into())
                                } else {
                                    bytes
                                };
                                let bytes = if response_progress().is_ok() {
                                    Some(bytes)
                                } else {
                                    // Expiry/cancellation during response work is
                                    // abandonment, not an output serialization
                                    // failure. Drop any materialized bytes inside
                                    // this same worker CPU interval.
                                    drop(bytes);
                                    None
                                };
                                if let Some((_, measurement)) = &accounting {
                                    measurement.record_phase(
                                        &measurement.response_ns,
                                        response_cpu.and_then(ThreadCpuStamp::finish),
                                    );
                                }
                                bytes
                            };
                            let id = task.id;
                            let observation = task.observation.take();
                            // Keep response/dispatch observation alive, but destroy
                            // the remaining task-owned cookie, body and permits
                            // before the original owner CPU interval is settled.
                            drop(task);
                            let permit = if bytes.is_some() {
                                permit
                            } else {
                                // An abandoned response has no remaining output
                                // owner; release its reservation before settlement
                                // and before closing the retained task observation.
                                drop(permit);
                                None
                            };
                            // Unknown accounting latches future mutation but never
                            // rewrites a completed native outcome or signed ACK.
                            let cpu = match accounting {
                                Some((permit, measurement)) => permit.finish_observed(
                                    &measurement,
                                    server,
                                    &metrics,
                                    observation.as_ref(),
                                ),
                                None => read_cpu.and_then(ThreadCpuStamp::finish),
                            };
                            if dispatch_started {
                                if let Some(record) = &observation {
                                    record.dispatch_finished(cpu, accepted);
                                }
                            }
                            let Some(bytes) = bytes else {
                                metrics
                                    .lock()
                                    .map_err(|_| "PUBLIC_METRICS")?
                                    .abandoned_tasks += 1;
                                continue;
                            };
                            if finished
                                .send(Finished {
                                    permit,
                                    id,
                                    bytes,
                                    _observation: observation,
                                })
                                .is_err()
                            {
                                return Ok(());
                            }
                            reactor_thread.unpark();
                        }
                        Err(RecvTimeoutError::Timeout) => {
                            drop(dequeue_order);
                            if stop.load(Ordering::Acquire) || Instant::now() >= end {
                                return Ok(());
                            }
                        }
                        Err(RecvTimeoutError::Disconnected) => return Ok(()),
                    }
                }
            }));
        }
        let outcome = (|| -> Result<()> {
            while !stop.load(Ordering::Acquire) && Instant::now() < end {
                let mut made_progress = false;
                if let Some(budget) = host_kernel.as_ref() {
                    if last_kernel_check.elapsed() >= Duration::from_millis(50) {
                        budget.verify()?;
                        last_kernel_check = Instant::now();
                    }
                }
                if last_cleanup.elapsed() >= Duration::from_millis(20) {
                    spent.cleanup(server.tick()?);
                    metrics.lock().map_err(|_| "PUBLIC_METRICS")?.cleanup_scans += 1;
                    last_cleanup = Instant::now();
                }
                for _ in 0..8 {
                    match listener.accept() {
                        Ok((socket, peer)) => {
                            made_progress = true;
                            let accepted_at = Instant::now();
                            let mut accepted = AcceptedConnection {
                                socket,
                                intake_lease: None,
                                connection_permit: None,
                                observation: observer
                                    .as_ref()
                                    .and_then(|capture| capture.connection_at(accepted_at)),
                            };
                            let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
                            m.accepted_connections += 1;
                            accepted.connection_permit = BufferPermit::try_acquire(
                                intake.connections.clone(),
                                1,
                                MAX_CONNECTIONS,
                            )?;
                            if accepted.connection_permit.is_none() {
                                m.capacity_refusals += 1;
                                if intake.cancel_idle_unpaid_under_pressure(Instant::now())? {
                                    m.unpaid_pressure_cancel_requests += 1;
                                }
                                if let Some(record) = &accepted.observation {
                                    record.terminal("capacity");
                                }
                                continue;
                            }
                            let connection =
                                accepted.into_connection(peer, &mut next_id, &intake)?;
                            connections.insert(next_id, connection);
                            m.peak_connections = m.peak_connections.max(connections.len());
                        }
                        Err(e) if e.kind() == std::io::ErrorKind::WouldBlock => break,
                        Err(e) => return Err(e.into()),
                    }
                }
                for _ in 0..8 {
                    match finished_rx.try_recv() {
                        Ok(done) => {
                            made_progress = true;
                            apply_finished_connection(
                                &mut connections,
                                done,
                                &metrics,
                                Instant::now(),
                                end,
                                &stop,
                            )?;
                        }
                        Err(TryRecvError::Empty) => break,
                        Err(TryRecvError::Disconnected) => return Err("PUBLIC_WORKERS_GONE".into()),
                    }
                }
                let heads = PendingHeads::collect(&connections, Instant::now());
                let mut remove = Vec::new();
                for (id, conn) in &mut connections {
                    if conn
                        .intake_lease
                        .as_ref()
                        .is_some_and(ConnectionLease::pressure_cancelled)
                    {
                        remove.push(*id);
                        continue;
                    }
                    if Instant::now() >= conn.deadline {
                        let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
                        m.expired_connections += 1;
                        close_pending(&mut m, conn.stage.pending());
                        *m.expired_phase_counts
                            .entry(conn.stage.phase().into())
                            .or_default() += 1;
                        if let Some(record) = &conn.observation {
                            record.terminal_error(
                                conn.stage.phase(),
                                &"PUBLIC_REQUEST_DEADLINE".into(),
                            );
                        }
                        remove.push(*id);
                        continue;
                    }
                    let current = std::mem::replace(&mut conn.stage, Stage::Await);
                    let progress_before = current.progress_key();
                    let phase = current.phase();
                    let pending_before = current.pending();
                    let advanced = (|| -> Result<Stage> {
                        match current {
                            Stage::Hello(mut bytes) => {
                                let before = bytes.len();
                                let complete = read_available_observed(
                                    &mut conn.socket,
                                    &mut bytes,
                                    HELLO_BYTES,
                                    conn.observation.as_ref(),
                                    0,
                                )?;
                                let lease = conn
                                    .intake_lease
                                    .as_ref()
                                    .ok_or("PUBLIC_INTAKE_UNAVAILABLE")?;
                                if complete {
                                    lease.protect()?;
                                } else {
                                    if bytes.len() > before {
                                        lease.waiting_for_input(Instant::now())?;
                                    }
                                    return Ok(Stage::Hello(bytes));
                                }
                                let hello = Hello::parse_for(&bytes, server.identity.is_pq())?;
                                ensure(
                                    server.operation_allowed(hello.op),
                                    "PUBLIC_OPERATION_PROFILE",
                                )?;
                                if let Some(record) = &conn.observation {
                                    record.request(hello.op, hello.digest);
                                }
                                let pending = PendingOrder::next(&mut next_pending_order)?;
                                if let Some(record) = &conn.observation {
                                    record.pending_started(false, pending.entered_at);
                                }
                                metrics
                                    .lock()
                                    .map_err(|_| "PUBLIC_METRICS")?
                                    .pending_challenge_entered += 1;
                                Ok(Stage::WaitChallenge { hello, pending })
                            }
                            Stage::WaitChallenge { hello, pending } => {
                                pending_alive(conn, &stop, phase)?;
                                if !heads.is_head(PendingKind::Challenge, hello.op, *id)
                                    || !intake.try_challenge(hello.op, Instant::now())?
                                {
                                    return Ok(Stage::WaitChallenge { hello, pending });
                                }
                                let cookie = server.cookie(&settings, hello, conn.peer)?;
                                let frame = framed(
                                    serde_json::to_vec(&cookie)?,
                                    pq_identity::challenge_maximum(server.identity.is_pq()),
                                )?;
                                metrics
                                    .lock()
                                    .map_err(|_| "PUBLIC_METRICS")?
                                    .issued_challenges += 1;
                                {
                                    let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
                                    m.pending_challenge_granted += 1;
                                    m.pending_challenge_wait_ns = m
                                        .pending_challenge_wait_ns
                                        .saturating_add(elapsed_ns(pending.entered_at));
                                }
                                conn.deadline = conn
                                    .total_deadline
                                    .min(Instant::now() + Duration::from_millis(CHALLENGE_MS));
                                if let Some(record) = &conn.observation {
                                    record.pending_granted(false);
                                }
                                Ok(Stage::Challenge {
                                    cookie,
                                    bytes: frame,
                                    cursor: 0,
                                })
                            }
                            Stage::Challenge {
                                cookie,
                                bytes,
                                mut cursor,
                            } => {
                                if write_available_observed(
                                    &mut conn.socket,
                                    &bytes,
                                    &mut cursor,
                                    conn.observation.as_ref(),
                                    1,
                                )? {
                                    conn.deadline = conn.total_deadline.min(
                                        server.started
                                            + Duration::from_millis(cookie.expires_tick_ms),
                                    );
                                    conn.intake_lease
                                        .as_ref()
                                        .ok_or("PUBLIC_INTAKE_UNAVAILABLE")?
                                        .waiting_for_input(Instant::now())?;
                                    Ok(Stage::Solution {
                                        cookie,
                                        bytes: Vec::with_capacity(pq_identity::solution_bytes(
                                            server.identity.is_pq(),
                                        )),
                                    })
                                } else {
                                    Ok(Stage::Challenge {
                                        cookie,
                                        bytes,
                                        cursor,
                                    })
                                }
                            }
                            Stage::Solution { cookie, mut bytes } => {
                                let before = bytes.len();
                                let complete = read_available_observed(
                                    &mut conn.socket,
                                    &mut bytes,
                                    pq_identity::solution_bytes(server.identity.is_pq()),
                                    conn.observation.as_ref(),
                                    2,
                                )?;
                                let lease = conn
                                    .intake_lease
                                    .as_ref()
                                    .ok_or("PUBLIC_INTAKE_UNAVAILABLE")?;
                                if complete {
                                    // Protect before validation; failures are still closed
                                    // by this reactor and never gain a paid lane or body.
                                    lease.protect()?;
                                } else {
                                    if bytes.len() > before {
                                        lease.waiting_for_input(Instant::now())?;
                                    }
                                    return Ok(Stage::Solution { cookie, bytes });
                                }
                                server.validate(&cookie, &settings, true)?;
                                ensure(
                                    bytes[..4]
                                        == *pq_identity::solution_magic(server.identity.is_pq()),
                                    "PUBLIC_SOLUTION",
                                )?;
                                // The owned Cookie is immutable for this validation stage.
                                // Keep the original magic refusal before serializing its id.
                                let cookie_id = cookie.id()?;
                                ensure(bytes[4..36] == cookie_id, "PUBLIC_SOLUTION")?;
                                let nonce = u64::from_le_bytes(
                                    bytes[36..44].try_into().map_err(|_| "PUBLIC_SOLUTION")?,
                                );
                                if !winner(cookie_id, nonce, server.policy.bits) {
                                    metrics
                                        .lock()
                                        .map_err(|_| "PUBLIC_METRICS")?
                                        .ticket_refusals += 1;
                                    return Err("PUBLIC_TICKET_TARGET".into());
                                }
                                if let Err(error) = server.verify_caller(&cookie, nonce, &bytes) {
                                    metrics
                                        .lock()
                                        .map_err(|_| "PUBLIC_METRICS")?
                                        .signature_refusals += 1;
                                    return Err(error);
                                }
                                if let Some(observation) = &conn.observation {
                                    observation.authenticated_caller(&cookie.caller);
                                }
                                if let Err(e) =
                                    spent.reserve(cookie_id, cookie.expires_tick_ms, server.tick()?)
                                {
                                    let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
                                    if e.is(crate::ErrorCode::PublicTicketReplay) {
                                        m.replay_refusals += 1;
                                    } else {
                                        m.spent_capacity_refusals += 1;
                                    }
                                    return Err(e);
                                }
                                {
                                    let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
                                    m.peak_spent = m.peak_spent.max(spent.rows.len());
                                    m.spent_reservations += 1;
                                }
                                let pending = PendingOrder::next(&mut next_pending_order)?;
                                if let Some(record) = &conn.observation {
                                    record.pending_started(true, pending.entered_at);
                                }
                                metrics
                                    .lock()
                                    .map_err(|_| "PUBLIC_METRICS")?
                                    .pending_grant_entered += 1;
                                Ok(Stage::WaitGrant { cookie, pending })
                            }
                            Stage::WaitGrant { cookie, pending } => {
                                pending_alive(conn, &stop, phase)?;
                                if !heads.is_head(PendingKind::Grant, cookie.op, *id) {
                                    return Ok(Stage::WaitGrant { cookie, pending });
                                }
                                // This private stage already validated the immutable cookie,
                                // target, signature and spent id once. Only the original
                                // absolute expiry is checked again; polling does no crypto.
                                ensure(
                                    server.tick()? < cookie.expires_tick_ms,
                                    "PUBLIC_COOKIE_EXPIRED",
                                )?;
                                let Some((lane, permit)) =
                                    try_authenticated_paid_permits(&cookie, &intake)?
                                else {
                                    return Ok(Stage::WaitGrant { cookie, pending });
                                };
                                let frame = framed(
                                    serde_json::to_vec(
                                        &json!({"schema":pq_identity::schema(server.identity.is_pq(), "public-body-ready-v3", "public-body-ready-pq-v4"),"cookie_digest":hex::encode(cookie.id()?)}),
                                    )?,
                                    256,
                                )?;
                                pending_alive(conn, &stop, phase)?;
                                conn.permit = Some(permit);
                                conn.lane_permit = Some(Arc::new(lane));
                                {
                                    let used =
                                        *body_pool.lock().map_err(|_| "PUBLIC_BUFFER_POOL")?;
                                    let grant_pool = if mutating_operation(cookie.op) {
                                        &mutating_grants
                                    } else {
                                        &read_grants
                                    };
                                    let grants =
                                        *grant_pool.lock().map_err(|_| "PUBLIC_BUFFER_POOL")?;
                                    let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
                                    m.peak_paid_body_bytes = m.peak_paid_body_bytes.max(used);
                                    if mutating_operation(cookie.op) {
                                        m.peak_mutating_grants = m.peak_mutating_grants.max(grants);
                                    } else {
                                        m.peak_read_grants = m.peak_read_grants.max(grants);
                                    }
                                    m.pending_grant_granted += 1;
                                    m.pending_grant_wait_ns = m
                                        .pending_grant_wait_ns
                                        .saturating_add(elapsed_ns(pending.entered_at));
                                }
                                conn.deadline = conn
                                    .total_deadline
                                    .min(Instant::now() + Duration::from_millis(CHALLENGE_MS));
                                if let Some(record) = &conn.observation {
                                    record.pending_granted(true);
                                }
                                Ok(Stage::Ready {
                                    cookie,
                                    bytes: frame,
                                    cursor: 0,
                                })
                            }
                            Stage::Ready {
                                cookie,
                                bytes,
                                mut cursor,
                            } => {
                                if write_available_observed(
                                    &mut conn.socket,
                                    &bytes,
                                    &mut cursor,
                                    conn.observation.as_ref(),
                                    3,
                                )? {
                                    let len = cookie.body_len as usize;
                                    conn.deadline = conn
                                        .total_deadline
                                        .min(Instant::now() + Duration::from_millis(BODY_MS));
                                    Ok(Stage::Body {
                                        cookie,
                                        bytes: Vec::with_capacity(len),
                                    })
                                } else {
                                    Ok(Stage::Ready {
                                        cookie,
                                        bytes,
                                        cursor,
                                    })
                                }
                            }
                            Stage::Body { cookie, mut bytes } => {
                                let before = bytes.len();
                                let complete = read_available_observed(
                                    &mut conn.socket,
                                    &mut bytes,
                                    cookie.body_len as usize,
                                    conn.observation.as_ref(),
                                    4,
                                )?;
                                metrics
                                    .lock()
                                    .map_err(|_| "PUBLIC_METRICS")?
                                    .body_bytes_received += (bytes.len() - before) as u64;
                                if !complete {
                                    return Ok(Stage::Body { cookie, bytes });
                                }
                                // Only bounded socket copying occurs here. A paid
                                // mutation must own its original CPU reservation
                                // before hashing or decoding these untrusted bytes.
                                let ready_at = Instant::now();
                                let task = Task {
                                    observation: conn
                                        .observation
                                        .as_ref()
                                        .map(ConnectionObservation::task),
                                    _permit: conn.permit.take().ok_or("PUBLIC_BODY_PERMIT")?,
                                    _lane_permit: conn
                                        .lane_permit
                                        .as_ref()
                                        .ok_or("PUBLIC_LANE_PERMIT")?
                                        .clone(),
                                    id: conn.id,
                                    cookie,
                                    raw_body: bytes,
                                    ready_at,
                                    backpressure_seen: false,
                                    last_full_generation: None,
                                    deadline: conn
                                        .total_deadline
                                        .min(ready_at + Duration::from_millis(WORK_MS)),
                                    cancelled: conn.cancelled.clone(),
                                };
                                if let Some(record) = &task.observation {
                                    record.queue_started(ready_at);
                                }
                                conn.deadline = task.deadline;
                                Ok(Stage::Enqueue(Box::new(task)))
                            }
                            Stage::Enqueue(task) => {
                                task_alive(task.deadline, &stop, &task.cancelled)?;
                                if let Err(error) = caller_write_half_alive(
                                    &conn.socket,
                                    &conn.cancelled,
                                    &metrics,
                                    conn.observation.as_ref(),
                                    phase,
                                ) {
                                    if !error.is(crate::ErrorCode::PublicTrailingInput) {
                                        metrics
                                            .lock()
                                            .map_err(|_| "PUBLIC_METRICS")?
                                            .disconnected_before_enqueue += 1;
                                    }
                                    return Err(error);
                                }
                                let (sender, dequeues) = if mutating_operation(task.cookie.op) {
                                    (&proof_tx, &proof_dequeues)
                                } else {
                                    (&read_tx, &read_dequeues)
                                };
                                enqueue_paid_task(task, sender, &metrics, dequeues)
                            }
                            Stage::Await => {
                                // R2 requires the caller's write half to remain open
                                // until the response. TCP cannot distinguish a full
                                // close from shutdown(Write): either EOF cancels
                                // queued/owner-waiting work. The ordinary client keeps
                                // both halves open. This is no ledger verdict.
                                caller_write_half_alive(
                                    &conn.socket,
                                    &conn.cancelled,
                                    &metrics,
                                    conn.observation.as_ref(),
                                    phase,
                                )?;
                                Ok(Stage::Await)
                            }
                            mut output @ Stage::Output { .. } => {
                                // Keep the owning variant intact on both success
                                // and `?` failure. Detached locals would drop the
                                // permit before the output buffer on an early exit.
                                let Stage::Output { bytes, cursor, .. } = &mut output else {
                                    unreachable!();
                                };
                                let before = *cursor;
                                if write_available_observed(
                                    &mut conn.socket,
                                    bytes,
                                    cursor,
                                    conn.observation.as_ref(),
                                    5,
                                )? {
                                    metrics
                                        .lock()
                                        .map_err(|_| "PUBLIC_METRICS")?
                                        .response_bytes_written += (*cursor - before) as u64;
                                    metrics
                                        .lock()
                                        .map_err(|_| "PUBLIC_METRICS")?
                                        .delivered_response_frames += 1;
                                    if let Some(record) = &conn.observation {
                                        record.terminal("response");
                                    }
                                    remove.push(*id);
                                    Ok(Stage::Await)
                                } else {
                                    metrics
                                        .lock()
                                        .map_err(|_| "PUBLIC_METRICS")?
                                        .response_bytes_written += (*cursor - before) as u64;
                                    Ok(output)
                                }
                            }
                        }
                    })();
                    match advanced {
                        Ok(next) => {
                            made_progress |= next.progress_key() != progress_before;
                            conn.stage = next;
                        }
                        Err(error) => {
                            record_stage_error(
                                conn,
                                phase,
                                pending_before,
                                &error,
                                &metrics,
                                &stop,
                                Instant::now(),
                            )?;
                            remove.push(*id);
                        }
                    }
                }
                remove.sort_unstable();
                remove.dedup();
                for id in remove {
                    if let Some(conn) = connections.remove(&id) {
                        made_progress = true;
                        let pressure = conn
                            .intake_lease
                            .as_ref()
                            .is_some_and(ConnectionLease::pressure_cancelled);
                        if pressure {
                            if let Some(record) = &conn.observation {
                                record.terminal_error(
                                    "unpaid-pressure",
                                    &"PUBLIC_REQUEST_CANCELLED".into(),
                                );
                            }
                        }
                        // Actual socket/buffer/lease drop precedes the original
                        // slot release and the completed-close observation.
                        drop(conn);
                        if pressure {
                            metrics
                                .lock()
                                .map_err(|_| "PUBLIC_METRICS")?
                                .unpaid_pressure_connections_closed += 1;
                        }
                    }
                }
                let pending = connections
                    .values()
                    .filter(|conn| matches!(conn.stage, Stage::Enqueue(_)))
                    .count();
                let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
                m.peak_pending_enqueue = m.peak_pending_enqueue.max(pending);
                m.peak_pending_challenge = m.peak_pending_challenge.max(
                    connections
                        .values()
                        .filter(|c| matches!(c.stage, Stage::WaitChallenge { .. }))
                        .count(),
                );
                m.peak_pending_grant = m.peak_pending_grant.max(
                    connections
                        .values()
                        .filter(|c| matches!(c.stage, Stage::WaitGrant { .. }))
                        .count(),
                );
                drop(m);
                // Advance another fair pass only after actual bytes, a stage
                // transition, accepted/closed connection or native completion.
                // Per-pass I/O quantum, accepts/completions, original absolute
                // deadlines and every r20 owner/CPU check remain unchanged.
                // Idle passes retain the one-millisecond ceiling and can be
                // woken by a completed native worker.
                if !made_progress {
                    thread::park_timeout(Duration::from_millis(1));
                }
            }
            Ok(())
        })();
        stop.store(true, Ordering::Release);
        drop(proof_tx);
        drop(read_tx);
        drop(finished_rx);
        metrics
            .lock()
            .map_err(|_| "PUBLIC_METRICS")?
            .connections_closed_on_shutdown = connections.len();
        for conn in connections.values() {
            let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
            close_pending(&mut m, conn.stage.pending());
            drop(m);
            if let Some(record) = &conn.observation {
                record.terminal_error("shutdown", &"PUBLIC_REQUEST_CANCELLED".into());
            }
        }
        connections.clear();
        let worker_outcome = join_public_workers(workers, proof_rx, read_rx);
        {
            let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
            m.paid_body_reserved_bytes_after_shutdown =
                *body_pool.lock().map_err(|_| "PUBLIC_BUFFER_POOL")?;
            m.output_reserved_bytes_after_shutdown =
                *output_pool.lock().map_err(|_| "PUBLIC_BUFFER_POOL")?;
            m.mutating_grants_after_shutdown =
                *mutating_grants.lock().map_err(|_| "PUBLIC_BUFFER_POOL")?;
            m.read_grants_after_shutdown = *read_grants.lock().map_err(|_| "PUBLIC_BUFFER_POOL")?;
            let cpu = server
                .mutation_cpu
                .lock()
                .map_err(|_| "PUBLIC_MUTATION_CPU_UNAVAILABLE")?;
            m.mutation_cpu_in_flight_after_shutdown = cpu.in_flight;
            m.mutation_cpu_credit_ns_after_shutdown =
                u64::try_from(cpu.credit_ns.max(0)).unwrap_or(u64::MAX);
            m.mutation_cpu_debt_ns_after_shutdown =
                u64::try_from((-cpu.credit_ns).max(0)).unwrap_or(u64::MAX);
            m.mutation_cpu_unavailable_after_shutdown = cpu.unavailable;
        }
        worker_outcome?;
        outcome
    })?;
    // A late OS-parent change cannot turn completed native work into a success
    // claim. All scoped workers have already joined; the ledger result remains
    // factual on any late kernel-envelope failure.
    if let Some(budget) = host_kernel.as_ref() {
        budget.verify()?;
    }
    // If the last listener has unsettled live CPU, unknown sampling, a
    // mathematically inconsistent original flow, or known NEGATIVE credit,
    // retaining the durable active marker is safer than a zero-credit cold
    // process restart that silently forgives historical CPU debt.
    // Earlier listeners of the SAME Node only drop their volatile reference
    // count; they cannot clear the shared on-disk marker.
    let domain = server.mutation_cpu_domain();
    let cpu = domain.observe()?;
    let balanced = domain.observe_actual_flow()?.is_some();
    // Read the original shared authentication account BEFORE publishing a
    // clean close. It may contain work from another listener profile; unknown
    // authentication CPU cannot be forgiven by a scalar-only clean receipt.
    let auth = server.listener_intake()?.pq_authentication.usage()?;
    epoch_fence.complete(
        cpu.in_flight == 0
            && !cpu.accounting_unavailable
            && cpu.stored_credit_ns >= 0
            && balanced
            && !auth.unavailable,
    )?;
    if server.identity.is_pq() {
        let mut m = metrics.lock().map_err(|_| "PUBLIC_METRICS")?;
        m.pq_authentication_attempts = auth.attempts;
        m.pq_authentication_bytes = auth.bytes;
        m.pq_authentication_thread_cpu_ns = auth.actual_thread_cpu_ns;
        m.pq_authentication_unavailable = auth.unavailable;
    }
    let final_metrics = metrics.lock().map_err(|_| "PUBLIC_METRICS")?.clone();
    Ok(final_metrics)
}

#[derive(Debug, Serialize)]
pub struct PublicReply {
    pub ok: bool,
    pub value: Value,
    pub solve_trials: u64,
    pub solve_elapsed_ns: u64,
    pub body_bytes_sent: usize,
    pub public_network_ready: bool,
    pub identity_authority: bool,
}
/// Client-local phase identity. Serialized observations retain their existing
/// string labels; a label is never parsed back into retry or accounting authority.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum PublicClientStage {
    Construction,
    Challenge,
    SolutionSearch,
    SolutionBodyResponse,
    Complete,
    /// Preserve an otherwise unknown diagnostic label without recognizing it as
    /// a native phase, even when its text resembles a registered phase name.
    Unknown(&'static str),
}
impl PublicClientStage {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Construction => "construction",
            Self::Challenge => "challenge",
            Self::SolutionSearch => "solution-search",
            Self::SolutionBodyResponse => "solution-body-response",
            Self::Complete => "complete",
            Self::Unknown(label) => label,
        }
    }
}
impl Serialize for PublicClientStage {
    fn serialize<S: serde::Serializer>(
        &self,
        serializer: S,
    ) -> std::result::Result<S::Ok, S::Error> {
        serializer.serialize_str(self.as_str())
    }
}
/// Every read is charged too. The caller must pin server/context/policy; no fallback.
/// Client-local observations, including failed calls; not admission or cost authority.
#[derive(Default, Debug, Serialize)]
pub struct PublicClientMetrics {
    pub construction_ns: u64,
    pub challenge_ns: u64,
    pub solution_search_ns: u64,
    /// Actual calling-thread CPU for Cookie identity and the complete local
    /// nonce search, including failed trials and the success/error tail.
    /// None means unavailable or not entered; it is never a zero estimate.
    /// This optional local diagnostic changes no signed policy or wire bytes.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub solution_search_thread_cpu_ns: Option<u64>,
    pub solution_trials: u64,
    pub solution_found: bool,
    pub solution_body_response_ns: u64,
    pub total_elapsed_ns: u64,
    pub failed_stage: Option<PublicClientStage>,
}
impl PublicClientMetrics {
    fn measure_solution_search<T>(
        &mut self,
        search: impl FnOnce(&mut Self) -> Result<T>,
    ) -> Result<T> {
        let started = ThreadCpuStamp::start();
        let result = search(self);
        self.solution_search_thread_cpu_ns = started.and_then(ThreadCpuStamp::finish);
        result
    }

    fn record_failure(&mut self, stage: PublicClientStage, elapsed_ns: u64) {
        self.failed_stage = Some(stage);
        match stage {
            PublicClientStage::Construction => self.construction_ns = elapsed_ns,
            PublicClientStage::Challenge => self.challenge_ns = elapsed_ns,
            PublicClientStage::SolutionSearch => self.solution_search_ns = elapsed_ns,
            PublicClientStage::SolutionBodyResponse => self.solution_body_response_ns = elapsed_ns,
            PublicClientStage::Complete | PublicClientStage::Unknown(_) => {}
        }
    }
}
/// Read-only, client-thread CPU observation around an ORIGINAL signed V3
/// request. Unlike phase wall timings, this interval is actual calling-thread
/// CPU on the platform that provides ThreadCPUTime; missing/invalid clocks stay
/// None. The existing PublicClientMetrics JSON and signed Cookie bytes do NOT
/// change. This is not a GPU price, attack lower bound or server resource debit.
#[derive(Debug, Serialize)]
pub struct PublicClientCpuObservation {
    pub schema: &'static str,
    pub client_thread_cpu_ns: Option<u64>,
    pub client_wall_ns: u64,
    pub solution_trials: u64,
    pub solution_found: bool,
    pub solution_search_wall_ns: u64,
    pub solution_search_thread_cpu_ns: Option<u64>,
    pub failed_stage: Option<PublicClientStage>,
    pub native_server_cpu_known: bool,
    pub gpu_cpu_equivalence_assumed: bool,
    pub work_profile_qualified: bool,
}

/// Separate opt-in measurement entry: the exact original client performs
/// handshake, Cookie verification, nonce search, caller signing and response
/// verification. No new request nonce, cached success or resource allowance.
pub fn call_public_protected_v3_with_cpu_observation(
    address: SocketAddr,
    request: &Request,
    settings: &Settings,
    pinned_server: &str,
    caller: &DevelopmentIdentity,
    policy: PublicPolicy,
) -> (
    Result<PublicReply>,
    PublicClientMetrics,
    PublicClientCpuObservation,
) {
    let started = Instant::now();
    let cpu = ThreadCpuStamp::start();
    let (result, metrics) = call_public_protected_v3_with_metrics(
        address,
        request,
        settings,
        pinned_server,
        caller,
        policy,
    );
    let observation = PublicClientCpuObservation {
        schema: "public-v3-client-thread-cpu-observation-v1",
        client_thread_cpu_ns: cpu.and_then(ThreadCpuStamp::finish),
        client_wall_ns: elapsed_ns(started),
        solution_trials: metrics.solution_trials,
        solution_found: metrics.solution_found,
        solution_search_wall_ns: metrics.solution_search_ns,
        solution_search_thread_cpu_ns: metrics.solution_search_thread_cpu_ns,
        failed_stage: metrics.failed_stage,
        native_server_cpu_known: false,
        gpu_cpu_equivalence_assumed: false,
        work_profile_qualified: false,
    };
    (result, metrics, observation)
}

/// Wire and signed profile are identical to the ordinary client. The observation
/// reports elapsed stage time and available client search CPU, never an
/// adversarial cost bound or server CPU time.
pub fn call_public_protected_v3(
    address: SocketAddr,
    request: &Request,
    settings: &Settings,
    pinned_server: &str,
    caller: &DevelopmentIdentity,
    policy: PublicPolicy,
) -> Result<PublicReply> {
    call_public_protected_v3_with_metrics(address, request, settings, pinned_server, caller, policy)
        .0
}
pub fn call_public_protected_v3_with_metrics(
    address: SocketAddr,
    request: &Request,
    settings: &Settings,
    pinned_server: &str,
    caller: &DevelopmentIdentity,
    policy: PublicPolicy,
) -> (Result<PublicReply>, PublicClientMetrics) {
    call_public_protected_v3_with_deadline(
        address,
        request,
        settings,
        pinned_server,
        caller,
        policy,
        None,
    )
}

/// Optional caller-local absolute deadline. It only shortens the existing call
/// and phase limits; it changes no signed bytes, cookie policy or server budget.
/// The ordinary client passes None and retains its original behavior.
pub fn call_public_protected_v3_with_deadline(
    address: SocketAddr,
    request: &Request,
    settings: &Settings,
    pinned_server: &str,
    caller: &DevelopmentIdentity,
    policy: PublicPolicy,
    outer_deadline: Option<Instant>,
) -> (Result<PublicReply>, PublicClientMetrics) {
    call_public_protected_v3_with_profile(
        address,
        request,
        settings,
        pinned_server,
        caller,
        (policy, ClientProfile::Legacy),
        outer_deadline,
    )
}

fn call_public_protected_v3_with_profile(
    address: SocketAddr,
    request: &Request,
    settings: &Settings,
    pinned_server: &str,
    caller: &DevelopmentIdentity,
    policy_and_arithmetic: (PublicPolicy, ClientProfile),
    outer_deadline: Option<Instant>,
) -> (Result<PublicReply>, PublicClientMetrics) {
    call_public_authenticated(
        address,
        request,
        settings,
        ServerPin::Classical(pinned_server),
        Caller::Classical(caller),
        policy_and_arithmetic,
        outer_deadline,
    )
}
// Carry the original call boundary across immutable PQ key preparation. These
// client-local times confer no admission, CPU-budget or signature authority.
struct ClientCallTiming {
    started: Instant,
    outer_deadline: Option<Instant>,
}
impl ClientCallTiming {
    fn start(outer_deadline: Option<Instant>) -> Self {
        Self {
            started: Instant::now(),
            outer_deadline,
        }
    }
    fn construction_failure(
        self,
        error: &'static str,
    ) -> (Result<PublicReply>, PublicClientMetrics) {
        let elapsed = elapsed_ns(self.started);
        let mut metrics = PublicClientMetrics {
            total_elapsed_ns: elapsed,
            ..PublicClientMetrics::default()
        };
        metrics.record_failure(PublicClientStage::Construction, elapsed);
        (Err(error.into()), metrics)
    }
}

fn call_public_authenticated(
    address: SocketAddr,
    request: &Request,
    settings: &Settings,
    server_pin: ServerPin<'_>,
    caller: Caller<'_>,
    policy_and_arithmetic: (PublicPolicy, ClientProfile),
    outer_deadline: Option<Instant>,
) -> (Result<PublicReply>, PublicClientMetrics) {
    call_public_authenticated_with_timing(
        address,
        request,
        settings,
        server_pin,
        caller,
        policy_and_arithmetic,
        ClientCallTiming::start(outer_deadline),
    )
}
fn call_public_authenticated_with_timing(
    address: SocketAddr,
    request: &Request,
    settings: &Settings,
    server_pin: ServerPin<'_>,
    caller: Caller<'_>,
    policy_and_arithmetic: (PublicPolicy, ClientProfile),
    timing: ClientCallTiming,
) -> (Result<PublicReply>, PublicClientMetrics) {
    let ClientCallTiming {
        started: call_start,
        outer_deadline,
    } = timing;
    let (policy, client_profile) = policy_and_arithmetic;
    let expected_profile = client_profile.id(policy);
    let pq = caller.is_pq();
    let pinned_server = server_pin.public_key();
    let mut phase_start = call_start;
    let mut phase = PublicClientStage::Construction;
    let mut metrics = PublicClientMetrics::default();
    let result = (|| -> Result<PublicReply> {
        if !pq {
            super::require_classical_network_settings(settings)?;
        } else {
            // PQ transport authentication does not validate the caller's current
            // account scope. Reject damaged configuration before network IO.
            settings.app.check_account_profile()?;
        }
        if let Some(deadline) = outer_deadline {
            ensure(Instant::now() < deadline, "PUBLIC_CLIENT_DEADLINE")?;
        }
        ensure(
            pq == server_pin.is_pq() && pq == matches!(client_profile, ClientProfile::PqHistoryV4),
            "PUBLIC_OPERATION_PROFILE",
        )?;
        // Server-side profile isolation already refuses classical V3 under a
        // PQ-only Node. Apply the same rule in the exported client *before*
        // generating a challenge or opening a TCP connection. Otherwise a
        // caller can transmit classical credentials using PQ account settings.
        ensure(
            pq || !settings.app.is_pq_account_profile(),
            "PUBLIC_CLASSICAL_FOR_PQ_PROFILE",
        )?;
        PublicPolicy::new(policy.bits, Duration::from_millis(policy.lifetime_ms))?;
        let encoded = canonical_packet::EncodedClientRequest::new(request)?;
        let op = request_op(request)?;
        ensure(
            client_profile.operation_allowed(op),
            "PUBLIC_OPERATION_PROFILE",
        )?;
        let raw = encoded.into_validated_bytes(op)?;
        let hello = Hello {
            op,
            len: raw.len(),
            caller: digest(caller.public_key())?,
            digest: hash(b"public-request-body-v3", &[&raw]),
            client_nonce: entropy()?,
        };
        Hello::parse_for(&hello.encode_for(pq), pq)?;
        metrics.construction_ns = elapsed_ns(phase_start);
        phase = PublicClientStage::Challenge;
        phase_start = Instant::now();
        let original_deadline = Instant::now() + Duration::from_millis(OVERALL_MS);
        let total_deadline = outer_deadline
            .map(|deadline| deadline.min(original_deadline))
            .unwrap_or(original_deadline);
        let connect_budget = if outer_deadline.is_some() {
            total_deadline
                .checked_duration_since(Instant::now())
                .filter(|duration| !duration.is_zero())
                .ok_or("PUBLIC_CLIENT_DEADLINE")?
                .min(Duration::from_secs(2))
        } else {
            Duration::from_secs(2)
        };
        let mut stream = TcpStream::connect_timeout(&address, connect_budget)?;
        stream.set_read_timeout(Some(Duration::from_secs(5)))?;
        stream.set_write_timeout(Some(Duration::from_secs(5)))?;
        client_write(
            &mut stream,
            &hello.encode_for(pq),
            total_deadline.min(Instant::now() + Duration::from_millis(PREFIX_MS)),
        )?;
        let bytes = client_frame(
            &mut stream,
            pq_identity::challenge_maximum(pq),
            total_deadline.min(Instant::now() + Duration::from_millis(CHALLENGE_MS)),
        )?;
        let cookie: Cookie = serde_json::from_slice(&bytes)?;
        validate_challenge_context_authenticated(
            &bytes,
            &cookie,
            &hello,
            settings,
            &server_pin,
            policy,
            expected_profile,
        )?;
        metrics.challenge_ns = elapsed_ns(phase_start);
        phase = PublicClientStage::SolutionSearch;
        phase_start = Instant::now();
        let started = Instant::now();
        // Retain the original deadline origin, and close the actual CPU
        // interval before propagating either success or the original error.
        let (id, nonce, solve_elapsed_ns) = metrics.measure_solution_search(|metrics| {
            let id = cookie.id()?;
            let mut solved = None;
            for nonce in 0..1_048_576u64 {
                if nonce % 256 == 0 {
                    if outer_deadline.is_some() {
                        ensure(Instant::now() < total_deadline, "PUBLIC_CLIENT_DEADLINE")?;
                    }
                    ensure(
                        started.elapsed() < Duration::from_millis(policy.lifetime_ms),
                        "PUBLIC_SOLVE_EXPIRED",
                    )?;
                }
                metrics.solution_trials = nonce + 1;
                if winner(id, nonce, policy.bits) {
                    solved = Some(nonce);
                    break;
                }
            }
            let nonce = solved.ok_or("PUBLIC_SOLVE_BUDGET")?;
            Ok((id, nonce, elapsed_ns(started)))
        })?;
        metrics.solution_search_ns = elapsed_ns(phase_start);
        metrics.solution_found = true;
        phase = PublicClientStage::SolutionBodyResponse;
        phase_start = Instant::now();
        let mut solution = pq_identity::solution_magic(pq).to_vec();
        solution.extend(id);
        solution.extend(nonce.to_le_bytes());
        caller.append_spki(&mut solution);
        solution.extend(
            hex::decode(caller.sign(&pq_identity::caller_message(&cookie, nonce, pq)?)?)
                .map_err(|_| "PUBLIC_CALLER_SIGNATURE")?,
        );
        client_write(
            &mut stream,
            &solution,
            total_deadline.min(started + Duration::from_millis(policy.lifetime_ms)),
        )?;
        let ready: Value = serde_json::from_slice(&client_frame(
            &mut stream,
            256,
            total_deadline.min(Instant::now() + Duration::from_millis(CHALLENGE_MS)),
        )?)?;
        ensure(
            ready["schema"]
                == pq_identity::schema(pq, "public-body-ready-v3", "public-body-ready-pq-v4")
                && ready["cookie_digest"] == hex::encode(id),
            "PUBLIC_READY",
        )?;
        client_write(
            &mut stream,
            &raw,
            total_deadline.min(Instant::now() + Duration::from_millis(BODY_MS)),
        )?;
        let bytes = client_frame(
            &mut stream,
            pq_identity::response_maximum_for(op, pq),
            total_deadline.min(Instant::now() + Duration::from_millis(WORK_MS + OUTPUT_MS)),
        )?;
        let r: Response = serde_json::from_slice(&bytes)?;
        ensure(
            serde_json::to_vec(&r)? == bytes
                && r.schema
                    == pq_identity::schema(
                        pq,
                        "public-protected-response-v3",
                        "public-protected-response-pq-v4",
                    )
                && r.profile == hex::encode(expected_profile)
                && r.network == hex::encode(settings.network())
                && r.parameters == hex::encode(settings.parameters())
                && r.genesis == hex::encode(settings.genesis())
                && r.server == pinned_server
                && r.cookie_digest == hex::encode(id)
                && r.request_digest == hex::encode(hello.digest),
            "PUBLIC_RESPONSE_CONTEXT",
        )?;
        server_pin
            .verify(&r.message()?, &r.signature)
            .map_err(|_| "PUBLIC_RESPONSE_SIGNATURE")?;
        if outer_deadline.is_some() {
            ensure(Instant::now() < total_deadline, "PUBLIC_CLIENT_DEADLINE")?;
        }
        metrics.solution_body_response_ns = elapsed_ns(phase_start);
        phase = PublicClientStage::Complete;
        Ok(PublicReply {
            ok: r.ok,
            value: r.value,
            solve_trials: nonce + 1,
            solve_elapsed_ns,
            body_bytes_sent: raw.len(),
            public_network_ready: false,
            identity_authority: false,
        })
    })();
    if result.is_err() {
        metrics.record_failure(phase, elapsed_ns(phase_start));
    }
    metrics.total_elapsed_ns = elapsed_ns(call_start);
    (result, metrics)
}

#[cfg(test)]
fn validate_challenge_context(
    raw: &[u8],
    cookie: &Cookie,
    hello: &Hello,
    settings: &Settings,
    pinned_server: &str,
    policy: PublicPolicy,
    expected_profile: Hash,
) -> Result<()> {
    validate_challenge_context_authenticated(
        raw,
        cookie,
        hello,
        settings,
        &ServerPin::Classical(pinned_server),
        policy,
        expected_profile,
    )
}

fn validate_challenge_context_authenticated(
    raw: &[u8],
    cookie: &Cookie,
    hello: &Hello,
    settings: &Settings,
    server_pin: &ServerPin<'_>,
    policy: PublicPolicy,
    expected_profile: Hash,
) -> Result<()> {
    ensure(
        serde_json::to_vec(cookie)? == raw
            && cookie.schema
                == pq_identity::schema(
                    server_pin.is_pq(),
                    "public-resource-cookie-v3",
                    "public-resource-cookie-pq-v4",
                )
            && cookie.profile == hex::encode(expected_profile)
            && cookie.network == hex::encode(settings.network())
            && cookie.parameters == hex::encode(settings.parameters())
            && cookie.genesis == hex::encode(settings.genesis())
            && cookie.server == server_pin.public_key()
            && cookie.caller == hex::encode(hello.caller)
            && cookie.op == hello.op
            && cookie.body_len as usize == hello.len
            && cookie.body_digest == hex::encode(hello.digest)
            && cookie.client_nonce == hex::encode(hello.client_nonce)
            && cookie.bits == policy.bits
            && cookie.lifetime_ms == policy.lifetime_ms
            && cookie.expires_tick_ms.checked_sub(cookie.issued_tick_ms)
                == Some(policy.lifetime_ms),
        "PUBLIC_CHALLENGE_CONTEXT",
    )?;
    server_pin
        .verify(&cookie.server_message()?, &cookie.signature)
        .map_err(|_| "PUBLIC_CHALLENGE_SIGNATURE".into())
}

fn client_frame(stream: &mut TcpStream, maximum: usize, deadline: Instant) -> Result<Vec<u8>> {
    let mut prefix = [0; 4];
    super::read_exact_deadline(stream, &mut prefix, deadline)?;
    let n = u32::from_be_bytes(prefix) as usize;
    ensure(n > 0 && n <= maximum, "PUBLIC_CLIENT_FRAME_LIMIT")?;
    let mut bytes = vec![0; n];
    super::read_exact_deadline(stream, &mut bytes, deadline)?;
    Ok(bytes)
}

fn client_write(stream: &mut TcpStream, mut bytes: &[u8], deadline: Instant) -> Result<()> {
    while !bytes.is_empty() {
        let remaining = deadline
            .checked_duration_since(Instant::now())
            .filter(|d| !d.is_zero())
            .ok_or("PUBLIC_CLIENT_DEADLINE")?;
        stream.set_write_timeout(Some(remaining))?;
        match stream.write(bytes) {
            Ok(0) => return Err("PUBLIC_EOF".into()),
            Ok(n) => bytes = &bytes[n..],
            Err(e) if e.kind() == std::io::ErrorKind::Interrupted => continue,
            Err(e) => return Err(e.into()),
        }
    }
    ensure(Instant::now() < deadline, "PUBLIC_CLIENT_DEADLINE")
}

#[cfg(all(test, target_os = "linux"))]
mod shared_cpu_domain_source_tests {
    use super::*;
    #[test]
    fn public_server_meter_clone_and_original_dispatch_use_the_same_real_bucket() {
        let identity = DevelopmentIdentity::from_secret_hex(&hex::encode([71; 32])).unwrap();
        let server = PublicServer::new(
            identity,
            PublicPolicy::new(8, Duration::from_secs(2)).unwrap(),
        )
        .unwrap();
        let domain = server.mutation_cpu_domain();
        assert!(domain.shares_domain_with(&server.mutation_cpu_domain()));
        let barrier = std::sync::Barrier::new(2);
        std::thread::scope(|scope| {
            let worker = scope.spawn(|| {
                let operation = domain.begin().unwrap();
                barrier.wait();
                barrier.wait();
                operation.finish()
            });
            barrier.wait();
            assert_eq!(server.mutation_cpu.lock().unwrap().in_flight, 1);
            let metrics = Mutex::new(PublicMetrics::default());
            let original = PaidMutationCpuPermit::acquire(&server, &metrics).unwrap();
            assert_eq!(server.mutation_cpu.lock().unwrap().in_flight, 2);
            assert_eq!(
                domain.begin().err().unwrap().to_string(),
                "PUBLIC_MUTATION_CPU_BUDGET"
            );
            let measurement = MutationCpuMeasurement::for_permit(Some(&original));
            original.finish(&measurement, &server, &metrics);
            barrier.wait();
            assert!(!worker.join().unwrap().accounting_unavailable);
        });
        assert_eq!(server.mutation_cpu.lock().unwrap().in_flight, 0);
    }

    #[test]
    fn process_cold_real_w1_cpu_depletion_preserves_read_and_recovers_honest_admission() {
        // An isolated native proof-cost test, not a production test hook:
        // no synthetic negative credit, modified budget, trusted remote client,
        // artificial CPU telemetry or changed Work semantics. Every debit is
        // sampled from actual W1 replay on the existing charged request thread.
        use trnm_crypto_primitives::pon_work;
        let settings = Settings::development(Some(1_750_000_000)).unwrap();
        let directory = tempfile::tempdir().unwrap();
        let node = Node::open(&directory.path().join("receiver"), settings.clone(), 1).unwrap();
        let valid = node
            .make(
                settings.genesis(),
                vec![],
                crate::development_public(0).unwrap(),
                settings.genesis_time() + 2,
                4096,
            )
            .unwrap();
        // Real unmodified W1 proof is required before creating the fake ticket.
        WorkCheckedPacket::verify(valid.clone()).unwrap();
        let mut false_packet = valid.clone();
        let pos = false_packet.proof.len() - 32;
        let challenge = false_packet.header.challenge();
        let original_tail = &false_packet.proof[pos..];
        let mut found = false;
        for nonce in 0u64..4096 {
            let tail = hash(
                b"public-v3-false-trace-v2",
                &[&challenge, &nonce.to_le_bytes()],
            );
            if tail.as_slice() != original_tail
                && hash(b"ticket", &[&challenge, &tail]) <= false_packet.header.target
            {
                false_packet.proof[pos..].copy_from_slice(&tail);
                found = true;
                break;
            }
        }
        assert!(
            found,
            "no valid fake-ticket challenge in original bounded search"
        );
        assert_eq!(
            WorkCheckedPacket::verify(false_packet.clone())
                .err()
                .unwrap()
                .to_string(),
            "WORK:Transcript"
        );
        let server = PublicServer::new_process_cold(
            DevelopmentIdentity::from_secret_hex(&hex::encode([71; 32])).unwrap(),
            PublicPolicy::new(8, Duration::from_secs(2)).unwrap(),
        )
        .unwrap();
        let domain = server.mutation_cpu_domain();
        let initial = domain.observe().unwrap();
        assert_eq!(initial.stored_credit_ns, 0);
        let metrics = Mutex::new(PublicMetrics::default());
        let stop = AtomicBool::new(false);
        let cancelled = AtomicBool::new(false);
        let permit = PaidMutationCpuPermit::acquire_before(
            &server,
            &metrics,
            Instant::now() + Duration::from_secs(2),
            &stop,
            &cancelled,
        )
        .unwrap();
        let measurement = MutationCpuMeasurement::for_permit(Some(&permit));
        let source_thread_cpu = ThreadCpuStamp::start().unwrap();
        let mut replayed = 0u64;
        let mut depleted = false;
        let deadline = Instant::now() + Duration::from_secs(2);
        for _ in 0..20_000 {
            assert!(
                Instant::now() < deadline,
                "native W1 failed to exhaust real paid CPU within bounded window"
            );
            replayed += 1;
            let result = WorkCheckedPacket::verify_with_progress(false_packet.clone(), &mut |_| {
                measurement.workers.checkpoint()
            });
            match result {
                Err(error) if error.to_string() == "WORK:Transcript" => {}
                Err(error) if error.to_string() == "PUBLIC_MUTATION_CPU_BUDGET" => {
                    depleted = true;
                    break;
                }
                _ => panic!("original W1 false transcript/cancel semantics changed"),
            }
            match measurement.workers.checkpoint() {
                Err(error) if error.to_string() == "PUBLIC_MUTATION_CPU_BUDGET" => {
                    depleted = true;
                    break;
                }
                Ok(()) => {}
                Err(other) => panic!("real W1 CPU measurement unavailable: {other}"),
            }
        }
        let consumed = source_thread_cpu.finish().unwrap();
        measurement.full_work_ns.set(Some(consumed));
        assert!(depleted && replayed > 1, "CPU did not actually exhaust");
        assert!(consumed > 0, "no actual W1 work CPU measured");
        // The exhausted request must settle its real charged interval.
        assert!(permit.finish(&measurement, &server, &metrics).is_some());
        let actual = domain.observe().unwrap();
        assert_eq!(actual.in_flight, 0);
        assert!(!actual.accounting_unavailable);
        assert!(metrics.lock().unwrap().mutation_cpu_refusals > 0);

        // True read + signed native submit through the existing TCP service
        // after the exhausted budget starts refilling. The unchanged call has
        // its original 2-second deadline and cannot fabricate ledger authority.
        let mut node = node;
        // The ordinary public service requires a trusted, pre-existing native
        // mempool. This is an owner fixture, never enabled by a guest.
        node.enable_local_mempool(crate::PoolLimits {
            max_records: 16,
            max_bytes: 32768,
            max_group_members: 4,
            critical_reserve: 0,
            max_removals: 64,
            preview_miner: crate::development_public(0).unwrap(),
        })
        .unwrap();
        let shared = Arc::new(Mutex::new(node));
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let terminate = Arc::new(AtomicBool::new(false));
        let thread_stop = terminate.clone();
        let receiver = shared.clone();
        let worker = thread::spawn(move || {
            serve_public_protected_v3(
                listener,
                receiver,
                Duration::from_secs(6),
                thread_stop,
                server,
            )
        });
        let client_policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let client = DevelopmentIdentity::from_secret_hex(&hex::encode([72; 32])).unwrap();
        let server_identity = DevelopmentIdentity::from_secret_hex(&hex::encode([71; 32])).unwrap();
        let pinned = server_identity.public_key();
        let read = call_public_protected_v3_with_deadline(
            address,
            &Request::Head,
            &settings,
            pinned,
            &client,
            client_policy,
            Some(Instant::now() + Duration::from_secs(2)),
        );
        assert!(
            read.0.unwrap().ok,
            "unpaid Head must survive real CPU exhaustion"
        );
        let honest = call_public_protected_v3_with_deadline(
            address,
            &Request::Submit {
                packet: hex::encode(valid.encode().unwrap()),
            },
            &settings,
            pinned,
            &client,
            client_policy,
            Some(Instant::now() + Duration::from_secs(2)),
        );
        assert!(
            honest.0.unwrap().ok,
            "signed honest Submit must recover via original CPU refill"
        );
        terminate.store(true, Ordering::Release);
        let finished = worker.join().unwrap().unwrap();
        assert_eq!(finished.mutation_cpu_in_flight_after_shutdown, 0);
        assert_eq!(finished.mutation_cpu_clock_failures, 0);
        let actual_state = shared.lock().unwrap().read_active().unwrap();
        let mut independent =
            Node::open(&directory.path().join("consumer"), settings.clone(), 1).unwrap();
        let accepted_id = independent
            .admit(&valid, super::super::now().unwrap())
            .unwrap();
        independent
            .activate_observed(accepted_id, super::super::now().unwrap())
            .unwrap();
        assert_eq!(actual_state, independent.read_active().unwrap());
        println!(
            "{}",
            json!({"schema":"original-W1-paid-CPU-real-depletion-lab-v1",
                "replayed_actual_W1_invalid_proofs":replayed,
                "paid_thread_cpu_ns":consumed,
                "original_cpu_meter_start_ns":initial.stored_credit_ns,
                "meter_after_real_depletion_ns":actual.stored_credit_ns,
                "cpu_refusals":metrics.lock().unwrap().mutation_cpu_refusals,
                "honest_read_and_native_submit_recovered":true,
                "independently_verified_state":true,
                "wan_and_sybil_qualified":false,
                "production_activation":false})
        );
        // Read-only assertion of protocol bounds; constructor and policy unchanged.
        assert_eq!(pon_work::PROOF_BYTES, 49_188);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    // This is the original implementation, deliberately using Cookie's own
    // Serialize derive rather than duplicating the borrowed view.
    fn original_cookie_unsigned_clone_oracle(cookie: &Cookie) -> Result<Vec<u8>> {
        let mut c = cookie.clone();
        c.mac.clear();
        c.signature.clear();
        Ok(serde_json::to_vec(&c)?)
    }

    // The former production server-message body remains an independent oracle.
    // It serializes Cookie's own derive, not the borrowed view under review.
    fn original_cookie_server_message_clone_oracle(cookie: &Cookie) -> Result<Vec<u8>> {
        let mut c = cookie.clone();
        c.signature.clear();
        let raw = serde_json::to_vec(&c)?;
        if cookie.schema == "public-resource-cookie-pq-v4" {
            let mut out = b"TRNM/PoN/PaidHistory/Cookie/PQ/v4\0".to_vec();
            out.extend_from_slice(&sha2::Sha384::digest(&raw));
            Ok(out)
        } else {
            Ok(hash(b"public-cookie-server-sign-v3", &[&raw]).to_vec())
        }
    }

    fn assert_cookie_server_message_matches_clone_oracle(cookie: &Cookie) -> Vec<u8> {
        let before = serde_json::to_vec(cookie).unwrap();
        let id_before = cookie.id().unwrap();
        let expected = original_cookie_server_message_clone_oracle(cookie).unwrap();
        let actual = cookie.server_message().unwrap();
        assert_eq!(actual, expected);
        assert_eq!(serde_json::to_vec(cookie).unwrap(), before);
        assert_eq!(cookie.id().unwrap(), id_before);
        actual
    }

    #[test]
    fn cookie_server_message_matches_original_clone_and_authenticator_domains() {
        for schema in ["public-resource-cookie-v3", "public-resource-cookie-pq-v4"] {
            let mut cookie = cookie_unsigned_encoding_fixture();
            cookie.schema = schema.to_owned();
            let baseline = assert_cookie_server_message_matches_clone_oracle(&cookie);
            let original = serde_json::to_value(&cookie).unwrap();
            let fields = original.as_object().unwrap();
            assert_eq!(fields.len(), 20);
            for (name, value) in fields {
                let replacements = if value.is_string() {
                    vec![
                        json!(""),
                        json!("\"\\/\n\r\t\u{0}\u{8}\u{c}\u{e9}\u{6f22}\u{1f642}"),
                        json!("a different nonempty value"),
                    ]
                } else {
                    let max = match name.as_str() {
                        "op" | "bits" => u64::from(u8::MAX),
                        "body_len" => u64::from(u32::MAX),
                        "lifetime_ms" | "issued_tick_ms" | "expires_tick_ms" => u64::MAX,
                        _ => panic!("unreviewed Cookie scalar field: {name}"),
                    };
                    vec![json!(0), json!(max)]
                };
                for replacement in replacements {
                    assert_ne!(&replacement, value, "{name}: control must change the field");
                    let mut changed = original.clone();
                    changed[name.as_str()] = replacement;
                    let changed: Cookie = serde_json::from_value(changed).unwrap();
                    let actual = assert_cookie_server_message_matches_clone_oracle(&changed);
                    if name == "signature" {
                        assert_eq!(actual, baseline, "only signature is omitted");
                    } else {
                        assert_ne!(actual, baseline, "{name}: field must remain committed");
                    }
                }
            }
            for maximum in [false, true] {
                let mut boundary = cookie.clone();
                boundary.op = if maximum { u8::MAX } else { 0 };
                boundary.body_len = if maximum { u32::MAX } else { 0 };
                boundary.bits = if maximum { u8::MAX } else { 0 };
                boundary.lifetime_ms = if maximum { u64::MAX } else { 0 };
                boundary.issued_tick_ms = if maximum { u64::MAX } else { 0 };
                boundary.expires_tick_ms = if maximum { u64::MAX } else { 0 };
                assert_cookie_server_message_matches_clone_oracle(&boundary);
            }
        }
    }

    fn cookie_unsigned_encoding_fixture() -> Cookie {
        Cookie {
            schema: "schema-value".to_owned(),
            profile: "profile-value".to_owned(),
            network: "network-value".to_owned(),
            parameters: "parameters-value".to_owned(),
            genesis: "genesis-value".to_owned(),
            server: "server-value".to_owned(),
            epoch: "epoch-value".to_owned(),
            connection_nonce: "connection-nonce-value".to_owned(),
            peer_binding: "peer-binding-value".to_owned(),
            caller: "caller-value".to_owned(),
            client_nonce: "client-nonce-value".to_owned(),
            op: 17,
            body_len: 1025,
            body_digest: "body-digest-value".to_owned(),
            bits: 9,
            lifetime_ms: 2000,
            issued_tick_ms: 23,
            expires_tick_ms: 2023,
            mac: "nonempty-mac".to_owned(),
            signature: "nonempty-signature".to_owned(),
        }
    }

    fn assert_cookie_unsigned_matches_clone_oracle(cookie: &Cookie) -> Vec<u8> {
        let before = serde_json::to_vec(cookie).unwrap();
        let expected = original_cookie_unsigned_clone_oracle(cookie).unwrap();
        let actual = cookie.unsigned().unwrap();
        assert_eq!(actual, expected);
        assert_eq!(serde_json::to_vec(cookie).unwrap(), before);
        actual
    }

    #[test]
    fn borrowed_cookie_unsigned_matches_clone_oracle_and_original_field_order() {
        let cookie = cookie_unsigned_encoding_fixture();
        let expected = concat!(
            "{\"schema\":\"schema-value\",\"profile\":\"profile-value\",",
            "\"network\":\"network-value\",\"parameters\":\"parameters-value\",",
            "\"genesis\":\"genesis-value\",\"server\":\"server-value\",",
            "\"epoch\":\"epoch-value\",\"connection_nonce\":\"connection-nonce-value\",",
            "\"peer_binding\":\"peer-binding-value\",\"caller\":\"caller-value\",",
            "\"client_nonce\":\"client-nonce-value\",\"op\":17,\"body_len\":1025,",
            "\"body_digest\":\"body-digest-value\",\"bits\":9,\"lifetime_ms\":2000,",
            "\"issued_tick_ms\":23,\"expires_tick_ms\":2023,\"mac\":\"\",\"signature\":\"\"}"
        );
        let actual = assert_cookie_unsigned_matches_clone_oracle(&cookie);
        assert_eq!(actual.as_slice(), expected.as_bytes());

        // Exercise simultaneous scalar boundaries as well as the per-field
        // changes below. These are serialization controls, not valid tickets.
        for maximum in [false, true] {
            let mut boundary = cookie.clone();
            boundary.op = if maximum { u8::MAX } else { 0 };
            boundary.body_len = if maximum { u32::MAX } else { 0 };
            boundary.bits = if maximum { u8::MAX } else { 0 };
            boundary.lifetime_ms = if maximum { u64::MAX } else { 0 };
            boundary.issued_tick_ms = if maximum { u64::MAX } else { 0 };
            boundary.expires_tick_ms = if maximum { u64::MAX } else { 0 };
            assert_cookie_unsigned_matches_clone_oracle(&boundary);
        }
    }

    #[test]
    fn borrowed_cookie_unsigned_preserves_every_field_and_omits_only_authenticators() {
        let cookie = cookie_unsigned_encoding_fixture();
        let baseline = assert_cookie_unsigned_matches_clone_oracle(&cookie);
        let original = serde_json::to_value(&cookie).unwrap();
        let fields = original.as_object().unwrap();
        assert_eq!(fields.len(), 20);
        for (name, value) in fields {
            let replacements = if value.is_string() {
                vec![
                    json!(""),
                    json!("\"\\/\n\r\t\u{0}\u{8}\u{c}\u{e9}\u{6f22}\u{1f642}"),
                    json!("a different nonempty value"),
                ]
            } else {
                let max = match name.as_str() {
                    "op" | "bits" => u64::from(u8::MAX),
                    "body_len" => u64::from(u32::MAX),
                    "lifetime_ms" | "issued_tick_ms" | "expires_tick_ms" => u64::MAX,
                    _ => panic!("unreviewed Cookie scalar field: {name}"),
                };
                vec![json!(0), json!(max)]
            };
            for replacement in replacements {
                assert_ne!(&replacement, value, "{name}: control must change the field");
                let mut changed = original.clone();
                changed[name.as_str()] = replacement;
                let changed: Cookie = serde_json::from_value(changed).unwrap();
                let actual = assert_cookie_unsigned_matches_clone_oracle(&changed);
                if name == "mac" || name == "signature" {
                    assert_eq!(actual, baseline, "{name}: authenticator is omitted");
                } else {
                    assert_ne!(actual, baseline, "{name}: field must remain committed");
                }
            }
        }
    }

    #[test]
    fn w1_negative_cache_explicit_settings_are_bounded_before_service_startup() {
        let make = || {
            PublicServer::new(
                DevelopmentIdentity::from_secret_hex(&hex::encode([71; 32])).unwrap(),
                PublicPolicy::new(8, Duration::from_secs(2)).unwrap(),
            )
            .unwrap()
        };
        assert!(make().w1_rejection_cache.is_none());
        let selected = make()
            .with_w1_rejection_cache(8, Duration::from_secs(1))
            .unwrap();
        assert!(selected.w1_rejection_cache.is_some());
        assert!(make()
            .with_w1_rejection_cache(0, Duration::from_secs(1))
            .is_err());
        assert!(make()
            .with_w1_rejection_cache(8, Duration::from_secs(60))
            .is_err());
        // Signed policy identity remains the original V3 identity. This is
        // strictly optional/local and is not an activated protocol migration.
        assert_eq!(selected.policy.id(), make().policy.id());
    }

    #[test]
    fn client_cpu_observation_is_opt_in_does_not_mint_a_ticket_or_change_old_json() {
        let settings = Settings::development(Some(super::super::now().unwrap() - 100)).unwrap();
        let caller = DevelopmentIdentity::from_secret_hex(&hex::encode([21; 32])).unwrap();
        // Invalid development policy stops before socket creation. This
        // checks the authentic public client entry, not a mock verifier.
        let invalid_policy = PublicPolicy {
            bits: 7,
            lifetime_ms: 2000,
        };
        let (result, original, observed) = call_public_protected_v3_with_cpu_observation(
            "127.0.0.1:1".parse().unwrap(),
            &Request::Head,
            &settings,
            caller.public_key(),
            &caller,
            invalid_policy,
        );
        assert!(result.is_err());
        assert_eq!(original.failed_stage, Some(PublicClientStage::Construction));
        assert_eq!(observed.failed_stage, original.failed_stage);
        assert_eq!(observed.solution_trials, 0);
        assert!(!observed.solution_found);
        assert_eq!(
            observed.schema,
            "public-v3-client-thread-cpu-observation-v1"
        );
        assert!(!observed.native_server_cpu_known);
        assert!(!observed.gpu_cpu_equivalence_assumed);
        assert!(!observed.work_profile_qualified);
        // A new measurement schema must not silently change the original
        // signed profile nor PublicClientMetrics serialization.
        let baseline = PublicClientMetrics::default();
        assert_eq!(
            serde_json::to_value(&baseline).unwrap(),
            json!({
                "construction_ns":0, "challenge_ns":0,
                "solution_search_ns":0, "solution_trials":0,
                "solution_found":false, "solution_body_response_ns":0,
                "total_elapsed_ns":0, "failed_stage":null,
            })
        );
        let measured = PublicClientMetrics {
            solution_search_thread_cpu_ns: Some(7),
            ..PublicClientMetrics::default()
        };
        assert_eq!(
            serde_json::to_value(measured).unwrap()["solution_search_thread_cpu_ns"],
            7
        );
    }

    #[test]
    fn client_stage_identity_preserves_observation_labels_and_exact_failed_phase_accounting() {
        let initial = || PublicClientMetrics {
            construction_ns: 11,
            challenge_ns: 12,
            solution_search_ns: 13,
            solution_search_thread_cpu_ns: None,
            solution_trials: 17,
            solution_found: true,
            solution_body_response_ns: 14,
            total_elapsed_ns: 19,
            failed_stage: None,
        };
        let mut expected = json!({
            "construction_ns": 11,
            "challenge_ns": 12,
            "solution_search_ns": 13,
            "solution_trials": 17,
            "solution_found": true,
            "solution_body_response_ns": 14,
            "total_elapsed_ns": 19,
            "failed_stage": null,
        });
        assert_eq!(serde_json::to_value(initial()).unwrap(), expected);
        let measured = PublicClientMetrics {
            solution_search_thread_cpu_ns: Some(7),
            ..initial()
        };
        let mut measured_expected = expected.clone();
        measured_expected["solution_search_thread_cpu_ns"] = json!(7);
        assert_eq!(serde_json::to_value(measured).unwrap(), measured_expected);
        for (stage, label, changed_field) in [
            (
                PublicClientStage::Construction,
                "construction",
                Some("construction_ns"),
            ),
            (
                PublicClientStage::Challenge,
                "challenge",
                Some("challenge_ns"),
            ),
            (
                PublicClientStage::SolutionSearch,
                "solution-search",
                Some("solution_search_ns"),
            ),
            (
                PublicClientStage::SolutionBodyResponse,
                "solution-body-response",
                Some("solution_body_response_ns"),
            ),
            (PublicClientStage::Complete, "complete", None),
            (
                PublicClientStage::Unknown("future-stage"),
                "future-stage",
                None,
            ),
            (PublicClientStage::Unknown("challenge"), "challenge", None),
            (
                PublicClientStage::Unknown("solution-search"),
                "solution-search",
                None,
            ),
            (
                PublicClientStage::Unknown("solution-body-response"),
                "solution-body-response",
                None,
            ),
        ] {
            let mut metrics = initial();
            metrics.record_failure(stage, 97);
            assert_eq!(metrics.failed_stage, Some(stage));
            assert_eq!(stage.as_str(), label);
            assert_eq!(serde_json::to_value(stage).unwrap(), json!(label));
            expected["failed_stage"] = json!(label);
            if let Some(field) = changed_field {
                expected[field] = json!(97);
            }
            assert_eq!(
                serde_json::to_value(&metrics).unwrap(),
                expected,
                "{stage:?}"
            );
            expected = serde_json::to_value(initial()).unwrap();
        }
    }

    #[test]
    fn client_solution_cpu_measurement_closes_original_error_interval() {
        use std::error::Error as _;

        let mut metrics = PublicClientMetrics::default();
        assert!(metrics.solution_search_thread_cpu_ns.is_none());
        let error = metrics
            .measure_solution_search::<()>(|_| {
                Err(crate::Error::from(std::io::Error::new(
                    std::io::ErrorKind::Interrupted,
                    "client search cancelled",
                )))
            })
            .unwrap_err();
        assert_eq!(error.kind(), crate::ErrorKind::Transport);
        assert_eq!(
            error.source().unwrap().to_string(),
            "client search cancelled"
        );
        #[cfg(target_os = "linux")]
        assert!(metrics.solution_search_thread_cpu_ns.is_some());
        #[cfg(not(target_os = "linux"))]
        assert!(metrics.solution_search_thread_cpu_ns.is_none());
        assert_eq!(metrics.solution_trials, 0);
        assert!(!metrics.solution_found);
    }

    fn identity(n: u8) -> DevelopmentIdentity {
        DevelopmentIdentity::from_secret_hex(&hex::encode([n; 32])).unwrap()
    }
    fn server() -> PublicServer {
        PublicServer::new(
            identity(71),
            PublicPolicy::new(8, Duration::from_secs(2)).unwrap(),
        )
        .unwrap()
    }
    pub(super) fn shared(mut node: Node) -> Arc<Mutex<Node>> {
        node.enable_local_mempool(crate::PoolLimits {
            max_records: 16,
            max_bytes: 32768,
            max_group_members: 16,
            critical_reserve: 0,
            max_removals: 64,
            preview_miner: crate::development_public(0).unwrap(),
        })
        .unwrap();
        Arc::new(Mutex::new(node))
    }
    fn hello(op: u8, len: usize) -> Hello {
        Hello {
            op,
            len,
            caller: digest(identity(72).public_key()).unwrap(),
            digest: [3; 32],
            client_nonce: [4; 32],
        }
    }
    // Real authenticated ticket exchange. Returning before the body lets these
    // socket tests hold a bounded grant without invoking any fake work verifier.
    fn paid_grant(
        address: SocketAddr,
        hello: Hello,
        caller: &DevelopmentIdentity,
        policy: PublicPolicy,
    ) -> Result<TcpStream> {
        paid_grant_counted(address, hello, caller, policy).map(|(socket, _)| socket)
    }
    fn paid_grant_counted(
        address: SocketAddr,
        hello: Hello,
        caller: &DevelopmentIdentity,
        policy: PublicPolicy,
    ) -> Result<(TcpStream, [usize; 2])> {
        let (mut socket, cookie, challenge_bytes, deadline) =
            paid_solution_only(address, hello, caller, policy)?;
        let id = cookie.id()?;
        let ready_raw = client_frame(&mut socket, 256, deadline)?;
        let ready: Value = serde_json::from_slice(&ready_raw)?;
        ensure(
            ready["schema"] == "public-body-ready-v3" && ready["cookie_digest"] == hex::encode(id),
            "TEST_READY",
        )?;
        Ok((socket, [challenge_bytes, 4 + ready_raw.len()]))
    }
    pub(super) fn paid_solution_only(
        address: SocketAddr,
        hello: Hello,
        caller: &DevelopmentIdentity,
        policy: PublicPolicy,
    ) -> Result<(TcpStream, Cookie, usize, Instant)> {
        let mut socket = TcpStream::connect(address)?;
        socket.set_nodelay(true)?;
        let deadline = Instant::now() + Duration::from_secs(2);
        client_write(&mut socket, &hello.encode(), deadline)?;
        let raw = client_frame(&mut socket, 2048, deadline)?;
        let challenge_bytes = 4 + raw.len();
        let cookie: Cookie = serde_json::from_slice(&raw)?;
        ensure(cookie.profile == hex::encode(policy.id()), "TEST_PROFILE")?;
        verify_hex_strict(
            identity(71).public_key(),
            &cookie.server_message()?,
            &cookie.signature,
        )
        .map_err(|_| "TEST_SERVER_SIGNATURE")?;
        let id = cookie.id()?;
        let nonce = (0..1_048_576u64)
            .find(|n| winner(id, *n, policy.bits))
            .ok_or("TEST_SOLUTION")?;
        let mut solution = b"PPS3".to_vec();
        solution.extend(id);
        solution.extend(nonce.to_le_bytes());
        solution.extend(
            hex::decode(caller.sign(&hash(
                b"public-caller-sign-v3",
                &[&id, &nonce.to_le_bytes()],
            ))?)
            .map_err(|_| "TEST_CALLER_SIGNATURE")?,
        );
        client_write(&mut socket, &solution, deadline)?;
        Ok((socket, cookie, challenge_bytes, deadline))
    }
    fn wait_metric(metrics: &Mutex<PublicMetrics>, predicate: impl Fn(&PublicMetrics) -> bool) {
        let end = Instant::now() + Duration::from_secs(2);
        loop {
            if predicate(&metrics.lock().unwrap()) {
                return;
            }
            assert!(Instant::now() < end, "actual reactor observation timed out");
            thread::sleep(Duration::from_millis(2));
        }
    }
    #[test]
    fn authenticated_caller_observation_requires_real_signature_on_tcp() {
        let directory = tempfile::tempdir().unwrap();
        let settings = Settings::development(Some(super::super::now().unwrap() - 100)).unwrap();
        let owner = shared(Node::open(directory.path(), settings, 1).unwrap());
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let signal = stop.clone();
        let observer = PublicRequestObserver::new_with_authenticated_callers(2).unwrap();
        let records = observer.clone();
        let metrics = Arc::new(Mutex::new(PublicMetrics::default()));
        let counters = metrics.clone();
        let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let worker = thread::spawn(move || {
            serve_public_protected_v3_with_request_observer(
                listener,
                owner,
                Duration::from_secs(8),
                signal,
                PublicServer::new(identity(71), policy).unwrap(),
                counters,
                records,
            )
            .unwrap()
        });
        let raw = serde_json::to_vec(&Request::Head).unwrap();
        let mut claimed = hello(2, raw.len());
        claimed.digest = hash(b"public-request-body-v3", &[&raw]);
        // The Hello claims caller 72, but caller 73 signs the real server's
        // challenge. A received Hello/body digest is not authentication.
        assert!(paid_grant(address, claimed, &identity(73), policy).is_err());
        wait_metric(&metrics, |value| value.signature_refusals == 1);
        let mut socket = paid_grant(address, claimed, &identity(72), policy).unwrap();
        client_write(&mut socket, &raw, Instant::now() + Duration::from_secs(2)).unwrap();
        let response =
            client_frame(&mut socket, 16384, Instant::now() + Duration::from_secs(2)).unwrap();
        assert!(serde_json::from_slice::<Response>(&response).unwrap().ok);
        stop.store(true, Ordering::Release);
        worker.join().unwrap();
        let snapshot = observer.snapshot();
        assert_eq!(
            snapshot.schema,
            "public-v3-local-request-resource-observation-v5"
        );
        assert_eq!(snapshot.records.len(), 2);
        assert!(snapshot.records[0].body_digest.is_some());
        assert!(snapshot.records[0].authenticated_caller.is_none());
        assert_eq!(
            snapshot.records[1].authenticated_caller.as_deref(),
            Some(identity(72).public_key())
        );
        assert!(snapshot
            .records
            .iter()
            .all(|row| row.complete && !row.observation_failed));
    }
    #[test]
    fn request_observer_matches_independent_client_received_signed_frame_lengths() {
        let directory = tempfile::tempdir().unwrap();
        let settings = Settings::development(Some(super::super::now().unwrap() - 100)).unwrap();
        let owner = shared(Node::open(directory.path(), settings, 1).unwrap());
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let signal = stop.clone();
        let observer = PublicRequestObserver::new(1).unwrap();
        let records = observer.clone();
        let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let worker = thread::spawn(move || {
            serve_public_protected_v3_with_request_observer(
                listener,
                owner,
                Duration::from_secs(8),
                signal,
                PublicServer::new(identity(71), policy).unwrap(),
                Arc::new(Mutex::new(PublicMetrics::default())),
                records,
            )
            .unwrap()
        });
        let raw = serde_json::to_vec(&Request::Head).unwrap();
        let mut h = hello(2, raw.len());
        h.digest = hash(b"public-request-body-v3", &[&raw]);
        let (mut socket, sizes) = paid_grant_counted(address, h, &identity(72), policy).unwrap();
        client_write(&mut socket, &raw, Instant::now() + Duration::from_secs(2)).unwrap();
        let response_raw =
            client_frame(&mut socket, 16384, Instant::now() + Duration::from_secs(2)).unwrap();
        let response: Response = serde_json::from_slice(&response_raw).unwrap();
        assert!(response.ok);
        verify_hex_strict(
            identity(71).public_key(),
            &response.message().unwrap(),
            &response.signature,
        )
        .unwrap();
        stop.store(true, Ordering::Release);
        worker.join().unwrap();
        let snapshot = observer.snapshot();
        let row = &snapshot.records[0];
        assert!(row.complete && row.frames.iter().all(|frame| frame.complete));
        assert_eq!(row.frames[1].bytes_written, sizes[0] as u64);
        assert_eq!(row.frames[3].bytes_written, sizes[1] as u64);
        assert_eq!(row.frames[5].bytes_written, (4 + response_raw.len()) as u64);
        assert_eq!(
            row.application_bytes_read,
            Some((HELLO_BYTES + SOLUTION_BYTES + raw.len()) as u64)
        );
        assert_eq!(
            row.application_bytes_written,
            Some((sizes[0] + sizes[1] + 4 + response_raw.len()) as u64)
        );
    }
    #[test]
    fn request_observer_records_actual_partial_read_eof_and_quantum_writes() {
        use std::net::Shutdown;
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let mut client = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
        let (mut socket, _) = listener.accept().unwrap();
        let observer = PublicRequestObserver::new(1).unwrap();
        let record = observer.connection().unwrap();
        socket.set_nonblocking(true).unwrap();
        let mut bytes = Vec::new();
        assert!(
            !read_available_observed(&mut socket, &mut bytes, HELLO_BYTES, Some(&record), 0)
                .unwrap()
        );
        assert!(bytes.is_empty());
        socket.set_nonblocking(false).unwrap();
        client.write_all(&[1, 2, 3, 4, 5]).unwrap();
        client.shutdown(Shutdown::Write).unwrap();
        assert!(
            !read_available_observed(&mut socket, &mut bytes, HELLO_BYTES, Some(&record), 0)
                .unwrap()
        );
        assert!(
            read_available_observed(&mut socket, &mut bytes, HELLO_BYTES, Some(&record), 0)
                .is_err()
        );
        assert_eq!(bytes, [1, 2, 3, 4, 5]);
        let output = vec![9; IO_QUANTUM + 17];
        let mut cursor = 0;
        assert!(
            !write_available_observed(&mut socket, &output, &mut cursor, Some(&record), 5).unwrap()
        );
        assert_eq!(cursor, IO_QUANTUM);
        let mut received = vec![0; IO_QUANTUM];
        client.read_exact(&mut received).unwrap();
        assert_eq!(received, output[..IO_QUANTUM]);
        assert!(
            write_available_observed(&mut socket, &output, &mut cursor, Some(&record), 5).unwrap()
        );
        let mut tail = [0; 17];
        client.read_exact(&mut tail).unwrap();
        assert_eq!(tail, [9; 17]);
        record.terminal("hello");
        drop(record);
        let snapshot = observer.snapshot();
        let row = &snapshot.records[0];
        assert_eq!(row.frames[0].bytes_read, 5);
        assert!(!row.frames[0].complete);
        assert_eq!(row.frames[5].bytes_written, output.len() as u64);
        assert!(row.frames[5].complete && row.response_frame_complete && row.complete);
        assert_eq!(row.application_bytes_read, Some(5));
        assert_eq!(row.application_bytes_written, Some(output.len() as u64));
        assert_eq!(row.dispatch_thread_cpu_ns, None);
        assert_eq!(row.full_work_thread_cpu_ns, None);
        assert!(!row.reactor_io.observation_failed);
        let reads = row.reactor_io.frames[0];
        assert_eq!(
            (
                reads.calls_returned,
                reads.progressed_calls,
                reads.no_progress_calls,
                reads.failed_calls
            ),
            (3, 1, 1, 1)
        );
        let writes = row.reactor_io.frames[5];
        assert_eq!(
            (
                writes.calls_returned,
                writes.progressed_calls,
                writes.no_progress_calls,
                writes.failed_calls
            ),
            (2, 2, 0, 0)
        );
        for frame in [reads, writes] {
            assert_eq!(frame.wall_ns, Some(frame.wall_ns_known_sum));
            assert_eq!(frame.wall_unknown_calls, 0);
            if frame.thread_cpu_unknown_calls == 0 {
                assert_eq!(frame.thread_cpu_ns, Some(frame.thread_cpu_ns_known_sum));
            } else {
                assert_eq!(frame.thread_cpu_ns, None);
                assert!(frame.thread_cpu_unknown_calls <= frame.calls_returned);
            }
        }
    }
    #[test]
    fn request_observer_retains_partial_output_bytes_after_actual_write_error() {
        use std::net::Shutdown;
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let mut client = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
        let (mut socket, _) = listener.accept().unwrap();
        let observer = PublicRequestObserver::new(1).unwrap();
        let record = observer.connection().unwrap();
        let output = vec![7; IO_QUANTUM + 17];
        let mut cursor = 0;
        assert!(
            !write_available_observed(&mut socket, &output, &mut cursor, Some(&record), 5).unwrap()
        );
        let mut received = vec![0; IO_QUANTUM];
        client.read_exact(&mut received).unwrap();
        assert_eq!(received, output[..IO_QUANTUM]);
        socket.shutdown(Shutdown::Write).unwrap();
        assert!(
            write_available_observed(&mut socket, &output, &mut cursor, Some(&record), 5).is_err()
        );
        assert_eq!(cursor, IO_QUANTUM);
        record.terminal("output");
        drop(record);
        let snapshot = observer.snapshot();
        let row = &snapshot.records[0];
        assert!(row.complete && !row.response_frame_complete);
        assert_eq!(row.frames[5].bytes_written, IO_QUANTUM as u64);
        assert_eq!(row.application_bytes_written, Some(IO_QUANTUM as u64));
        assert!(!row.frames[5].complete);
        assert_eq!(row.physical_network_bytes, None);
        let io = row.reactor_io.frames[5];
        assert_eq!(
            (io.calls_returned, io.progressed_calls, io.failed_calls),
            (2, 1, 1)
        );
    }
    #[test]
    fn paid_mutation_body_budget_preserves_signed_read_service_with_rotating_callers() {
        let directory = tempfile::tempdir().unwrap();
        let settings = Settings::development(Some(super::super::now().unwrap() - 100)).unwrap();
        let owner = shared(Node::open(directory.path(), settings.clone(), 2).unwrap());
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let metrics = Arc::new(Mutex::new(PublicMetrics::default()));
        let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let signal = stop.clone();
        let counters = metrics.clone();
        let worker = thread::spawn(move || {
            serve_public_protected_v3_with_metrics(
                listener,
                owner,
                Duration::from_secs(8),
                signal,
                PublicServer::new(identity(71), policy).unwrap(),
                counters,
            )
            .unwrap()
        });
        let sizes = [
            MAX_BODY,
            (MAX_PAID_BODY_BYTES - READ_BODY_RESERVE) / 3 - MAX_BODY,
        ];
        let mut held = Vec::new();
        for (index, size) in sizes.into_iter().enumerate() {
            let caller = identity(80 + index as u8);
            let mut h = hello(1, size);
            h.caller = digest(caller.public_key()).unwrap();
            held.push(paid_grant(address, h, &caller, policy).unwrap());
        }
        assert_eq!(
            metrics.lock().unwrap().peak_paid_body_bytes,
            MAX_PAID_BODY_BYTES - READ_BODY_RESERVE
        );
        let caller = identity(83);
        let mut h = hello(1, 1);
        h.caller = digest(caller.public_key()).unwrap();
        assert!(paid_grant(address, h, &caller, policy).is_err());
        let (reply, existing, cpu_observation) = call_public_protected_v3_with_cpu_observation(
            address,
            &Request::Head,
            &settings,
            identity(71).public_key(),
            &identity(84),
            policy,
        );
        let reply = reply.unwrap();
        assert!(reply.ok);
        // A real signed-Cookie loopback client completed the original full
        // admission flow, not a synthetic nonce/search-only implementation.
        assert!(cpu_observation.solution_found);
        assert!(cpu_observation.solution_trials > 0);
        assert_eq!(cpu_observation.solution_trials, existing.solution_trials);
        assert_eq!(
            cpu_observation.solution_search_wall_ns,
            existing.solution_search_ns
        );
        assert_eq!(
            cpu_observation.solution_search_thread_cpu_ns,
            existing.solution_search_thread_cpu_ns
        );
        assert!(cpu_observation.client_wall_ns >= existing.total_elapsed_ns);
        if let (Some(search), Some(all)) = (
            cpu_observation.solution_search_thread_cpu_ns,
            cpu_observation.client_thread_cpu_ns,
        ) {
            assert!(
                search <= all,
                "ticket search cannot exceed full caller CPU interval"
            );
        }
        if let Some(actual) = cpu_observation.client_thread_cpu_ns {
            assert!(actual > 0);
        }
        assert_eq!(cpu_observation.failed_stage, None);
        // Source/test-run scoped P2 evidence from an actual original signed
        // V3 loopback Head, not a Python synthetic Cookie or a GPU price.
        // The destination is create-only; a previous failed receipt is never
        // silently replaced by a later test invocation.
        let p2_cost = json!({
            "schema": "public-v3-original-client-cpu-smoke-v1",
            "profile": hex::encode(policy.id()),
            "operation": "Head",
            "signed_original_cookie_completed": true,
            "client": cpu_observation,
            "existing_phase_metrics": existing,
            "receiver_w1_cpu_ns": null,
            "hardware_gpu_price": null,
            "independent_accepted": false,
            "production_activation": false,
        });
        println!("{p2_cost}");
        if let Some(path) = std::env::var_os("TRNM_P2_V3_COST_REPORT") {
            use std::io::Write;
            let mut file = std::fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(path)
                .unwrap();
            file.write_all(serde_json::to_string_pretty(&p2_cost).unwrap().as_bytes())
                .unwrap();
            file.write_all(b"\n").unwrap();
            file.sync_all().unwrap();
        }
        assert_eq!(reply.value["height"], 0);
        drop(held);
        stop.store(true, Ordering::Release);
        let m = worker.join().unwrap();
        assert_eq!(m.paid_body_capacity_refusals, 0);
        assert_eq!(m.pending_grant_closed, 1);
        assert_eq!(
            m.pending_grant_entered,
            m.pending_grant_granted + m.pending_grant_closed
        );
        assert_eq!(m.completed_read, 1);
        assert_eq!(m.work_started, 0);
        assert!(m.peak_paid_body_bytes <= MAX_PAID_BODY_BYTES);
        assert_eq!(m.paid_body_reserved_bytes_after_shutdown, 0);
        assert_eq!(m.mutating_grants_after_shutdown, 0);
        assert_eq!(m.read_grants_after_shutdown, 0);
    }
    #[test]
    fn paid_mutation_grants_are_global_across_identity_rotation_and_release_on_eof() {
        let directory = tempfile::tempdir().unwrap();
        let clock = super::super::now().unwrap();
        let settings = Settings::development(Some(clock - 100)).unwrap();
        let source = Node::open(directory.path(), settings.clone(), 2).unwrap();
        let packet = source
            .make(
                source.active().unwrap().0,
                vec![],
                crate::development_public(0).unwrap(),
                clock - 50,
                4096,
            )
            .unwrap();
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let metrics = Arc::new(Mutex::new(PublicMetrics::default()));
        let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let signal = stop.clone();
        let counters = metrics.clone();
        let worker = thread::spawn(move || {
            serve_public_protected_v3_with_metrics(
                listener,
                shared(source),
                Duration::from_secs(8),
                signal,
                PublicServer::new(identity(71), policy).unwrap(),
                counters,
            )
            .unwrap()
        });
        let mut held = Vec::new();
        for index in 0..MAX_MUTATING_GRANTS {
            let caller = identity(80 + index as u8);
            let mut h = hello(1, 1);
            h.caller = digest(caller.public_key()).unwrap();
            held.push(paid_grant(address, h, &caller, policy).unwrap());
        }
        let caller = identity(90);
        let mut h = hello(1, 1);
        h.caller = digest(caller.public_key()).unwrap();
        assert!(paid_grant(address, h, &caller, policy).is_err());
        let reply = call_public_protected_v3(
            address,
            &Request::Head,
            &settings,
            identity(71).public_key(),
            &identity(91),
            policy,
        )
        .unwrap();
        assert!(reply.ok);
        drop(held);
        wait_metric(&metrics, |m| {
            m.retained_phase_errors.get("body").copied().unwrap_or(0) >= MAX_MUTATING_GRANTS as u64
        });
        let reply = call_public_protected_v3(
            address,
            &Request::Submit {
                packet: hex::encode(packet.encode().unwrap()),
            },
            &settings,
            identity(71).public_key(),
            &identity(92),
            policy,
        )
        .unwrap();
        assert!(reply.ok, "{}", reply.value);
        stop.store(true, Ordering::Release);
        let m = worker.join().unwrap();
        assert_eq!(m.lane_capacity_refusals, 0);
        assert_eq!(m.pending_grant_closed, 1);
        assert_eq!(
            m.pending_grant_entered,
            m.pending_grant_granted + m.pending_grant_closed
        );
        assert_eq!(m.peak_mutating_grants, MAX_MUTATING_GRANTS);
        assert_eq!(m.work_started, 1);
        assert_eq!(m.work_finished, 1);
        assert_eq!(m.work_failed, 0);
        assert_eq!(m.completed_submit, 1);
        assert_eq!(m.mutating_grants_after_shutdown, 0);
        assert_eq!(m.paid_body_reserved_bytes_after_shutdown, 0);
    }
    #[test]
    fn write_half_closed_or_disconnected_signed_submits_waiting_or_queued_do_not_start_work() {
        let directory = tempfile::tempdir().unwrap();
        let clock = super::super::now().unwrap();
        let settings = Settings::development(Some(clock - 100)).unwrap();
        let source = Node::open(directory.path(), settings.clone(), 2).unwrap();
        let packet = source
            .make(
                source.active().unwrap().0,
                vec![],
                crate::development_public(0).unwrap(),
                clock - 50,
                4096,
            )
            .unwrap();
        let request = Request::Submit {
            packet: hex::encode(packet.encode().unwrap()),
        };
        let raw = serde_json::to_vec(&request).unwrap();
        let owner = shared(source);
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let metrics = Arc::new(Mutex::new(PublicMetrics::default()));
        let observer = PublicRequestObserver::new(8).unwrap();
        let records = observer.clone();
        let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let (signal, counters, node) = (stop.clone(), metrics.clone(), owner.clone());
        let worker = thread::spawn(move || {
            serve_public_protected_v3_with_request_observer(
                listener,
                node,
                Duration::from_secs(8),
                signal,
                PublicServer::new(identity(71), policy).unwrap(),
                counters,
                records,
            )
            .unwrap()
        });
        assert!(
            call_public_protected_v3(
                address,
                &Request::Head,
                &settings,
                identity(71).public_key(),
                &identity(72),
                policy
            )
            .unwrap()
            .ok
        );
        let locked = owner.lock().unwrap();
        let before = locked.active().unwrap();
        let mut h = hello(1, raw.len());
        h.digest = hash(b"public-request-body-v3", &[&raw]);
        let mut sockets = Vec::new();
        // Same original 3 requests/bytes/queues, with two paid grants per caller.
        for index in 0..3 {
            let caller = identity(80 + index / 2);
            h.caller = digest(caller.public_key()).unwrap();
            let mut socket = paid_grant(address, h, &caller, policy).unwrap();
            socket.write_all(&raw).unwrap();
            sockets.push(socket);
        }
        // Initial Head was one task. Two Submit workers are waiting for this
        // actual owner lock, leaving the third preserved request in the queue.
        wait_metric(&metrics, |m| {
            m.tasks_enqueued == 4 && m.tasks_dequeued == 3 && m.mutation_cpu_reservations == 2
        });
        // Observe cancellation of the queued request before releasing either
        // dispatched worker. The owner lock blocks native work, but cancelled
        // workers can still return and dequeue another task while the reactor
        // is observing the remaining socket shutdowns. Without this ordering,
        // the third request may legitimately reserve and settle CPU before its
        // cancellation is observed, changing the intended two-dispatched/one-
        // queued test case without starting any native work.
        sockets[2].shutdown(std::net::Shutdown::Both).unwrap();
        wait_metric(&metrics, |m| m.disconnected_await_requests == 1);
        assert_eq!(metrics.lock().unwrap().mutation_cpu_reservations, 2);
        sockets[0].shutdown(std::net::Shutdown::Write).unwrap();
        sockets[1].shutdown(std::net::Shutdown::Both).unwrap();
        wait_metric(&metrics, |m| m.disconnected_await_requests == 3);
        // Keep the first caller's read half open: it receives EOF because the
        // server explicitly cancels R2 write-half-closed requests.
        assert!(client_frame(
            &mut sockets[0],
            MAX_RESPONSE,
            Instant::now() + Duration::from_secs(2)
        )
        .is_err());
        drop(sockets);
        drop(locked);
        wait_metric(&metrics, |m| m.abandoned_tasks == 3);
        assert_eq!(metrics.lock().unwrap().work_started, 0);
        assert_eq!(owner.lock().unwrap().active().unwrap(), before);
        let reply = call_public_protected_v3(
            address,
            &request,
            &settings,
            identity(71).public_key(),
            &identity(81),
            policy,
        )
        .unwrap();
        assert!(reply.ok, "{}", reply.value);
        assert_eq!(owner.lock().unwrap().stats().unwrap()["height"], 1);
        stop.store(true, Ordering::Release);
        let m = worker.join().unwrap();
        assert_eq!(m.disconnected_await_requests, 3);
        assert_eq!(m.abandoned_tasks, 3);
        assert_eq!(m.work_started, 1);
        assert_eq!(m.completed_submit, 1);
        assert_eq!(m.mutating_grants_after_shutdown, 0);
        assert_eq!(m.output_reserved_bytes_after_shutdown, 0);
        let snapshot = observer.snapshot();
        assert!(snapshot.coverage_complete());
        assert_eq!(m.mutation_cpu_reservations, 3);
        assert_eq!(
            snapshot
                .records
                .iter()
                .filter(|row| row.cpu_settlement.is_some())
                .count(),
            3,
            "both actually dispatched cancellations and the later success settle once"
        );
        assert_eq!(
            snapshot
                .records
                .iter()
                .filter_map(|row| row.cpu_settlement)
                .map(|actual| actual.total_cpu_ns.unwrap())
                .sum::<u64>(),
            m.mutation_cpu_charged_ns,
            "per-request samples retain cancelled work and equal the original paid CPU total"
        );
        let abandoned: Vec<_> = snapshot
            .records
            .iter()
            .filter(|row| row.dispatch_error_code == Some("PUBLIC_REQUEST_CANCELLED"))
            .collect();
        assert_eq!(abandoned.len(), 2);
        for row in abandoned {
            assert_eq!(row.dispatch_accepted, Some(false));
            assert!(!row.response_frame_complete);
            assert!(!row.full_work_started);
            let phase = row
                .submit_phases
                .iter()
                .find(|phase| phase.phase == SubmitPhase::CpuSettle)
                .unwrap();
            assert!(phase.started && phase.completed);
            assert_eq!(phase.accepted, Some(true));
            assert!(phase.wall_ns.is_some());
            assert!(row.cpu_settlement.unwrap().budget_settled);
            let actual = row.cpu_settlement.unwrap();
            let signal = row.cancellation.first_flag_transition.unwrap();
            assert_eq!(signal.source, "peer_write_closed");
            assert_eq!(signal.phase, "work");
            assert!(row.cancellation.observed_signal_calls >= 1);
            assert!(row.cancellation.worker_entered && row.cancellation.worker_returned);
            let signal_before = signal.before_ns.unwrap();
            let signal_after = signal.after_ns.unwrap();
            assert!(row.cancellation.worker_entered_ns.unwrap() <= signal_before);
            assert!(signal_before <= signal_after);
            assert!(signal_after <= row.lifecycle.connection_closed_ns.unwrap());
            assert!(row.cancellation.worker_returned_ns.unwrap() >= phase.ended_ns.unwrap());
            assert_eq!(actual.owner_cpu_ns, row.dispatch_thread_cpu_ns);
            assert_eq!(
                actual.total_cpu_ns,
                actual
                    .owner_cpu_ns
                    .zip(actual.scoped_worker_cpu_ns)
                    .and_then(|(owner, workers)| owner.checked_add(workers))
            );
        }
        let skipped: Vec<_> = snapshot
            .records
            .iter()
            .filter(|row| row.operation == Some(1) && !row.dispatch_started)
            .collect();
        assert_eq!(skipped.len(), 1);
        assert!(skipped[0].cpu_settlement.is_none());
        let signal = skipped[0].cancellation.first_flag_transition.unwrap();
        assert_eq!(signal.source, "peer_write_closed");
        assert!(skipped[0].cancellation.worker_entered && skipped[0].cancellation.worker_returned);
        assert!(skipped[0].cancellation.worker_returned_ns.unwrap() >= signal.before_ns.unwrap());
        assert!(
            !skipped[0]
                .submit_phases
                .iter()
                .find(|phase| phase.phase == SubmitPhase::CpuSettle)
                .unwrap()
                .started
        );
        assert!(snapshot
            .records
            .iter()
            .all(|row| row.cancellation.worker_returned));
        assert_eq!(
            snapshot
                .records
                .iter()
                .filter(|row| row
                    .cancellation
                    .first_flag_transition
                    .is_some_and(|event| event.source == "connection_cleanup"))
                .count(),
            2,
            "the successful Head and Submit cleanup are not cancellation successes"
        );
        println!(
            "TRNM_PUBLIC_CANCELLATION_SNAPSHOT {}",
            serde_json::to_string(&snapshot).unwrap()
        );
    }
    #[test]
    fn disconnecting_paid_requests_waiting_for_queue_cancels_without_starting_work() {
        let directory = tempfile::tempdir().unwrap();
        let clock = super::super::now().unwrap();
        let settings = Settings::development(Some(clock - 100)).unwrap();
        let source = Node::open(directory.path(), settings.clone(), 2).unwrap();
        let packet = source
            .make(
                source.active().unwrap().0,
                vec![],
                crate::development_public(0).unwrap(),
                clock - 50,
                4096,
            )
            .unwrap();
        let request = Request::Submit {
            packet: hex::encode(packet.encode().unwrap()),
        };
        let raw = serde_json::to_vec(&request).unwrap();
        let owner = shared(source);
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let metrics = Arc::new(Mutex::new(PublicMetrics::default()));
        let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let (signal, counters, node) = (stop.clone(), metrics.clone(), owner.clone());
        let worker = thread::spawn(move || {
            serve_public_protected_v3_with_metrics(
                listener,
                node,
                Duration::from_secs(8),
                signal,
                PublicServer::new(identity(71), policy).unwrap(),
                counters,
            )
            .unwrap()
        });
        assert!(
            call_public_protected_v3(
                address,
                &Request::Head,
                &settings,
                identity(71).public_key(),
                &identity(72),
                policy
            )
            .unwrap()
            .ok
        );
        let locked = owner.lock().unwrap();
        let before = locked.active().unwrap();
        let mut h = hello(1, raw.len());
        h.digest = hash(b"public-request-body-v3", &[&raw]);
        let mut sockets = Vec::new();
        // Same original 8 requests/bytes/queues, with two paid grants per caller.
        for index in 0..8 {
            let caller = identity(80 + index / 2);
            h.caller = digest(caller.public_key()).unwrap();
            let mut socket = paid_grant(address, h, &caller, policy).unwrap();
            socket.write_all(&raw).unwrap();
            sockets.push(socket);
        }
        // Initial Head was one task. Two Submit workers are waiting for this
        // actual owner lock, leaving two in the channel and four inside bounded pending connections.
        wait_metric(&metrics, |m| {
            m.tasks_enqueued == 5 && m.tasks_dequeued == 3 && m.peak_pending_enqueue == 4
        });
        sockets[0].shutdown(std::net::Shutdown::Write).unwrap();
        for socket in &sockets[1..] {
            socket.shutdown(std::net::Shutdown::Both).unwrap();
        }
        wait_metric(&metrics, |m| m.disconnected_await_requests == 8);
        // Keep the first caller's read half open: it receives EOF because the
        // server explicitly cancels R2 write-half-closed requests.
        assert!(client_frame(
            &mut sockets[0],
            MAX_RESPONSE,
            Instant::now() + Duration::from_secs(2)
        )
        .is_err());
        drop(sockets);
        drop(locked);
        wait_metric(&metrics, |m| m.abandoned_tasks == 4);
        assert_eq!(metrics.lock().unwrap().work_started, 0);
        assert_eq!(owner.lock().unwrap().active().unwrap(), before);
        let reply = call_public_protected_v3(
            address,
            &request,
            &settings,
            identity(71).public_key(),
            &identity(81),
            policy,
        )
        .unwrap();
        assert!(reply.ok, "{}", reply.value);
        assert_eq!(owner.lock().unwrap().stats().unwrap()["height"], 1);
        stop.store(true, Ordering::Release);
        let m = worker.join().unwrap();
        assert_eq!(m.disconnected_await_requests, 8);
        assert_eq!(m.disconnected_before_enqueue, 4);
        assert_eq!(m.abandoned_tasks, 4);
        assert_eq!(m.work_started, 1);
        assert_eq!(m.completed_submit, 1);
        assert_eq!(m.mutating_grants_after_shutdown, 0);
        assert_eq!(m.output_reserved_bytes_after_shutdown, 0);
    }
    #[test]
    fn completed_input_boundary_rejects_tail_without_consuming_pending_frame() {
        for half_close in [false, true] {
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            let mut caller = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
            let (socket, _) = listener.accept().unwrap();
            socket.set_nonblocking(true).unwrap();
            let cancelled = AtomicBool::new(false);
            let metrics = Mutex::new(PublicMetrics::default());
            caller_write_half_alive(&socket, &cancelled, &metrics, None, "work").unwrap();
            assert!(!cancelled.load(Ordering::Acquire));
            caller.write_all(b"X").unwrap();
            if half_close {
                caller.shutdown(std::net::Shutdown::Write).unwrap();
            }
            // Establish actual socket arrival, without consuming the byte or
            // interpreting a buffered pending frame as a completed body tail.
            socket.set_nonblocking(false).unwrap();
            socket
                .set_read_timeout(Some(Duration::from_secs(2)))
                .unwrap();
            assert_eq!(socket.peek(&mut [0; 1]).unwrap(), 1);
            socket.set_nonblocking(true).unwrap();
            assert!(caller_write_half_open(&socket, false).unwrap());
            let error =
                caller_write_half_alive(&socket, &cancelled, &metrics, None, "work").unwrap_err();
            assert!(error.is(crate::ErrorCode::PublicTrailingInput));
            assert_eq!(error.kind(), crate::ErrorKind::Transport);
            assert!(cancelled.load(Ordering::Acquire));
            assert_eq!(metrics.lock().unwrap().disconnected_await_requests, 0);
            let mut byte = [0; 1];
            assert_eq!(socket.peek(&mut byte).unwrap(), 1);
            assert_eq!(byte, *b"X");
        }
    }
    #[test]
    fn early_complete_body_waiting_for_ready_preserves_signed_native_submission() {
        let directory = tempfile::tempdir().unwrap();
        let clock = super::super::now().unwrap();
        let settings = Settings::development(Some(clock - 100)).unwrap();
        let source = Node::open(directory.path(), settings.clone(), 2).unwrap();
        let packet = source
            .make(
                source.active().unwrap().0,
                vec![],
                crate::development_public(0).unwrap(),
                clock - 50,
                4096,
            )
            .unwrap();
        let raw = serde_json::to_vec(&Request::Submit {
            packet: hex::encode(packet.encode().unwrap()),
        })
        .unwrap();
        let owner = shared(source);
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let metrics = Arc::new(Mutex::new(PublicMetrics::default()));
        let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let (signal, counters, node) = (stop.clone(), metrics.clone(), owner.clone());
        let worker = thread::spawn(move || {
            serve_public_protected_v3_with_metrics(
                listener,
                node,
                Duration::from_secs(8),
                signal,
                PublicServer::new(identity(71), policy).unwrap(),
                counters,
            )
            .unwrap()
        });
        let mut held = Vec::new();
        for index in 0..8 {
            let caller = identity(80 + index);
            let mut h = hello(1, 1);
            h.caller = digest(caller.public_key()).unwrap();
            held.push(paid_grant(address, h, &caller, policy).unwrap());
        }
        let caller = identity(90);
        let mut h = hello(1, raw.len());
        h.caller = digest(caller.public_key()).unwrap();
        h.digest = hash(b"public-request-body-v3", &[&raw]);
        let (mut socket, cookie, _, deadline) =
            paid_solution_only(address, h, &caller, policy).unwrap();
        client_write(&mut socket, &raw, deadline).unwrap();
        wait_metric(&metrics, |m| m.pending_grant_entered == 9);
        // An actual independent read forces further reactor progress while all
        // mutation grants are still held and the early body is in the socket.
        assert!(
            call_public_protected_v3(
                address,
                &Request::Head,
                &settings,
                identity(71).public_key(),
                &identity(91),
                policy,
            )
            .unwrap()
            .ok
        );
        {
            let m = metrics.lock().unwrap();
            assert_eq!(m.pending_grant_entered, 10);
            assert_eq!(m.pending_grant_granted, 9);
            assert_eq!(m.pending_grant_closed, 0);
            assert_eq!(m.work_started, 0);
            assert_eq!(m.mutation_cpu_reservations, 0);
            assert_eq!(
                m.body_bytes_received,
                serde_json::to_vec(&Request::Head).unwrap().len() as u64
            );
        }
        drop(held.pop());
        let ready: Value =
            serde_json::from_slice(&client_frame(&mut socket, 256, deadline).unwrap()).unwrap();
        assert_eq!(ready["cookie_digest"], hex::encode(cookie.id().unwrap()));
        // Do not send a second body: the pending bytes must now be read by the
        // ordinary bounded body stage and complete genuine native verification.
        let response: Response = serde_json::from_slice(
            &client_frame(
                &mut socket,
                response_maximum(1),
                Instant::now() + Duration::from_secs(2),
            )
            .unwrap(),
        )
        .unwrap();
        verify_hex_strict(
            identity(71).public_key(),
            &response.message().unwrap(),
            &response.signature,
        )
        .unwrap();
        assert!(response.ok, "{}", response.value);
        assert_eq!(owner.lock().unwrap().stats().unwrap()["height"], 1);
        drop((socket, held));
        stop.store(true, Ordering::Release);
        let m = worker.join().unwrap();
        assert_eq!(m.work_started, 1);
        assert_eq!(m.completed_submit, 1);
        assert_eq!(m.mutation_cpu_reservations, 1);
        assert_eq!(m.mutation_cpu_in_flight_after_shutdown, 0);
        assert_eq!(m.mutation_cpu_clock_failures, 0);
        assert_eq!(m.mutating_grants_after_shutdown, 0);
        assert_eq!(m.read_grants_after_shutdown, 0);
        assert_eq!(m.paid_body_reserved_bytes_after_shutdown, 0);
        assert_eq!(m.output_reserved_bytes_after_shutdown, 0);
    }
    #[test]
    fn trailing_input_after_complete_body_cancels_without_starting_work() {
        for half_close in [false, true] {
            let directory = tempfile::tempdir().unwrap();
            let clock = super::super::now().unwrap();
            let settings = Settings::development(Some(clock - 100)).unwrap();
            let source = Node::open(directory.path(), settings.clone(), 2).unwrap();
            let packet = source
                .make(
                    source.active().unwrap().0,
                    vec![],
                    crate::development_public(0).unwrap(),
                    clock - 50,
                    4096,
                )
                .unwrap();
            let request = Request::Submit {
                packet: hex::encode(packet.encode().unwrap()),
            };
            let raw = serde_json::to_vec(&request).unwrap();
            let owner = shared(source);
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            let address = listener.local_addr().unwrap();
            let stop = Arc::new(AtomicBool::new(false));
            let metrics = Arc::new(Mutex::new(PublicMetrics::default()));
            let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
            let (signal, counters, node) = (stop.clone(), metrics.clone(), owner.clone());
            let server = PublicServer::new(identity(71), policy).unwrap();
            let cpu_domain = server.mutation_cpu_domain();
            let worker = thread::spawn(move || {
                serve_public_protected_v3_with_metrics(
                    listener,
                    node,
                    Duration::from_secs(8),
                    signal,
                    server,
                    counters,
                )
                .unwrap()
            });
            assert!(
                call_public_protected_v3(
                    address,
                    &Request::Head,
                    &settings,
                    identity(71).public_key(),
                    &identity(72),
                    policy
                )
                .unwrap()
                .ok
            );
            let locked = owner.lock().unwrap();
            let before = locked.active().unwrap();
            let mut h = hello(1, raw.len());
            h.digest = hash(b"public-request-body-v3", &[&raw]);
            let mut sockets = Vec::new();
            // Retain all eight original trailing-input requests with two per caller.
            for index in 0..8 {
                let caller = identity(80 + index / 2);
                h.caller = digest(caller.public_key()).unwrap();
                let mut socket = paid_grant(address, h, &caller, policy).unwrap();
                socket.write_all(&raw).unwrap();
                sockets.push(socket);
            }
            // Initial Head was one task. Two Submit workers are waiting for this
            // actual owner lock, leaving two in the channel and four inside bounded pending connections.
            wait_metric(&metrics, |m| {
                m.tasks_enqueued == 5 && m.tasks_dequeued == 3 && m.peak_pending_enqueue == 4
            });
            // The entire declared body was already received and queued. Extra bytes
            // are not another request; they must not hide a subsequent TCP FIN.
            for socket in &mut sockets {
                socket.write_all(b"X").unwrap();
                if half_close {
                    socket.shutdown(std::net::Shutdown::Write).unwrap();
                }
            }
            wait_metric(&metrics, |m| {
                m.retained_phase_errors.get("queue").copied().unwrap_or(0)
                    + m.retained_phase_errors.get("work").copied().unwrap_or(0)
                    == 8
            });
            // Both open and half-closed callers lose the malformed transport. The
            // original task obligation remains until its existing worker settles.
            assert!(client_frame(
                &mut sockets[0],
                MAX_RESPONSE,
                Instant::now() + Duration::from_secs(2)
            )
            .is_err());
            drop(sockets);
            drop(locked);
            wait_metric(&metrics, |m| m.abandoned_tasks == 4);
            assert_eq!(metrics.lock().unwrap().work_started, 0);
            assert_eq!(owner.lock().unwrap().active().unwrap(), before);
            let reply = call_public_protected_v3(
                address,
                &request,
                &settings,
                identity(71).public_key(),
                &identity(81),
                policy,
            )
            .unwrap();
            assert!(reply.ok, "{}", reply.value);
            assert_eq!(owner.lock().unwrap().stats().unwrap()["height"], 1);
            stop.store(true, Ordering::Release);
            let m = worker.join().unwrap();
            assert_eq!(m.disconnected_await_requests, 0);
            assert_eq!(m.disconnected_before_enqueue, 0);
            assert_eq!(m.abandoned_tasks, 4);
            assert_eq!(m.work_started, 1);
            assert_eq!(m.completed_submit, 1);
            assert_eq!(m.mutating_grants_after_shutdown, 0);
            assert_eq!(m.output_reserved_bytes_after_shutdown, 0);
            // Dequeue precedes its alive/reserve check. Cancellation may race
            // any of the four actually queued mutations; only the final valid
            // retry must reserve. The exact account identity below governs all
            // real reservations and settlements, not a scheduler coincidence.
            assert!((1..=5).contains(&m.mutation_cpu_reservations));
            assert_eq!(m.mutation_cpu_in_flight_after_shutdown, 0);
            assert_eq!(m.mutation_cpu_clock_failures, 0);
            assert!(!m.mutation_cpu_unavailable_after_shutdown);
            assert!(m.mutation_cpu_charged_ns > 0);
            assert!(m.mutation_cpu_credit_ns_after_shutdown <= MUTATION_CPU_BURST_NS);
            let flow = cpu_domain.observe_actual_flow().unwrap().unwrap();
            assert!(flow.balance_identity_verified);
            assert_eq!(flow.live_owners, 0);
            assert_eq!(flow.booked_reservation_ns, 0);
            assert_eq!(flow.unsettled_known_live_cpu_ns, 0);
            assert_eq!(flow.settled_full_cpu_ns, m.mutation_cpu_charged_ns);
        }
    }
    #[test]
    fn eight_paid_submits_wait_for_full_queue_without_losing_body_or_absolute_deadline() {
        let directory = tempfile::tempdir().unwrap();
        let clock = super::super::now().unwrap();
        let settings = Settings::development(Some(clock - 100)).unwrap();
        let source = Node::open(directory.path(), settings.clone(), 2).unwrap();
        let parent = source.active().unwrap().0;
        let packets: Vec<_> = (0..MAX_MUTATING_GRANTS)
            .map(|index| {
                source
                    .make(
                        parent,
                        vec![],
                        crate::development_public(index as u64).unwrap(),
                        clock - 50,
                        4096,
                    )
                    .unwrap()
            })
            .collect();
        let owner = shared(source);
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let metrics = Arc::new(Mutex::new(PublicMetrics::default()));
        let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let (signal, counters, node) = (stop.clone(), metrics.clone(), owner.clone());
        let worker = thread::spawn(move || {
            serve_public_protected_v3_with_metrics(
                listener,
                node,
                Duration::from_secs(12),
                signal,
                PublicServer::new(identity(71), policy).unwrap(),
                counters,
            )
            .unwrap()
        });
        assert!(
            call_public_protected_v3(
                address,
                &Request::Head,
                &settings,
                identity(71).public_key(),
                &identity(72),
                policy
            )
            .unwrap()
            .ok
        );
        let locked = owner.lock().unwrap();
        let mut sockets = Vec::new();
        for (index, packet) in packets.iter().enumerate() {
            let raw = serde_json::to_vec(&Request::Submit {
                packet: hex::encode(packet.encode().unwrap()),
            })
            .unwrap();
            let caller = identity(80 + index as u8);
            let mut h = hello(1, raw.len());
            h.caller = digest(caller.public_key()).unwrap();
            h.digest = hash(b"public-request-body-v3", &[&raw]);
            let mut socket = paid_grant(address, h, &caller, policy).unwrap();
            socket.write_all(&raw).unwrap();
            sockets.push(socket);
        }
        wait_metric(&metrics, |m| {
            m.tasks_enqueued == 5
                && m.tasks_dequeued == 3
                && m.peak_pending_enqueue == 4
                && m.queue_backpressure_events >= 4
        });
        // The two workers and two channel slots are occupied. Four complete paid
        // requests retain their permits inside bounded connections, not a new queue.
        assert_eq!(metrics.lock().unwrap().queue_refusals, 0);
        drop(locked);
        for (socket, packet) in sockets.iter_mut().zip(&packets) {
            let bytes = client_frame(
                socket,
                MAX_RESPONSE,
                Instant::now() + Duration::from_secs(3),
            )
            .unwrap();
            let response: Response = serde_json::from_slice(&bytes).unwrap();
            assert_eq!(response.profile, hex::encode(policy.id()));
            verify_hex_strict(
                identity(71).public_key(),
                &response.message().unwrap(),
                &response.signature,
            )
            .unwrap();
            assert!(response.ok, "{}", response.value);
            assert_eq!(response.value["block"], hex::encode(packet.id().unwrap()));
        }
        drop(sockets);
        stop.store(true, Ordering::Release);
        let m = worker.join().unwrap();
        assert_eq!(m.work_started, 8);
        assert_eq!(m.work_finished, 8);
        assert_eq!(m.work_failed, 0);
        assert_eq!(m.completed_submit, 8);
        assert_eq!(m.queue_refusals, 0);
        assert_eq!(m.enqueued_after_backpressure, 4);
        assert!(m.queue_wait_ns > 0);
        assert_eq!(m.peak_mutating_grants, MAX_MUTATING_GRANTS);
        assert_eq!(m.paid_body_reserved_bytes_after_shutdown, 0);
        assert_eq!(m.output_reserved_bytes_after_shutdown, 0);
        assert_eq!(m.mutating_grants_after_shutdown, 0);
        assert_eq!(m.read_grants_after_shutdown, 0);
    }
    #[test]
    fn queue_backpressure_preserves_deadline_and_releases_permits_on_drop() {
        let settings = Settings::development(Some(1)).unwrap();
        let server = server();
        let cookie = server
            .cookie(&settings, hello(2, 1), "127.0.0.1:1".parse().unwrap())
            .unwrap();
        let body_pool = Arc::new(Mutex::new(0));
        let lane_pool = Arc::new(Mutex::new(0));
        let metrics = Mutex::new(PublicMetrics::default());
        let (sender, receiver) = mpsc::sync_channel(2);
        let dequeues = QueueDequeueGeneration::default();
        let ready_at = Instant::now();
        let deadline = ready_at + Duration::from_millis(WORK_MS);
        let make_task = |id| {
            Box::new(Task {
                observation: None,
                _permit: BufferPermit::acquire(body_pool.clone(), 3, MAX_PAID_BODY_BYTES).unwrap(),
                _lane_permit: Arc::new(PaidLanePermit {
                    _global: BufferPermit::acquire(lane_pool.clone(), 1, MAX_READ_GRANTS).unwrap(),
                    _caller: None,
                }),
                id,
                cookie: cookie.clone(),
                raw_body: serde_json::to_vec(&Request::Head).unwrap(),
                ready_at,
                backpressure_seen: false,
                last_full_generation: None,
                deadline,
                cancelled: Arc::new(AtomicBool::new(false)),
            })
        };
        assert!(matches!(
            enqueue_paid_task(make_task(1), &sender, &metrics, &dequeues).unwrap(),
            Stage::Await
        ));
        assert!(matches!(
            enqueue_paid_task(make_task(2), &sender, &metrics, &dequeues).unwrap(),
            Stage::Await
        ));
        let mut task = make_task(3);
        for _ in 0..4 {
            let Stage::Enqueue(pending) =
                enqueue_paid_task(task, &sender, &metrics, &dequeues).unwrap()
            else {
                panic!("full channel must retain paid task");
            };
            assert_eq!(pending.deadline, deadline);
            assert_eq!(pending.ready_at, ready_at);
            assert!(pending.backpressure_seen);
            assert_eq!(pending.last_full_generation, Some(0));
            assert_eq!(*body_pool.lock().unwrap(), 9);
            assert_eq!(*lane_pool.lock().unwrap(), 3);
            task = pending;
        }
        task.cancelled.store(true, Ordering::Release);
        assert!(
            task_alive(task.deadline, &AtomicBool::new(false), &task.cancelled)
                .unwrap_err()
                .is(crate::ErrorCode::PublicRequestCancelled)
        );
        drop(task);
        assert_eq!(*body_pool.lock().unwrap(), 6);
        assert_eq!(*lane_pool.lock().unwrap(), 2);
        drop(receiver.try_recv().unwrap());
        drop(receiver.try_recv().unwrap());
        assert_eq!(*body_pool.lock().unwrap(), 0);
        assert_eq!(*lane_pool.lock().unwrap(), 0);
        // Only the first retry actually finds Full. Subsequent passes retain
        // the same paid task without inventing channel attempts or changing
        // any deadline or permit ownership.
        assert_eq!(metrics.lock().unwrap().queue_backpressure_events, 1);
        assert_eq!(metrics.lock().unwrap().queue_refusals, 0);
    }

    struct PaidQueueTasks {
        cookie: Cookie,
        body_pool: Arc<Mutex<usize>>,
        lane_pool: Arc<Mutex<usize>>,
        ready_at: Instant,
    }
    impl PaidQueueTasks {
        fn new() -> Self {
            let settings = Settings::development(Some(1)).unwrap();
            Self {
                cookie: server()
                    .cookie(&settings, hello(2, 1), "127.0.0.1:1".parse().unwrap())
                    .unwrap(),
                body_pool: Arc::new(Mutex::new(0)),
                lane_pool: Arc::new(Mutex::new(0)),
                ready_at: Instant::now(),
            }
        }
        fn task(&self, id: u64) -> Box<Task> {
            Box::new(Task {
                id,
                cookie: self.cookie.clone(),
                raw_body: serde_json::to_vec(&Request::Head).unwrap(),
                ready_at: self.ready_at,
                backpressure_seen: false,
                last_full_generation: None,
                deadline: self.ready_at + Duration::from_millis(WORK_MS),
                cancelled: Arc::new(AtomicBool::new(false)),
                _permit: BufferPermit::acquire(self.body_pool.clone(), 3, MAX_PAID_BODY_BYTES)
                    .unwrap(),
                _lane_permit: Arc::new(PaidLanePermit {
                    _global: BufferPermit::acquire(self.lane_pool.clone(), 1, MAX_READ_GRANTS)
                        .unwrap(),
                    _caller: None,
                }),
                observation: None,
            })
        }
        fn assert_released(&self) {
            assert_eq!(*self.body_pool.lock().unwrap(), 0);
            assert_eq!(*self.lane_pool.lock().unwrap(), 0);
        }
    }

    #[test]
    fn queue_dequeue_between_full_and_retention_does_not_hide_released_capacity() {
        let tasks = PaidQueueTasks::new();
        let metrics = Mutex::new(PublicMetrics::default());
        let dequeues = QueueDequeueGeneration::default();
        let (sender, receiver) = mpsc::sync_channel(2);
        for id in 1..=2 {
            assert!(matches!(
                enqueue_paid_task(tasks.task(id), &sender, &metrics, &dequeues).unwrap(),
                Stage::Await
            ));
        }
        let task = tasks.task(3);
        let deadline = task.deadline;
        let generation = dequeues.observed();
        let waited = elapsed_ns(task.ready_at);
        let sent = sender.try_send(*task);
        assert!(matches!(&sent, Err(TrySendError::Full(_))));
        // Exact race: a real receive frees capacity after Full but before the
        // reactor retains that result. Retention must save the PRE-send sample.
        let first = receiver.try_recv().unwrap();
        assert_eq!(first.id, 1);
        drop(first);
        dequeues.dequeued(&thread::current());
        let Stage::Enqueue(pending) =
            finish_paid_enqueue(sent, generation, waited, false, &metrics).unwrap()
        else {
            panic!("Full must retain the original task");
        };
        assert_eq!(pending.last_full_generation, Some(0));
        assert_eq!(dequeues.observed(), Some(1));
        assert_eq!(pending.deadline, deadline);
        assert!(matches!(
            enqueue_paid_task(pending, &sender, &metrics, &dequeues).unwrap(),
            Stage::Await
        ));
        for id in 2..=3 {
            let task = receiver.try_recv().unwrap();
            assert_eq!(task.id, id);
            assert_eq!(task.deadline, deadline);
            drop(task);
        }
        tasks.assert_released();
        let m = metrics.lock().unwrap();
        assert_eq!(m.tasks_enqueued, 3);
        assert_eq!(m.enqueued_after_backpressure, 1);
        assert_eq!(m.queue_backpressure_events, 1);
    }

    #[test]
    fn queue_full_hint_is_lane_local_and_worker_exit_restores_disconnected() {
        for panic_worker in [false, true] {
            let tasks = PaidQueueTasks::new();
            let metrics = Mutex::new(PublicMetrics::default());
            let dequeues = QueueDequeueGeneration::default();
            let other_lane = QueueDequeueGeneration::default();
            let (sender, receiver) = mpsc::sync_channel(2);
            for id in 1..=2 {
                assert!(matches!(
                    enqueue_paid_task(tasks.task(id), &sender, &metrics, &dequeues).unwrap(),
                    Stage::Await
                ));
            }
            let Stage::Enqueue(task) =
                enqueue_paid_task(tasks.task(3), &sender, &metrics, &dequeues).unwrap()
            else {
                panic!("full channel must retain task");
            };
            let allocation = &*task as *const Task;
            other_lane.dequeued(&thread::current());
            let Stage::Enqueue(task) =
                enqueue_paid_task(task, &sender, &metrics, &dequeues).unwrap()
            else {
                panic!("another lane cannot release this capacity");
            };
            assert_eq!(&*task as *const Task, allocation);
            assert_eq!(metrics.lock().unwrap().queue_backpressure_events, 1);
            // A new request has no prior Full result and still tries the real
            // sender; the hint never changes another request's admission.
            let fresh = enqueue_paid_task(tasks.task(4), &sender, &metrics, &dequeues).unwrap();
            assert!(matches!(&fresh, Stage::Enqueue(_)));
            assert_eq!(metrics.lock().unwrap().queue_backpressure_events, 2);
            drop(fresh);

            let reactor = thread::current();
            let worker = thread::scope(|scope| {
                scope
                    .spawn(|| {
                        let _worker = dequeues.worker_scope(&reactor);
                        drop(receiver);
                        if panic_worker {
                            panic!("queue worker exits while a Full hint is retained");
                        }
                    })
                    .join()
            });
            assert_eq!(worker.is_err(), panic_worker);
            assert_eq!(dequeues.observed(), None);
            assert_eq!(
                enqueue_paid_task(task, &sender, &metrics, &dequeues)
                    .err()
                    .unwrap()
                    .to_string(),
                "PUBLIC_QUEUE_CLOSED"
            );
            tasks.assert_released();
        }
    }

    #[test]
    fn queue_dequeue_generation_saturation_disables_hints_without_wrapping() {
        let tasks = PaidQueueTasks::new();
        let metrics = Mutex::new(PublicMetrics::default());
        let dequeues = QueueDequeueGeneration(AtomicU64::new(u64::MAX - 1));
        let (sender, receiver) = mpsc::sync_channel(2);
        for id in 1..=2 {
            assert!(matches!(
                enqueue_paid_task(tasks.task(id), &sender, &metrics, &dequeues).unwrap(),
                Stage::Await
            ));
        }
        let Stage::Enqueue(task) =
            enqueue_paid_task(tasks.task(3), &sender, &metrics, &dequeues).unwrap()
        else {
            panic!("full channel must retain task");
        };
        assert_eq!(task.last_full_generation, Some(u64::MAX - 1));
        drop(receiver.try_recv().unwrap());
        dequeues.dequeued(&thread::current());
        assert_eq!(dequeues.observed(), None);
        assert!(matches!(
            enqueue_paid_task(task, &sender, &metrics, &dequeues).unwrap(),
            Stage::Await
        ));
        drop(receiver.try_recv().unwrap());
        dequeues.dequeued(&thread::current());
        assert_eq!(dequeues.observed(), None);
        drop(receiver);
        tasks.assert_released();
    }

    fn wait_for_released_pool(pool: &Mutex<usize>) -> bool {
        let until = Instant::now() + Duration::from_secs(2);
        loop {
            if *pool.lock().unwrap() == 0 {
                return true;
            }
            if Instant::now() >= until {
                return false;
            }
            thread::yield_now();
        }
    }

    #[test]
    fn dropped_queue_task_is_not_observed_closed_before_its_last_grant_releases() {
        let settings = Settings::development(Some(1)).unwrap();
        let raw_body = serde_json::to_vec(&Request::Head).unwrap();
        let cookie = server()
            .cookie(
                &settings,
                hello(2, raw_body.len()),
                "127.0.0.1:1".parse().unwrap(),
            )
            .unwrap();
        let body_pool = Arc::new(Mutex::new(0));
        let lane_pool = Arc::new(Mutex::new(0));
        let observer = PublicRequestObserver::new(1).unwrap();
        let connection = observer.connection().unwrap();
        connection.identity(1);
        connection.request(2, [3; 32]);
        let record = connection.task();
        let ready_at = Instant::now();
        record.queue_started(ready_at);
        let task = Task {
            id: 1,
            cookie,
            _permit: BufferPermit::acquire(
                body_pool.clone(),
                raw_body.len() * 3,
                MAX_PAID_BODY_BYTES,
            )
            .unwrap(),
            _lane_permit: Arc::new(PaidLanePermit {
                _global: BufferPermit::acquire(lane_pool.clone(), 1, MAX_READ_GRANTS).unwrap(),
                _caller: None,
            }),
            raw_body,
            ready_at,
            backpressure_seen: false,
            last_full_generation: None,
            deadline: ready_at + Duration::from_millis(WORK_MS),
            cancelled: Arc::new(AtomicBool::new(true)),
            observation: Some(record),
        };
        connection.terminal_error("shutdown", &"PUBLIC_REQUEST_CANCELLED".into());
        drop(connection);
        let (sender, receiver) = mpsc::sync_channel(2);
        sender.send(task).ok().unwrap();
        drop(sender);

        // Dropping this real queue releases its body allowance and then blocks
        // in the last grant's real destructor. The first release proves that
        // the drop has actually started; no sleep or assumed scheduling order.
        let held = lane_pool.lock().unwrap();
        let worker = thread::spawn(move || drop(receiver));
        let cleanup_started = wait_for_released_pool(&body_pool);
        let while_held = observer.snapshot();
        let reserved = *held;
        drop(held);
        worker.join().unwrap();

        assert!(cleanup_started);
        assert_eq!(reserved, 1);
        let row = &while_held.records[0];
        assert!(row.connection_closed);
        assert!(!row.task_closed && !row.complete);
        assert_eq!(row.terminal_error_code, Some("PUBLIC_REQUEST_CANCELLED"));
        assert_eq!(row.dispatch_accepted, None);
        let after = observer.snapshot();
        assert_eq!(after.measurement_failures, 0);
        assert!(after.records[0].task_closed && after.records[0].complete);
        assert_eq!(*body_pool.lock().unwrap(), 0);
        assert_eq!(*lane_pool.lock().unwrap(), 0);
    }

    #[test]
    fn connection_is_not_observed_closed_before_its_original_slot_releases() {
        let settings = Settings::development(Some(1)).unwrap();
        let raw_body = serde_json::to_vec(&Request::Head).unwrap();
        let cookie = server()
            .cookie(
                &settings,
                hello(2, raw_body.len()),
                "127.0.0.1:1".parse().unwrap(),
            )
            .unwrap();
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let _client = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
        let (socket, peer) = listener.accept().unwrap();
        let body_pool = Arc::new(Mutex::new(0));
        let slots = Arc::new(Mutex::new(0));
        let observer = PublicRequestObserver::new(1).unwrap();
        let record = observer.connection().unwrap();
        record.identity(1);
        record.request(2, [3; 32]);
        record.terminal_error("body", &"PUBLIC_REQUEST_DEADLINE".into());
        let cancelled = Arc::new(AtomicBool::new(false));
        let deadline = Instant::now() + Duration::from_millis(BODY_MS);
        let conn = Connection {
            id: 1,
            socket,
            peer,
            deadline,
            permit: Some(
                BufferPermit::acquire(body_pool.clone(), raw_body.len() * 3, MAX_PAID_BODY_BYTES)
                    .unwrap(),
            ),
            stage: Stage::Body {
                cookie,
                bytes: raw_body,
            },
            total_deadline: deadline,
            lane_permit: None,
            cancelled: cancelled.clone(),
            intake_lease: None,
            _connection_permit: Some(
                BufferPermit::acquire(slots.clone(), 1, MAX_CONNECTIONS).unwrap(),
            ),
            observation: Some(record),
        };

        // Body release proves that socket/stage cleanup has progressed, while
        // the original connection slot is deliberately still being reclaimed.
        let held = slots.lock().unwrap();
        let worker = thread::spawn(move || drop(conn));
        let cleanup_started = wait_for_released_pool(&body_pool);
        let while_held = observer.snapshot();
        let reserved = *held;
        drop(held);
        worker.join().unwrap();

        assert!(cleanup_started);
        assert!(cancelled.load(Ordering::Acquire));
        assert_eq!(reserved, 1);
        let row = &while_held.records[0];
        assert!(!row.connection_closed && !row.complete);
        assert_eq!(row.terminal_error_code, Some("PUBLIC_REQUEST_DEADLINE"));
        let after = observer.snapshot();
        assert_eq!(after.measurement_failures, 0);
        assert!(after.records[0].connection_closed && after.records[0].complete);
        assert_eq!(*body_pool.lock().unwrap(), 0);
        assert_eq!(*slots.lock().unwrap(), 0);
    }

    #[test]
    fn accepted_setup_error_closes_socket_before_releasing_slot_and_observation() {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let mut client = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
        client
            .set_read_timeout(Some(Duration::from_secs(2)))
            .unwrap();
        let (socket, peer) = listener.accept().unwrap();
        let intake = ListenerIntake::new();
        let slots = intake.connections.clone();
        let observer = PublicRequestObserver::new(1).unwrap();
        let accepted = AcceptedConnection {
            socket,
            intake_lease: None,
            connection_permit: Some(
                BufferPermit::acquire(slots.clone(), 1, MAX_CONNECTIONS).unwrap(),
            ),
            observation: observer.connection(),
        };
        let held = slots.lock().unwrap();
        let worker = thread::spawn(move || -> Result<()> {
            // Exercise the production setup helper's actual overflow `?`,
            // before its resources can be transferred to a Connection.
            let mut next_id = u64::MAX;
            accepted
                .into_connection(peer, &mut next_id, &intake)
                .map(|_| ())
        });
        let eof = client.read(&mut [0u8; 1]);
        let while_held = observer.snapshot();
        let reserved = *held;
        drop(held);
        let error = worker.join().unwrap().unwrap_err();

        // A real peer EOF proves socket destruction happened before the still
        // blocked permit destructor. The observer must not close before either.
        assert!(matches!(eof, Ok(0)), "{eof:?}");
        assert_eq!(error.to_string(), "PUBLIC_CONNECTION_ID");
        assert_eq!(reserved, 1);
        assert_eq!(while_held.accepted_connections_seen, 1);
        assert!(!while_held.records[0].connection_closed);
        assert!(!while_held.records[0].complete);
        assert_eq!(*slots.lock().unwrap(), 0);
        let closed = observer.snapshot();
        assert_eq!(closed.measurement_failures, 0);
        assert!(closed.records[0].connection_closed && closed.records[0].complete);
        assert!(!closed.records[0].response_frame_complete);
        assert_eq!(closed.records[0].dispatch_accepted, None);
    }

    #[test]
    fn finished_queue_and_failed_send_keep_output_owned_until_request_closes() {
        for disconnected in [false, true] {
            let output_pool = Arc::new(Mutex::new(0));
            let observer = PublicRequestObserver::new(1).unwrap();
            let connection = observer.connection().unwrap();
            connection.identity(1);
            let observation = connection.task();
            connection.terminal_error("work", &"PUBLIC_REQUEST_DEADLINE".into());
            drop(connection);
            let done = Finished {
                id: 1,
                bytes: Ok(vec![7; IO_QUANTUM]),
                permit: Some(
                    BufferPermit::acquire(output_pool.clone(), IO_QUANTUM, MAX_OUTPUT_BYTES)
                        .unwrap(),
                ),
                _observation: Some(observation),
            };
            let (sender, receiver) = mpsc::sync_channel(1);
            let assert_pending = || {
                assert_eq!(*output_pool.lock().unwrap(), IO_QUANTUM);
                let pending = observer.snapshot();
                let row = &pending.records[0];
                assert!(row.connection_closed);
                assert!(!row.task_closed && !row.complete);
                assert_eq!(row.terminal_error_code, Some("PUBLIC_REQUEST_DEADLINE"));
            };
            if disconnected {
                drop(receiver);
                let failed = sender.send(done).err().unwrap();
                assert_pending();
                drop(failed);
            } else {
                sender.send(done).ok().unwrap();
                assert_pending();
                drop(receiver);
            }
            assert_eq!(*output_pool.lock().unwrap(), 0);
            let closed = observer.snapshot();
            assert_eq!(closed.measurement_failures, 0);
            assert!(closed.records[0].task_closed && closed.records[0].complete);
        }
    }

    #[test]
    fn shutdown_joins_all_workers_and_releases_queued_permits_before_returning_first_error() {
        for panic_first in [false, true] {
            let settings = Settings::development(Some(1)).unwrap();
            let raw_body = serde_json::to_vec(&Request::Head).unwrap();
            let cookie = server()
                .cookie(
                    &settings,
                    hello(2, raw_body.len()),
                    "127.0.0.1:1".parse().unwrap(),
                )
                .unwrap();
            let body_pool = Arc::new(Mutex::new(0));
            let lane_pool = Arc::new(Mutex::new(0));
            let output_pool = Arc::new(Mutex::new(0));
            let observer = PublicRequestObserver::new(2).unwrap();
            let ready_at = Instant::now();
            let make_task = |id| {
                let connection = observer.connection().unwrap();
                connection.identity(id);
                let record = connection.task();
                record.queue_started(ready_at);
                connection.terminal_error("shutdown", &"PUBLIC_REQUEST_CANCELLED".into());
                drop(connection);
                Task {
                    id,
                    cookie: cookie.clone(),
                    raw_body: raw_body.clone(),
                    ready_at,
                    backpressure_seen: false,
                    last_full_generation: None,
                    deadline: ready_at + Duration::from_millis(WORK_MS),
                    cancelled: Arc::new(AtomicBool::new(true)),
                    _permit: BufferPermit::acquire(
                        body_pool.clone(),
                        raw_body.len() * 3,
                        MAX_PAID_BODY_BYTES,
                    )
                    .unwrap(),
                    _lane_permit: Arc::new(PaidLanePermit {
                        _global: BufferPermit::acquire(lane_pool.clone(), 1, MAX_READ_GRANTS)
                            .unwrap(),
                        _caller: None,
                    }),
                    observation: Some(record),
                }
            };
            let (proof_tx, proof_rx) = mpsc::sync_channel(2);
            let (read_tx, read_rx) = mpsc::sync_channel(2);
            // These are owned queue allocations; no native work is dispatched
            // or represented as valid by this teardown-only regression.
            proof_tx.send(make_task(1)).ok().unwrap();
            read_tx.send(make_task(2)).ok().unwrap();
            drop((proof_tx, read_tx));
            let outputs: Vec<_> = (0..3)
                .map(|_| {
                    (
                        vec![7u8; IO_QUANTUM],
                        BufferPermit::acquire(output_pool.clone(), IO_QUANTUM, MAX_OUTPUT_BYTES)
                            .unwrap(),
                    )
                })
                .collect();
            let mut outputs = outputs.into_iter();
            let first = outputs.next().unwrap();
            let second = outputs.next().unwrap();
            let third = outputs.next().unwrap();
            let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
                thread::scope(|scope| {
                    let first = scope.spawn(move || -> Result<()> {
                        let _output = first;
                        if panic_first {
                            panic!("first scoped worker failure");
                        }
                        Err("PUBLIC_QUEUE".into())
                    });
                    let second = scope.spawn(move || -> Result<()> {
                        let _output = second;
                        if !panic_first {
                            panic!("later scoped worker failure");
                        }
                        Err("PUBLIC_OWNER".into())
                    });
                    let third = scope.spawn(move || -> Result<()> {
                        let _output = third;
                        Ok(())
                    });
                    let outcome = join_public_workers(
                        vec![first, second, third],
                        Arc::new(Mutex::new(proof_rx)),
                        Arc::new(Mutex::new(read_rx)),
                    );
                    // These checks run before leaving thread::scope. An early
                    // join error must not defer cleanup to implicit scope joins
                    // or leave queued allocations for the outer function drop.
                    assert_eq!(*body_pool.lock().unwrap(), 0);
                    assert_eq!(*lane_pool.lock().unwrap(), 0);
                    assert_eq!(*output_pool.lock().unwrap(), 0);
                    let snapshot = observer.snapshot();
                    assert_eq!(snapshot.accepted_connections_seen, 2);
                    assert_eq!(snapshot.measurement_failures, 0);
                    assert!(snapshot.records.iter().all(|r| r.complete));
                    outcome
                })
            }))
            .expect("all worker panics must be explicitly joined into the service Result");
            assert_eq!(
                result.unwrap_err().to_string(),
                if panic_first {
                    "PUBLIC_WORKER_PANIC"
                } else {
                    "PUBLIC_QUEUE"
                }
            );
        }
    }

    fn original_policy_id(
        bits: u8,
        lifetime_ms: u64,
        burst_ns: u64,
        refill_ns: u64,
        start_reserve_ns: u64,
        workers: u32,
    ) -> Hash {
        // The original complete pon_wire::hash call is the independent oracle.
        hash(
            b"public-protected-profile-v3",
            &[
                PROFILE.as_bytes(),
                PUBLIC_RESOURCE_CONTRACT,
                &[bits],
                &lifetime_ms.to_le_bytes(),
                &burst_ns.to_le_bytes(),
                &refill_ns.to_le_bytes(),
                &start_reserve_ns.to_le_bytes(),
                &workers.to_le_bytes(),
            ],
        )
    }

    #[test]
    fn cached_policy_id_matches_original_hash_for_public_fields() {
        // Public fields can be deserialized without passing the constructor.
        for bits in [0, 7, 8, 12, 16, 20, 21, u8::MAX] {
            for lifetime_ms in [0, 99, 100, 1999, 2000, 2001, u64::MAX] {
                let policy = PublicPolicy { bits, lifetime_ms };
                assert_eq!(
                    policy.id(),
                    original_policy_id(
                        bits,
                        lifetime_ms,
                        MUTATION_CPU_BURST_NS,
                        MUTATION_CPU_REFILL_NS_PER_SECOND,
                        MUTATION_CPU_START_RESERVE_NS,
                        MUTATION_CPU_WORKERS as u32,
                    )
                );
            }
        }
    }

    #[test]
    fn cached_policy_id_retains_all_six_framed_suffix_parts() {
        let base = (16, 2000, 1, 2, 3, 4);
        let cases = [
            base,
            (17, 2000, 1, 2, 3, 4),
            (16, 2001, 1, 2, 3, 4),
            (16, 2000, 5, 2, 3, 4),
            (16, 2000, 1, 5, 3, 4),
            (16, 2000, 1, 2, 5, 4),
            (16, 2000, 1, 2, 3, 5),
            (0, 0, 0, 0, 0, 0),
            (u8::MAX, u64::MAX, u64::MAX, u64::MAX, u64::MAX, u32::MAX),
        ];
        let baseline = original_policy_id(base.0, base.1, base.2, base.3, base.4, base.5);
        for (index, (bits, lifetime, burst, refill, reserve, workers)) in
            cases.into_iter().enumerate()
        {
            let expected = original_policy_id(bits, lifetime, burst, refill, reserve, workers);
            let actual = hash_public_policy([
                &[bits],
                &lifetime.to_le_bytes(),
                &burst.to_le_bytes(),
                &refill.to_le_bytes(),
                &reserve.to_le_bytes(),
                &workers.to_le_bytes(),
            ]);
            assert_eq!(actual, expected);
            if index != 0 {
                assert_ne!(actual, baseline);
            }
        }
    }

    #[test]
    fn cached_policy_id_clones_are_independent_across_callers() {
        let barrier = std::sync::Barrier::new(4);
        thread::scope(|scope| {
            for worker in 0..4u8 {
                let barrier = &barrier;
                scope.spawn(move || {
                    barrier.wait();
                    for round in 0..32u64 {
                        let policy = PublicPolicy {
                            bits: 8 + worker,
                            lifetime_ms: 100 + round + u64::from(worker),
                        };
                        let expected = original_policy_id(
                            policy.bits,
                            policy.lifetime_ms,
                            MUTATION_CPU_BURST_NS,
                            MUTATION_CPU_REFILL_NS_PER_SECOND,
                            MUTATION_CPU_START_RESERVE_NS,
                            MUTATION_CPU_WORKERS as u32,
                        );
                        assert_eq!(policy.id(), expected);
                    }
                });
            }
        });
        assert_eq!(
            hex::encode(PublicPolicy::development().id()),
            "59ee63889ec8f95e2bd6c45789bf7b5ff3b916cf1244a4970f8744ee49bb175b"
        );
    }

    #[test]
    fn paid_envelope_resource_profile_has_fresh_exact_signed_commitment() {
        // Fixed independent r20 SHA-256/length-framing vector for development
        // bits=16 and lifetime=2000 ms; the policy numbers themselves did not change.
        assert_eq!(
            hex::encode(PublicPolicy::development().id()),
            "59ee63889ec8f95e2bd6c45789bf7b5ff3b916cf1244a4970f8744ee49bb175b"
        );
        assert_ne!(
            hex::encode(PublicPolicy::development().id()),
            "82033cc655921f7217f7dba8f844aa5d06a455cceda851af530e91f7672f9ec8"
        );
        assert_ne!(
            hex::encode(PublicPolicy::development().id()),
            "0b32dc1c5cb3cd32f127792c2437a7e06afdee24dfd145e6c147ae9effc93973"
        );
        assert_ne!(
            hex::encode(PublicPolicy::development().id()),
            "fbd012278826496785fbd166d2d920ffa70a3491e52ddf2c9211d782357f9c35"
        );
    }

    #[test]
    fn paid_envelope_malformed_body_is_accounted_before_signed_refusal() {
        let directory = tempfile::tempdir().unwrap();
        let settings = Settings::development(Some(super::super::now().unwrap() - 100)).unwrap();
        let owner = shared(Node::open(directory.path(), settings, 1).unwrap());
        let original = owner.lock().unwrap().read_active().unwrap();
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let signal = stop.clone();
        let metrics = Arc::new(Mutex::new(PublicMetrics::default()));
        let live = metrics.clone();
        let receiver = owner.clone();
        let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let worker = thread::spawn(move || {
            serve_public_protected_v3_with_metrics(
                listener,
                receiver,
                Duration::from_secs(8),
                signal,
                PublicServer::new(identity(71), policy).unwrap(),
                live,
            )
            .unwrap()
        });
        // A full, paid, correctly hashed body with noncanonical uppercase hex
        // must be charged even though it never reaches packet/W1 verification.
        let raw = br#"{"op":"submit","packet":"Aa"}"#;
        let mut h = hello(1, raw.len());
        h.digest = hash(b"public-request-body-v3", &[raw]);
        let mut socket = paid_grant(address, h, &identity(72), policy).unwrap();
        client_write(&mut socket, raw, Instant::now() + Duration::from_secs(2)).unwrap();
        let reply = client_frame(
            &mut socket,
            MAX_RESPONSE,
            Instant::now() + Duration::from_secs(2),
        );
        stop.store(true, Ordering::Release);
        let observed = worker.join().unwrap();
        assert_eq!(owner.lock().unwrap().read_active().unwrap(), original);
        assert_eq!(observed.work_started, 0);
        assert_eq!(
            observed.mutation_cpu_reservations, 1,
            "paid canonical-body rejection must consume the original CPU reservation"
        );
        assert!(observed.mutation_cpu_charged_ns > 0);
        assert!(observed.mutation_body_decode_cpu_ns > 0);
        assert!(observed.mutation_response_cpu_ns > 0);
        assert!(
            observed.mutation_cpu_charged_ns
                >= observed.mutation_body_decode_cpu_ns + observed.mutation_response_cpu_ns
        );
        assert_eq!(observed.parse_refusals, 1);
        assert_eq!(observed.mutation_cpu_clock_failures, 0);
        assert_eq!(observed.mutation_cpu_in_flight_after_shutdown, 0);
        assert_eq!(observed.paid_body_reserved_bytes_after_shutdown, 0);
        assert_eq!(observed.output_reserved_bytes_after_shutdown, 0);
        let response: Response =
            serde_json::from_slice(&reply.expect("signed paid-body refusal")).unwrap();
        assert!(!response.ok);
        verify_hex_strict(
            identity(71).public_key(),
            &response.message().unwrap(),
            &response.signature,
        )
        .unwrap();
    }

    #[test]
    fn paid_wrong_product_is_fully_rejected_and_the_preserved_valid_packet_is_activated() {
        let directory = tempfile::tempdir().unwrap();
        let clock = super::super::now().unwrap();
        let settings = Settings::development(Some(clock - 100)).unwrap();
        let source = Node::open(directory.path(), settings.clone(), 2).unwrap();
        let packet = source
            .make(
                source.active().unwrap().0,
                vec![],
                crate::development_public(0).unwrap(),
                clock - 50,
                4096,
            )
            .unwrap();
        let mut bad = packet.clone();
        let offset = 4 + 2 * trnm_crypto_primitives::pon_work::CELLS * 4;
        let original = u32::from_le_bytes(bad.proof[offset..offset + 4].try_into().unwrap());
        let replacement = if original == 0 { 1u32 } else { 0u32 };
        bad.proof[offset..offset + 4].copy_from_slice(&replacement.to_le_bytes());
        // Only a canonical product field changes. Challenge/trace/ticket remain
        // the actual producer's valid bytes; no forged-ticket search is used.
        assert_eq!(bad.header, packet.header);
        let owner = shared(source);
        let before = owner.lock().unwrap().read_active().unwrap();
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let metrics = Arc::new(Mutex::new(PublicMetrics::default()));
        let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let (signal, counters, node) = (stop.clone(), metrics.clone(), owner.clone());
        let worker = thread::spawn(move || {
            serve_public_protected_v3_with_metrics(
                listener,
                node,
                Duration::from_secs(8),
                signal,
                PublicServer::new(identity(71), policy).unwrap(),
                counters,
            )
            .unwrap()
        });
        let call = |packet: &crate::Packet| {
            call_public_protected_v3(
                address,
                &Request::Submit {
                    packet: hex::encode(packet.encode().unwrap()),
                },
                &settings,
                identity(71).public_key(),
                &identity(80),
                policy,
            )
            .unwrap()
        };
        let rejected = call(&bad);
        assert!(!rejected.ok);
        assert_eq!(rejected.value["error"], "WORK:Product");
        assert_eq!(owner.lock().unwrap().read_active().unwrap(), before);
        assert!(call(&packet).ok);
        assert_eq!(owner.lock().unwrap().stats().unwrap()["height"], 1);
        stop.store(true, Ordering::Release);
        let m = worker.join().unwrap();
        assert_eq!(m.work_started, 2);
        assert_eq!(m.work_finished, 2);
        assert_eq!(m.work_failed, 1);
        assert_eq!(m.completed_submit, 1);
        assert_eq!(m.executor_refusals, 1);
        assert_eq!(m.paid_body_reserved_bytes_after_shutdown, 0);
        assert_eq!(m.mutation_cpu_reservations, 2);
        assert!(m.mutation_full_work_cpu_ns > 0);
        assert_eq!(
            m.mutation_full_work_cpu_ns + m.mutation_dispatch_excluding_work_cpu_ns,
            m.mutation_cpu_charged_ns
        );
        assert!(m.mutation_cpu_charged_ns > 0);
    }

    #[test]
    fn abandoned_public_work_preserves_cancel_then_deadline_order_without_admission() {
        let directory = tempfile::tempdir().unwrap();
        let clock = super::super::now().unwrap();
        let settings = Settings::development(Some(clock - 100)).unwrap();
        let node = Node::open(directory.path(), settings.clone(), 2).unwrap();
        let packet = node
            .make(
                settings.genesis(),
                vec![],
                crate::development_public(0).unwrap(),
                clock - 90,
                4096,
            )
            .unwrap();
        let owner = Mutex::new(node);
        let before = owner.lock().unwrap().stats().unwrap();
        for (cancelled_value, stop_value, expired, expected) in [
            (true, true, true, "PUBLIC_REQUEST_CANCELLED"),
            (false, true, false, "PUBLIC_REQUEST_DEADLINE"),
            (false, false, true, "PUBLIC_REQUEST_DEADLINE"),
        ] {
            let metrics = Mutex::new(PublicMetrics::default());
            let deadline = if expired {
                Instant::now()
            } else {
                Instant::now() + Duration::from_secs(10)
            };
            let error = public_dispatch(
                &owner,
                Request::Submit {
                    packet: hex::encode(packet.encode().unwrap()),
                },
                deadline,
                &AtomicBool::new(stop_value),
                &AtomicBool::new(cancelled_value),
                &metrics,
                PublicDispatchObservation {
                    observation: None,
                    mutation_cpu: None,
                    arithmetic_facts: None,
                    w1_rejection_cache: None,
                },
            )
            .unwrap_err();
            assert_eq!(error.to_string(), expected);
            assert_eq!(metrics.lock().unwrap().work_started, 0);
            assert_eq!(owner.lock().unwrap().stats().unwrap(), before);
        }
    }
    #[test]
    fn cpu_budget_reserves_two_starts_and_carries_actual_debt_before_refill() {
        let mut b = PaidMutationCpuBudget::new();
        let now = b.updated;
        b.reserve(now).unwrap();
        b.reserve(now).unwrap();
        assert_eq!(
            b.reserve(now).unwrap_err().to_string(),
            "PUBLIC_MUTATION_CPU_BUDGET"
        );
        // Nonpreemptive execution can exceed its start reservation; debit actual CPU.
        b.settle(now, Some(MUTATION_CPU_BURST_NS + 1_000_000_000));
        b.settle(now, Some(1_000_000_000));
        assert_eq!(b.in_flight, 0);
        assert_eq!(b.credit_ns, -2_000_000_000);
        assert!(b.reserve(now + Duration::from_secs(8)).is_err());
        b.reserve(now + Duration::from_secs(9)).unwrap();
        b.settle(now + Duration::from_secs(9), Some(0));
        assert_eq!(b.credit_ns, 250_000_000);
        b.refill(now + Duration::from_secs(100));
        assert_eq!(b.credit_ns, i128::from(MUTATION_CPU_BURST_NS));
        b.reserve(now + Duration::from_secs(100)).unwrap();
        b.refill(now + Duration::from_secs(200));
        assert_eq!(
            b.credit_ns + i128::from(MUTATION_CPU_START_RESERVE_NS),
            i128::from(MUTATION_CPU_BURST_NS)
        );
    }

    #[test]
    fn live_cpu_partial_debits_and_residual_settlement_do_not_charge_twice() {
        let mut budget = PaidMutationCpuBudget::new();
        let now = budget.updated;
        budget.reserve(now).unwrap();
        budget.charge_live(now, 25_000_000).unwrap();
        budget.charge_live(now, 30_000_000).unwrap();
        assert_eq!(budget.in_flight, 1);
        assert_eq!(
            budget.credit_ns,
            i128::from(MUTATION_CPU_BURST_NS - MUTATION_CPU_START_RESERVE_NS - 55_000_000)
        );
        // The complete O+C is 80ms: only its unpaid 25ms goes to settle.
        budget.settle(now, Some(80_000_000 - 55_000_000));
        assert_eq!(
            budget.credit_ns,
            i128::from(MUTATION_CPU_BURST_NS - 80_000_000)
        );
        assert_eq!(budget.in_flight, 0);
        budget.reserve(now).unwrap();
        assert_eq!(
            budget
                .charge_live(now, MUTATION_CPU_BURST_NS)
                .unwrap_err()
                .to_string(),
            "PUBLIC_MUTATION_CPU_BUDGET"
        );
        assert!(budget.credit_ns < 0);
        assert!(budget.reserve(now).is_err());
        // Refill is the original .25 CPU seconds/wall second; it creates no
        // new burst on top of the still outstanding 100ms start reservation.
        budget.refill(now + Duration::from_secs(100));
        assert_eq!(budget.credit_ns, budget.credit_ceiling());
    }

    fn consume_real_thread_cpu() {
        let mut value = 1u64;
        for _ in 0..100_000 {
            value = std::hint::black_box(value.wrapping_mul(6364136223846793005).wrapping_add(1));
        }
        std::hint::black_box(value);
    }

    #[test]
    fn live_owner_cpu_is_observed_before_finish_and_full_interval_remains_authority() {
        let server = server();
        let metrics = Mutex::new(PublicMetrics::default());
        let permit = PaidMutationCpuPermit::acquire(&server, &metrics).unwrap();
        let measurement = MutationCpuMeasurement::for_permit(Some(&permit));
        let live = permit.live.clone();
        consume_real_thread_cpu();
        measurement.workers.checkpoint().unwrap();
        let first = live.state.lock().unwrap().charged_ns;
        assert!(first > 0);
        assert_eq!(server.mutation_cpu.lock().unwrap().in_flight, 1);
        consume_real_thread_cpu();
        measurement.workers.checkpoint().unwrap();
        assert!(live.state.lock().unwrap().charged_ns > first);
        let outer = permit.finish(&measurement, &server, &metrics).unwrap();
        let partial = live.complete().unwrap();
        assert!(partial >= first && partial <= outer);
        let m = metrics.lock().unwrap();
        assert_eq!(m.mutation_cpu_charged_ns, outer);
        assert_eq!(m.mutation_dispatch_excluding_work_cpu_ns, outer);
        assert_eq!(m.mutation_full_work_cpu_ns, 0);
        assert_eq!(m.mutation_cpu_clock_failures, 0);
        assert_eq!(m.mutation_cpu_refusals, 0);
        assert_eq!(server.mutation_cpu.lock().unwrap().in_flight, 0);
    }

    #[test]
    fn live_cpu_unknown_sample_and_overflow_disable_future_without_zero_refund() {
        for overflow in [false, true] {
            let server = server();
            let metrics = Mutex::new(PublicMetrics::default());
            let permit = PaidMutationCpuPermit::acquire(&server, &metrics).unwrap();
            let measurement = MutationCpuMeasurement::for_permit(Some(&permit));
            if overflow {
                permit.live.state.lock().unwrap().charged_ns = u64::MAX;
            } else {
                permit.live.fail_next_sample.store(true, Ordering::Release);
            }
            consume_real_thread_cpu();
            assert_eq!(
                measurement.workers.checkpoint().unwrap_err().to_string(),
                "PUBLIC_MUTATION_CPU_UNAVAILABLE"
            );
            assert_eq!(
                server
                    .mutation_cpu
                    .lock()
                    .unwrap()
                    .reserve(Instant::now())
                    .unwrap_err()
                    .to_string(),
                "PUBLIC_MUTATION_CPU_UNAVAILABLE"
            );
            let _ = permit.finish(&measurement, &server, &metrics);
            let m = metrics.lock().unwrap();
            assert_eq!(m.mutation_cpu_clock_failures, 1);
            assert_eq!(m.mutation_cpu_charged_ns, 0);
            let budget = server.mutation_cpu.lock().unwrap();
            assert!(budget.unavailable);
            assert_eq!(budget.in_flight, 0);
            assert!(
                budget.credit_ns
                    <= i128::from(MUTATION_CPU_BURST_NS - MUTATION_CPU_START_RESERVE_NS)
            );
        }
    }

    #[test]
    fn live_cpu_poisoned_request_registry_disables_global_starts_without_deadlock() {
        let server = server();
        let metrics = Mutex::new(PublicMetrics::default());
        let permit = PaidMutationCpuPermit::acquire(&server, &metrics).unwrap();
        let measurement = MutationCpuMeasurement::for_permit(Some(&permit));
        let registry = permit.live.clone();
        assert!(thread::spawn(move || {
            let _guard = registry.state.lock().unwrap();
            panic!("controlled request registry poison");
        })
        .join()
        .is_err());
        assert_eq!(
            measurement.workers.checkpoint().unwrap_err().to_string(),
            "PUBLIC_MUTATION_CPU_UNAVAILABLE"
        );
        assert_eq!(
            server
                .mutation_cpu
                .lock()
                .unwrap()
                .reserve(Instant::now())
                .unwrap_err()
                .to_string(),
            "PUBLIC_MUTATION_CPU_UNAVAILABLE"
        );
        let _ = permit.finish(&measurement, &server, &metrics);
        assert_eq!(server.mutation_cpu.lock().unwrap().in_flight, 0);
        assert!(server.mutation_cpu.lock().unwrap().unavailable);
        assert_eq!(metrics.lock().unwrap().mutation_cpu_clock_failures, 1);
    }

    #[test]
    fn live_cpu_cancels_real_scoped_preparation_and_joins_all_started_threads() {
        use trnm_mvcc_fee::pon_executor::{
            self, BlockExecution, ExecutionError, ExecutionProgress,
        };
        let dir = tempfile::tempdir().unwrap();
        let settings = Settings::development(Some(1)).unwrap();
        let node = Node::open(dir.path(), settings.clone(), 4).unwrap();
        let state = node.read_active().unwrap().2;
        let transactions = accounting_transactions(&settings, 1, 16);
        let server = server();
        let metrics = Mutex::new(PublicMetrics::default());
        let permit = PaidMutationCpuPermit::acquire(&server, &metrics).unwrap();
        let measurement = MutationCpuMeasurement::for_permit(Some(&permit));
        let accounting = &measurement.workers;
        let arrivals = AtomicU64::new(0);
        let result = pon_executor::execute_with_control(
            &state,
            BlockExecution {
                timestamp: None,
                transactions: &transactions,
                height: 1,
                miner: crate::development_public(0).unwrap(),
                parent_id: settings.genesis(),
                workers: 4,
            },
            &settings.app,
            &ExecutionControl::new(
                &|point| {
                    if matches!(point, ExecutionProgress::BeforePrepare { .. }) {
                        arrivals.fetch_add(1, Ordering::AcqRel);
                        let started = Instant::now();
                        while arrivals.load(Ordering::Acquire) < 4 {
                            assert!(
                                started.elapsed() < Duration::from_secs(5),
                                "test scoped-worker rendezvous unavailable"
                            );
                            thread::yield_now();
                        }
                        // Controlled resource exhaustion; every thread's actual
                        // clock and all native preparation/cancellation stay real.
                        let mut budget = server.mutation_cpu.lock().unwrap();
                        budget.credit_ns = -1_000_000_000;
                        budget.updated = Instant::now();
                    }
                    accounting.checkpoint()
                },
                accounting,
            ),
        );
        assert!(
            matches!(result, Err(ExecutionError::Cancelled(error)) if error.to_string() == "PUBLIC_MUTATION_CPU_BUDGET")
        );
        assert_eq!(accounting.spawned.load(Ordering::Acquire), 4);
        assert_eq!(accounting.started.load(Ordering::Acquire), 4);
        assert_eq!(accounting.finished.load(Ordering::Acquire), 4);
        let children = accounting.complete().unwrap();
        assert!(children > 0);
        assert_eq!(node.read_active().unwrap().2, state);
        let outer = permit.finish(&measurement, &server, &metrics).unwrap();
        let m = metrics.lock().unwrap();
        assert_eq!(
            m.mutation_cpu_charged_ns,
            outer.checked_add(children).unwrap()
        );
        assert_eq!(m.mutation_cpu_refusals, 1);
        assert_eq!(m.mutation_cpu_clock_failures, 0);
        assert_eq!(server.mutation_cpu.lock().unwrap().in_flight, 0);
    }

    #[test]
    fn live_pool_budget_cancellation_does_not_classify_or_commit_abandoned_bundle() {
        use trnm_mvcc_fee::pon_executor::ExecutionProgress;
        for cancel_boundary in 0..3 {
            let directory = tempfile::tempdir().unwrap();
            let settings = Settings::development(Some(1)).unwrap();
            let owner = shared(Node::open(directory.path(), settings.clone(), 2).unwrap());
            let mut node = owner.lock().unwrap();
            node.pool_submit_bundle(accounting_transactions(&settings, 1, 1))
                .unwrap();
            let original = serde_json::to_value(node.pool_status_snapshot().unwrap()).unwrap();
            let state = node.read_active().unwrap();
            let server = server();
            let metrics = Mutex::new(PublicMetrics::default());
            let permit = PaidMutationCpuPermit::acquire(&server, &metrics).unwrap();
            let measurement = MutationCpuMeasurement::for_permit(Some(&permit));
            let persistence = AtomicU64::new(0);
            let sampled = AtomicU64::new(0);
            let result = node.pool_submit_bundle_with_control(
                accounting_transactions(&settings, 2, 1),
                &ExecutionControl::new(
                    &|point| {
                        sampled.fetch_add(1, Ordering::AcqRel);
                        if point == ExecutionProgress::BeforePersistence {
                            persistence.fetch_add(1, Ordering::AcqRel);
                        }
                        let current = persistence.load(Ordering::Acquire);
                        let exhaust = match cancel_boundary {
                            // Reconcile preview must not become a durable Blocked classification.
                            0 => point == (ExecutionProgress::BeforeApply { index: 0 }),
                            // Reconcile committed, then new admission transaction starts.
                            1 => {
                                current == 2
                                    && point == (ExecutionProgress::PersistenceDelta { index: 0 })
                            }
                            // All new rows are scratch until this final fence passes.
                            _ => current == 2 && point == ExecutionProgress::BeforeDurableCommit,
                        };
                        if exhaust {
                            let mut budget = server.mutation_cpu.lock().unwrap();
                            budget.credit_ns = -1_000_000_000;
                            budget.updated = Instant::now();
                        }
                        measurement.workers.checkpoint()
                    },
                    &measurement.workers,
                ),
            );
            assert_eq!(
                result.unwrap_err().to_string(),
                "PUBLIC_MUTATION_CPU_BUDGET"
            );
            assert!(sampled.load(Ordering::Acquire) > 0);
            assert!(permit.live.state.lock().unwrap().charged_ns > 0);
            assert_eq!(
                serde_json::to_value(node.pool_status_snapshot().unwrap()).unwrap(),
                original
            );
            assert_eq!(node.read_active().unwrap(), state);
            assert_eq!(measurement.workers.spawned.load(Ordering::Acquire), 0);
            assert_eq!(measurement.workers.complete(), Some(0));
            let outer = permit.finish(&measurement, &server, &metrics).unwrap();
            let m = metrics.lock().unwrap();
            assert_eq!(m.mutation_cpu_charged_ns, outer);
            assert_eq!(m.mutation_dispatch_excluding_work_cpu_ns, outer);
            assert_eq!(m.mutation_full_work_cpu_ns, 0);
            assert_eq!(m.mutation_cpu_refusals, 1);
            drop(m);
            drop(node);
            drop(owner);
            let reopened = Node::open(directory.path(), settings, 2).unwrap();
            assert_eq!(
                serde_json::to_value(reopened.pool_status_snapshot().unwrap()).unwrap(),
                original
            );
            assert_eq!(reopened.read_active().unwrap(), state);
        }
    }

    pub(super) fn accounting_transactions(
        settings: &Settings,
        first: u64,
        count: u64,
    ) -> Vec<Vec<u8>> {
        use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
        use trnm_protocol::pon_wire::Envelope;
        let key = signing_key_from_hex(&hex::encode(hash(b"DEV-ONLY-KEY", &[&0u64.to_le_bytes()])))
            .unwrap();
        (first..first + count)
            .map(|nonce| {
                let mut payload = crate::development_public(1).unwrap().to_vec();
                payload.extend(1u64.to_le_bytes());
                let mut envelope = Envelope {
                    network: settings.network(),
                    sender: crate::development_public(0).unwrap(),
                    nonce,
                    expiry: 2000,
                    fee_limit: 1_000_000,
                    tag: 1,
                    payload,
                    signature: [0; 64],
                };
                envelope.signature =
                    hex::decode(sign_hex(&key, &envelope.signing_digest().unwrap()))
                        .unwrap()
                        .try_into()
                        .unwrap();
                envelope.encode().unwrap()
            })
            .collect()
    }
    #[test]
    fn aggregate_scoped_cpu_charges_real_parallel_intervals_once_and_preserves_state() {
        use trnm_mvcc_fee::pon_executor::{self, BlockExecution, ExecutionError};
        let dir = tempfile::tempdir().unwrap();
        let settings = Settings::development(Some(1)).unwrap();
        let node = Node::open(dir.path(), settings.clone(), 8).unwrap();
        let state = node.read_active().unwrap().2;
        let transactions = accounting_transactions(&settings, 1, 16);
        let mut invalid = transactions.clone();
        *invalid.last_mut().unwrap().last_mut().unwrap() ^= 1;
        for workers in [1, 2, 4, 8] {
            let server = server();
            let metrics = Mutex::new(PublicMetrics::default());
            let permit = PaidMutationCpuPermit::acquire(&server, &metrics).unwrap();
            let measurement = MutationCpuMeasurement::for_permit(Some(&permit));
            let rejected = pon_executor::execute_with_control(
                &state,
                BlockExecution {
                    timestamp: None,
                    transactions: &invalid,
                    height: 1,
                    miner: crate::development_public(0).unwrap(),
                    parent_id: settings.genesis(),
                    workers,
                },
                &settings.app,
                &ExecutionControl::new(&|_| measurement.workers.checkpoint(), &measurement.workers),
            );
            assert!(matches!(
                rejected,
                Err(ExecutionError::Relation("SIGNATURE"))
            ));
            let first_children = measurement.workers.complete().unwrap();
            let first_paid = permit.live.state.lock().unwrap().charged_ns;
            assert!(first_paid > 0);
            assert_eq!(first_children == 0, workers == 1);
            // One request collector spans every actual scope, including a
            // failed preview followed by another complete preview. Eight is
            // the per-scope bound, never a request-lifetime spawn-count cap.
            let result = pon_executor::execute_with_control(
                &state,
                BlockExecution {
                    timestamp: None,
                    transactions: &transactions,
                    height: 1,
                    miner: crate::development_public(0).unwrap(),
                    parent_id: settings.genesis(),
                    workers,
                },
                &settings.app,
                &ExecutionControl::new(&|_| measurement.workers.checkpoint(), &measurement.workers),
            )
            .unwrap();
            let children = measurement.workers.complete().unwrap();
            assert!(permit.live.state.lock().unwrap().charged_ns > first_paid);
            assert_eq!(
                measurement.workers.spawned.load(Ordering::Acquire),
                if workers == 1 { 0 } else { 2 * workers as u64 }
            );
            assert!(children >= first_children);
            assert_eq!(children == 0, workers == 1);
            let outer = permit.finish(&measurement, &server, &metrics).unwrap();
            let m = metrics.lock().unwrap();
            assert_eq!(
                m.mutation_cpu_charged_ns,
                outer.checked_add(children).unwrap()
            );
            assert_eq!(
                m.mutation_dispatch_excluding_work_cpu_ns,
                m.mutation_cpu_charged_ns
            );
            assert_eq!(m.mutation_full_work_cpu_ns, 0);
            drop(m);
            let expected = pon_executor::execute(
                &state,
                &transactions,
                1,
                crate::development_public(0).unwrap(),
                settings.genesis(),
                workers,
                &settings.app,
            )
            .unwrap();
            assert_eq!(result.state, expected.state);
            assert_eq!(result.receipts, expected.receipts);
            assert_eq!(result.root, expected.root);
            assert_eq!(node.read_active().unwrap().2, state);
        }
        let pooled = shared(node);
        let pool_accounting = ScopedWorkerCpu::default();
        pooled
            .lock()
            .unwrap()
            .pool_submit_bundle_with_accounting(transactions[..1].to_vec(), &pool_accounting)
            .unwrap();
        assert_eq!(pool_accounting.spawned.load(Ordering::Acquire), 0);
        assert_eq!(pool_accounting.started.load(Ordering::Acquire), 0);
        assert_eq!(pool_accounting.finished.load(Ordering::Acquire), 0);
        assert_eq!(pool_accounting.known.load(Ordering::Acquire), 0);
        assert_eq!(pool_accounting.complete(), Some(0));
    }
    #[test]
    fn worker_clock_unknown_and_incomplete_or_overflowed_intervals_disable_new_starts() {
        use trnm_mvcc_fee::pon_executor::{self, BlockExecution};
        let dir = tempfile::tempdir().unwrap();
        let settings = Settings::development(Some(1)).unwrap();
        let node = Node::open(dir.path(), settings.clone(), 4).unwrap();
        let state = node.read_active().unwrap().2;
        let transactions = accounting_transactions(&settings, 1, 16);
        for fail_end in [false, true] {
            let server = server();
            let metrics = Mutex::new(PublicMetrics::default());
            let permit = PaidMutationCpuPermit::acquire(&server, &metrics).unwrap();
            let measurement = MutationCpuMeasurement::for_permit(Some(&permit));
            if fail_end {
                measurement
                    .workers
                    .fail_next_finish
                    .store(true, Ordering::Release);
            } else {
                measurement
                    .workers
                    .fail_next_start
                    .store(true, Ordering::Release);
            }
            let result = pon_executor::execute_with_control(
                &state,
                BlockExecution {
                    timestamp: None,
                    transactions: &transactions,
                    height: 1,
                    miner: crate::development_public(0).unwrap(),
                    parent_id: settings.genesis(),
                    workers: 4,
                },
                &settings.app,
                &ExecutionControl::new(&|_| Ok::<_, ()>(()), &measurement.workers),
            )
            .unwrap();
            assert_eq!(measurement.workers.spawned.load(Ordering::Acquire), 4);
            assert_eq!(measurement.workers.started.load(Ordering::Acquire), 4);
            assert_eq!(measurement.workers.finished.load(Ordering::Acquire), 4);
            assert_eq!(measurement.workers.complete(), None);
            assert_eq!(
                server
                    .mutation_cpu
                    .lock()
                    .unwrap()
                    .reserve(Instant::now())
                    .unwrap_err()
                    .to_string(),
                "PUBLIC_MUTATION_CPU_UNAVAILABLE"
            );
            let _ = permit.finish(&measurement, &server, &metrics);
            assert_eq!(metrics.lock().unwrap().mutation_cpu_charged_ns, 0);
            assert!(server.mutation_cpu.lock().unwrap().unavailable);
            assert_eq!(server.mutation_cpu.lock().unwrap().in_flight, 0);
            let expected = pon_executor::execute(
                &state,
                &transactions,
                1,
                crate::development_public(0).unwrap(),
                settings.genesis(),
                4,
                &settings.app,
            )
            .unwrap();
            assert_eq!(result.state, expected.state);
            assert_eq!(result.receipts, expected.receipts);
            assert_eq!(result.root, expected.root);
        }
        for overflow in [false, true] {
            let budget = Arc::new(Mutex::new(PaidMutationCpuBudget::new()));
            let measured = ScopedWorkerCpu {
                budget: Some(budget.clone()),
                ..ScopedWorkerCpu::default()
            };
            if overflow {
                measured.total_ns.store(u64::MAX, Ordering::Release);
                measured.add(&measured.total_ns, 1);
            } else {
                measured.worker_spawn_succeeded();
            }
            assert_eq!(measured.complete(), None);
            assert!(budget.lock().unwrap().unavailable);
        }
        let budget = Arc::new(Mutex::new(PaidMutationCpuBudget::new()));
        let measured = ScopedWorkerCpu {
            budget: Some(budget.clone()),
            ..ScopedWorkerCpu::default()
        };
        measured.add(&measured.started, 1);
        measured.worker_spawn_succeeded();
        let guard = ScopedWorkerInterval {
            collector: &measured,
            stamp: Some(ThreadCpuStamp::start().unwrap()),
        };
        // The concrete test guard deliberately crosses threads; the production
        // boxed interval is created and dropped inside the same scoped closure.
        std::thread::scope(|scope| {
            scope.spawn(move || drop(guard)).join().unwrap();
        });
        assert_eq!(measured.complete(), None);
        assert!(budget.lock().unwrap().unavailable);
    }
    #[test]
    fn public_submit_and_pool_paths_keep_thread_observer_scope_and_refuse_precommit_child_clock_failure(
    ) {
        type SqlRows = Vec<Vec<rusqlite::types::Value>>;
        fn sql_snapshot(path: &std::path::Path) -> BTreeMap<String, (String, SqlRows)> {
            let db = rusqlite::Connection::open_with_flags(
                path,
                rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY,
            )
            .unwrap();
            let tables = db
                .prepare("SELECT name,sql FROM sqlite_master WHERE type='table' ORDER BY name")
                .unwrap()
                .query_map([], |row| {
                    Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?))
                })
                .unwrap()
                .collect::<rusqlite::Result<Vec<_>>>()
                .unwrap();
            tables
                .into_iter()
                .map(|(name, schema)| {
                    let columns = db
                        .prepare(&format!("SELECT * FROM \"{}\"", name.replace('"', "\"\"")))
                        .unwrap()
                        .column_count();
                    let order = (1..=columns)
                        .map(|n| n.to_string())
                        .collect::<Vec<_>>()
                        .join(",");
                    let mut ordered = db
                        .prepare(&format!(
                            "SELECT * FROM \"{}\" ORDER BY {order}",
                            name.replace('"', "\"\"")
                        ))
                        .unwrap();
                    let rows = ordered
                        .query_map([], |row| {
                            (0..columns)
                                .map(|n| row.get(n))
                                .collect::<rusqlite::Result<Vec<_>>>()
                        })
                        .unwrap()
                        .collect::<rusqlite::Result<SqlRows>>()
                        .unwrap();
                    // The persistent ordinary-service crash fence is a
                    // LOCAL owner metadata row, not a packet/state/business
                    // mutation. Retain the original byte-exact comparison of
                    // every other metadata row and every Native business
                    // table, even for the injected missing child CPU clock.
                    let mut rows = rows;
                    if name == "metadata" {
                        rows.retain(|row| {
                            !matches!(
                                row.first(),
                                Some(rusqlite::types::Value::Text(key))
                                    if key == "ordinary-public-v3-epoch-v1"
                            )
                        });
                    }
                    (name, (schema, rows))
                })
                .collect()
        }
        for fail_child_clock in [false, true] {
            let dir = tempfile::tempdir().unwrap();
            let clock = super::super::now().unwrap();
            let settings = Settings::development(Some(clock - 100)).unwrap();
            let source = Node::open(dir.path(), settings.clone(), 4).unwrap();
            let packet = source
                .make(
                    source.active().unwrap().0,
                    accounting_transactions(&settings, 1, 16),
                    crate::development_public(0).unwrap(),
                    clock - 50,
                    4096,
                )
                .unwrap();
            let packet_id = packet.id().unwrap();
            let owner = shared(source);
            let before = owner.lock().unwrap().read_active().unwrap();
            let pool_before =
                serde_json::to_value(owner.lock().unwrap().pool_status_snapshot().unwrap())
                    .unwrap();
            let sql_before = sql_snapshot(&dir.path().join("native.sqlite"));
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            let address = listener.local_addr().unwrap();
            let stop = Arc::new(AtomicBool::new(false));
            let metrics = Arc::new(Mutex::new(PublicMetrics::default()));
            let observer = PublicRequestObserver::new(16).unwrap();
            let server = server();
            server
                .fail_next_worker_cpu_finish
                .store(fail_child_clock, Ordering::Release);
            let policy = server.policy;
            let (signal, counters, records, node) = (
                stop.clone(),
                metrics.clone(),
                observer.clone(),
                owner.clone(),
            );
            let worker = thread::spawn(move || {
                serve_public_protected_v3_with_request_observer(
                    listener,
                    node,
                    Duration::from_secs(8),
                    signal,
                    server,
                    counters,
                    records,
                )
                .unwrap()
            });
            let reply = call_public_protected_v3(
                address,
                &Request::Submit {
                    packet: hex::encode(packet.encode().unwrap()),
                },
                &settings,
                identity(71).public_key(),
                &identity(72),
                policy,
            )
            .unwrap();
            // A scoped interval closes before canonical application and durable
            // persistence. Unknown child CPU therefore cancels this request;
            // it is not a postcommit accounting-tail failure.
            assert_eq!(reply.ok, !fail_child_clock, "{}", reply.value);
            if fail_child_clock {
                assert_eq!(reply.value["error"], "PUBLIC_MUTATION_CPU_UNAVAILABLE");
                let node = owner.lock().unwrap();
                assert_eq!(node.read_active().unwrap(), before);
                assert!(node.packet(packet_id).is_err());
                assert_eq!(
                    serde_json::to_value(node.pool_status_snapshot().unwrap()).unwrap(),
                    pool_before
                );
            } else {
                assert_eq!(owner.lock().unwrap().active().unwrap().0, packet_id);
            }
            let context = owner
                .lock()
                .unwrap()
                .pool_status_snapshot()
                .unwrap()
                .context;
            let pool = call_public_protected_v3(
                address,
                &Request::PoolSubmitBundle {
                    pool_context: context,
                    transactions: accounting_transactions(&settings, 17, 1)
                        .into_iter()
                        .map(hex::encode)
                        .collect(),
                },
                &settings,
                identity(71).public_key(),
                &identity(73),
                policy,
            )
            .unwrap();
            assert_eq!(pool.ok, !fail_child_clock);
            if fail_child_clock {
                assert_eq!(pool.value["error"], "PUBLIC_MUTATION_CPU_UNAVAILABLE");
            }
            assert!(
                call_public_protected_v3(
                    address,
                    &Request::Head,
                    &settings,
                    identity(71).public_key(),
                    &identity(74),
                    policy
                )
                .unwrap()
                .ok
            );
            stop.store(true, Ordering::Release);
            worker.join().unwrap();
            let m = metrics.lock().unwrap();
            if fail_child_clock {
                assert!(m.mutation_cpu_unavailable_after_shutdown);
                assert_eq!(m.completed_submit, 0);
                assert_eq!(m.completed_pool_submit, 0);
                assert_eq!(m.mutation_cpu_clock_failures, 1);
                assert_eq!(m.mutation_cpu_reservations, 1);
                assert_eq!(m.mutation_cpu_refusals, 1);
                assert_eq!((m.work_started, m.work_finished, m.work_failed), (1, 1, 0));
                assert_eq!(m.mutation_cpu_in_flight_after_shutdown, 0);
                let snapshot = observer.snapshot();
                assert!(snapshot
                    .records
                    .iter()
                    .any(|r| r.operation == Some(1) && r.dispatch_accepted == Some(false)));
            } else {
                assert_eq!(m.completed_submit, 1);
                assert_eq!(m.completed_pool_submit, 1);
                let snapshot = observer.snapshot();
                let outer: u64 = snapshot
                    .records
                    .iter()
                    .filter(|r| matches!(r.operation, Some(1 | 4)))
                    .map(|r| r.dispatch_thread_cpu_ns.unwrap())
                    .sum();
                assert!(m.mutation_cpu_charged_ns > outer);
                assert_eq!(
                    m.mutation_cpu_charged_ns,
                    m.mutation_full_work_cpu_ns + m.mutation_dispatch_excluding_work_cpu_ns
                );
            }
            drop(m);
            if fail_child_clock {
                assert_eq!(sql_snapshot(&dir.path().join("native.sqlite")), sql_before);
            }
            drop(owner);
            let mut reopened = Node::open(dir.path(), settings, 4).unwrap();
            if fail_child_clock {
                // The original Native State/packet remains unchanged. The
                // only additional durable effect is a sticky local crash
                // fence: unknown scoped CPU cannot buy a clean new epoch.
                assert_eq!(
                    reopened
                        .begin_ordinary_public_service_epoch()
                        .unwrap_err()
                        .to_string(),
                    "OWNER_PUBLIC_SERVICE_UNCLEAN_EPOCH"
                );
                assert_eq!(reopened.read_active().unwrap(), before);
                assert!(reopened.packet(packet_id).is_err());
                assert_eq!(
                    serde_json::to_value(reopened.pool_status_snapshot().unwrap()).unwrap(),
                    pool_before
                );
            } else {
                assert_eq!(reopened.active().unwrap().0, packet_id);
            }
        }
    }
    #[test]
    fn failed_scoped_previews_and_parallel_requests_keep_separate_complete_cpu() {
        use trnm_mvcc_fee::pon_executor::{
            self, BlockExecution, ExecutionError, ExecutionProgress,
        };
        let dir = tempfile::tempdir().unwrap();
        let settings = Settings::development(Some(1)).unwrap();
        let node = Node::open(dir.path(), settings.clone(), 4).unwrap();
        let state = node.read_active().unwrap().2;
        let transactions = accounting_transactions(&settings, 1, 16);
        let server = server();
        let metrics = Mutex::new(PublicMetrics::default());
        let arrivals = AtomicU64::new(0);
        std::thread::scope(|scope| {
            let mut handles = Vec::new();
            for panic_worker in [false, true] {
                let (server, metrics, state, transactions, settings, arrivals) = (
                    &server,
                    &metrics,
                    &state,
                    &transactions,
                    &settings,
                    &arrivals,
                );
                handles.push(scope.spawn(move || {
                    let permit = PaidMutationCpuPermit::acquire(server, metrics).unwrap();
                    let measurement = MutationCpuMeasurement::for_permit(Some(&permit));
                    let collector = &measurement.workers;
                    let result = pon_executor::execute_with_control(
                        state,
                        BlockExecution {
                            timestamp: None,
                            transactions,
                            height: 1,
                            miner: crate::development_public(0).unwrap(),
                            parent_id: settings.genesis(),
                            workers: 4,
                        },
                        &settings.app,
                        &ExecutionControl::new(
                            &|point| {
                                collector.checkpoint().unwrap();
                                if point == ExecutionProgress::BeforeStateClone {
                                    arrivals.fetch_add(1, Ordering::AcqRel);
                                    let began = Instant::now();
                                    while arrivals.load(Ordering::Acquire) < 2 {
                                        assert!(
                                            began.elapsed() < Duration::from_secs(5),
                                            "test rendezvous unavailable"
                                        );
                                        thread::yield_now();
                                    }
                                }
                                if point == (ExecutionProgress::BeforePrepare { index: 0 }) {
                                    assert!(!collector.unavailable.load(Ordering::Acquire));
                                    if panic_worker {
                                        panic!("genuine test worker unwind");
                                    }
                                    return Err("local-cancel");
                                }
                                Ok(())
                            },
                            &measurement.workers,
                        ),
                    );
                    if panic_worker {
                        assert!(matches!(
                            result,
                            Err(ExecutionError::Relation("WORKER_PANIC"))
                        ));
                    } else {
                        assert!(matches!(
                            result,
                            Err(ExecutionError::Cancelled("local-cancel"))
                        ));
                    }
                    let child = measurement.workers.complete().unwrap();
                    assert!(permit.live.state.lock().unwrap().charged_ns > 0);
                    assert!(child > 0);
                    assert_eq!(measurement.workers.spawned.load(Ordering::Acquire), 4);
                    let outer = permit.finish(&measurement, server, metrics).unwrap();
                    outer.checked_add(child).unwrap()
                }));
            }
            let expected: u64 = handles.into_iter().map(|h| h.join().unwrap()).sum();
            assert_eq!(metrics.lock().unwrap().mutation_cpu_charged_ns, expected);
        });
        assert_eq!(node.read_active().unwrap().2, state);
        assert_eq!(server.mutation_cpu.lock().unwrap().in_flight, 0);
        assert!(!server.mutation_cpu.lock().unwrap().unavailable);
    }
    #[test]
    fn cpu_budget_missing_measurement_or_dropped_permit_disables_future_starts() {
        let mut budget = PaidMutationCpuBudget::new();
        let now = budget.updated;
        budget.reserve(now).unwrap();
        budget.settle(now, None);
        assert_eq!(budget.in_flight, 0);
        assert_eq!(
            budget
                .reserve(now + Duration::from_secs(100))
                .unwrap_err()
                .to_string(),
            "PUBLIC_MUTATION_CPU_UNAVAILABLE"
        );
        let server = server();
        let metrics = Mutex::new(PublicMetrics::default());
        let permit = PaidMutationCpuPermit::acquire(&server, &metrics).unwrap();
        drop(permit);
        let b = server.mutation_cpu.lock().unwrap();
        assert!(b.unavailable);
        assert_eq!(b.in_flight, 0);
    }
    #[test]
    fn cpu_budget_signed_native_success_survives_clock_failure_and_reads_survive_debt() {
        // Both cases use actual producer proof and native state admission; fault only the clock.
        for (fail_at_finish, fail_at_live_finish) in [(false, false), (true, false), (false, true)]
        {
            let failed_clock = fail_at_finish || fail_at_live_finish;
            let directory = tempfile::tempdir().unwrap();
            let clock = super::super::now().unwrap();
            let settings = Settings::development(Some(clock - 100)).unwrap();
            let native = Node::open(directory.path(), settings.clone(), 2).unwrap();
            let packet = native
                .make(
                    native.active().unwrap().0,
                    vec![],
                    crate::development_public(0).unwrap(),
                    clock - 50,
                    4096,
                )
                .unwrap();
            let owner = shared(native);
            let before = owner.lock().unwrap().read_active().unwrap();
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            let address = listener.local_addr().unwrap();
            let stop = Arc::new(AtomicBool::new(false));
            let metrics = Arc::new(Mutex::new(PublicMetrics::default()));
            let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
            let server = PublicServer::new(identity(71), policy).unwrap();
            let budget = server.mutation_cpu.clone();
            if fail_at_finish {
                server.fail_next_cpu_finish.store(true, Ordering::Release);
            }
            server
                .fail_next_live_cpu_finish
                .store(fail_at_live_finish, Ordering::Release);
            let observer = PublicRequestObserver::new(8).unwrap();
            let records = observer.clone();
            let (node, signal, counters) = (owner.clone(), stop.clone(), metrics.clone());
            let worker = thread::spawn(move || {
                serve_public_protected_v3_with_request_observer(
                    listener,
                    node,
                    Duration::from_secs(8),
                    signal,
                    server,
                    counters,
                    records,
                )
                .unwrap()
            });
            let submit = Request::Submit {
                packet: hex::encode(packet.encode().unwrap()),
            };
            let call = |r: &Request, caller: u8| {
                call_public_protected_v3(
                    address,
                    r,
                    &settings,
                    identity(71).public_key(),
                    &identity(caller),
                    policy,
                )
                .unwrap()
            };
            let success = call(&submit, 80);
            assert!(success.ok, "{}", success.value);
            assert_eq!(success.value["block"], hex::encode(packet.id().unwrap()));
            let installed = owner.lock().unwrap().read_active().unwrap();
            assert_ne!(installed, before);
            if !failed_clock {
                // Controlled exhausted local account; clock readings and native calls stay real.
                let mut b = budget.lock().unwrap();
                b.credit_ns = -10_000_000_000;
                b.updated = Instant::now();
            }
            for caller in [81, 82, 83] {
                let denied = call(&submit, caller);
                assert!(!denied.ok);
                assert_eq!(
                    denied.value["error"],
                    if failed_clock {
                        "PUBLIC_MUTATION_CPU_UNAVAILABLE"
                    } else {
                        "PUBLIC_MUTATION_CPU_BUDGET"
                    }
                );
            }
            assert!(call(&Request::Head, 84).ok);
            assert!(
                call(
                    &Request::History {
                        tip: hex::encode(packet.id().unwrap()),
                        after: hex::encode(settings.genesis())
                    },
                    85
                )
                .ok
            );
            assert_eq!(owner.lock().unwrap().read_active().unwrap(), installed);
            stop.store(true, Ordering::Release);
            let m = worker.join().unwrap();
            assert_eq!(
                (m.work_started, m.work_finished, m.completed_submit),
                (1, 1, 1)
            );
            assert_eq!(m.mutation_cpu_reservations, 1);
            assert_eq!(m.mutation_cpu_refusals, 3);
            assert_eq!(m.completed_read, 2);
            assert_eq!(m.mutation_cpu_in_flight_after_shutdown, 0);
            assert_eq!(m.mutation_cpu_unavailable_after_shutdown, failed_clock);
            assert_eq!(
                m.mutation_full_work_cpu_ns + m.mutation_dispatch_excluding_work_cpu_ns,
                m.mutation_cpu_charged_ns
            );
            if failed_clock {
                assert_eq!(m.mutation_cpu_clock_failures, 1);
            } else {
                assert!(m.mutation_cpu_charged_ns > 0);
            }
            let snapshot = observer.snapshot();
            assert!(snapshot.coverage_complete());
            assert_eq!(
                snapshot
                    .records
                    .iter()
                    .filter(|row| row.cpu_settlement.is_some())
                    .count(),
                1,
                "refused CPU starts and reads have no mutation settlement"
            );
            let row = snapshot
                .records
                .iter()
                .find(|row| row.full_work_accepted == Some(true))
                .unwrap();
            assert_eq!(row.dispatch_accepted, Some(true));
            assert!(row.response_frame_complete);
            let phase = row
                .submit_phases
                .iter()
                .find(|phase| phase.phase == SubmitPhase::CpuSettle)
                .unwrap();
            assert!(phase.started && phase.completed);
            assert_eq!(phase.accepted, Some(!failed_clock));
            assert_eq!(phase.error_code, None);
            assert!(phase.wall_ns.is_some() && phase.thread_cpu_ns.is_some());
            let actual = row.cpu_settlement.unwrap();
            assert_eq!(actual.owner_cpu_known, !fail_at_finish);
            assert!(actual.scoped_worker_cpu_known);
            assert_eq!(actual.live_paid_cpu_known, !fail_at_live_finish);
            assert_eq!(actual.residual_cpu_known, !failed_clock);
            assert_eq!(actual.budget_settled, !failed_clock);
            assert_eq!(actual.continuous_journal_persisted, None);
            assert_eq!(row.dispatch_thread_cpu_ns.is_some(), !fail_at_finish);
            assert_eq!(actual.owner_cpu_ns, row.dispatch_thread_cpu_ns);
            assert_eq!(actual.scoped_worker_cpu_ns, Some(0));
            assert_eq!(actual.live_paid_cpu_ns.is_some(), !fail_at_live_finish);
            assert_eq!(actual.residual_cpu_ns.is_some(), !failed_clock);
            if !failed_clock {
                assert_eq!(actual.total_cpu_ns, Some(m.mutation_cpu_charged_ns));
            }
            println!(
                "r5 postclockfailure={fail_at_finish} metrics={}",
                serde_json::to_string(&m).unwrap()
            );
        }
    }
    #[test]
    fn cpu_budget_missing_start_clock_refuses_before_full_verification() {
        let directory = tempfile::tempdir().unwrap();
        let settings = Settings::development(Some(super::super::now().unwrap() - 100)).unwrap();
        let owner = shared(Node::open(directory.path(), settings.clone(), 2).unwrap());
        let before = owner.lock().unwrap().read_active().unwrap();
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let server = PublicServer::new(identity(71), policy).unwrap();
        server.fail_next_cpu_start.store(true, Ordering::Release);
        let (node, signal) = (owner.clone(), stop.clone());
        let worker = thread::spawn(move || {
            serve_public_protected_v3(listener, node, Duration::from_secs(5), signal, server)
                .unwrap()
        });
        let result = call_public_protected_v3(
            address,
            &Request::Submit {
                packet: "00".into(),
            },
            &settings,
            identity(71).public_key(),
            &identity(80),
            policy,
        )
        .unwrap();
        assert!(!result.ok);
        assert_eq!(result.value["error"], "PUBLIC_MUTATION_CPU_UNAVAILABLE");
        assert_eq!(owner.lock().unwrap().read_active().unwrap(), before);
        stop.store(true, Ordering::Release);
        let m = worker.join().unwrap();
        assert_eq!(m.work_started, 0);
        assert_eq!(m.mutation_cpu_reservations, 0);
        assert_eq!(m.mutation_cpu_refusals, 1);
        assert!(m.mutation_cpu_unavailable_after_shutdown);
    }
    #[test]
    fn resource_revision_r20_rejects_signed_old_cookies_and_preserves_control_output_reserve() {
        let s = Settings::development(Some(1)).unwrap();
        let server = server();
        assert_eq!(
            server.policy,
            PublicPolicy::new(8, Duration::from_secs(2)).unwrap()
        );
        assert_eq!((server.policy.bits, server.policy.lifetime_ms), (8, 2000));
        // Preserve exact r10-r15, r18, r19 and alternative candidate inputs;
        // combined r20 rejects them under the unchanged current signature checks.
        assert_eq!(scalar_cpu::COMPLETION_WORK_CAPACITY, 4096);
        for (bits, current_profile, historical_r19, predecessor_profiles) in [
            (
                8,
                "ae83a59b214d10a93bccd557b3c9b20c05742648a52414bc3a2d32ecf03469cb",
                "0f3f0e42d13eb44419c55538198d7bee00206d62c067287e0b9dada7e9d19751",
                [
                    "17d393fcb34624a7dda51a5b8385c6e8deddd4177693379ce431d2a48ad9c332",
                    "85ec5559c48860c02834a89f84a6dc779482c8c8ae09045e8cd161348e91290d",
                    "6d04725d8e7a84560baf69440b1becd79f47c9f1fb5e63b85f1447400c85d43f",
                    "c110c3ccb1e229c3a85f4819b1e087fa819c865b50f8bd3ab78d3b8f45206cb2",
                    "98db0a0a3cf84367cc62b293ace125ecfed37798b45c74e1382c9e625d3955b0",
                    "0d262ab290e74fa827b89bf11b581053eff9c347d54f511899315d4362febadc",
                    "099c63fdd9a5feedd83dea1e681bcf35fa4ce219338df81a46c621ee5f5c028a",
                    "af19bd40e20d1ad8f9ab010c6b40bd26e38a2dfff8105d1af2c92a2b8dcd8a94",
                    "f42c4a65fe07c39b2ec4349231742f20714f4d9b0c12842ff6cb30cdb2e04748",
                    "eac3a96f115592a98d5ebea84ef80b7752f8abbc4270ef7cc6d1e4050510505e",
                ],
            ),
            (
                16,
                "59ee63889ec8f95e2bd6c45789bf7b5ff3b916cf1244a4970f8744ee49bb175b",
                "33ad551362c92985fdd794b4117898abf9ae800b2a5cd482af025014c66b4ff4",
                [
                    "def48acb27beeb6950013850e2306d8bc97f18571485c34226a6ae5563492e4d",
                    "272ea19faf73fd12ca83f43b1854fe6bfdf293848bf593a5f7f69797e88219c7",
                    "82033cc655921f7217f7dba8f844aa5d06a455cceda851af530e91f7672f9ec8",
                    "e171d2942b8abfd95351036464b5451b4562f0854f4b43b2de59c4e486bda176",
                    "0b32dc1c5cb3cd32f127792c2437a7e06afdee24dfd145e6c147ae9effc93973",
                    "1141ff9f730ab723f9499215ae7396ef3c26020973c8ab345179bd78b31da9e7",
                    "fbd012278826496785fbd166d2d920ffa70a3491e52ddf2c9211d782357f9c35",
                    "ef1e7166720901dc7ff6747823fc6c379702acf2e794ce2982e4fbb22492336a",
                    "1f45524fae91b3d13fc9bed2c27a48fc0e0c4e943db6f8dc3724bdd6a0dd30be",
                    "559547f1aa93a3d6aa24399f4e2d7c9fd62926778e459eada7c488f5387bceea",
                ],
            ),
            (
                12,
                "3f88d9d9eb972e2512c39001b34f4678af5ef34c4a2362e6b69090184c1ce203",
                "648bca6f6241e5f31e2fe13f414a60cfcb9d3b030885ab3a2127ba7f425c64c6",
                [
                    "bcb405a632ccea135df5e2fb41b03a5ec3be74f262a77f77b9c082a446b1b255",
                    "986444aaad4ce993ecbf565af7e599bf32ddeac4b195eb2502da3d3135ba276b",
                    "ffdf6e0653a4c1cb89fd92414ddc75052a100c75423b51b4cf86fed6d9c39258",
                    "af74a97fd543741369cf58b5e58a16f33ea74d71bb4d4641ab4700827bac1607",
                    "56f683ca9a56a872747f58899c2734763303ad547cabf88d24a18c3994517d15",
                    "dfdba7a8bfc98ff3019425222a7d66d1e7d75dd164fad5eda3d9a54d61e5e5ce",
                    "a589532b416e0d35273235ec692cf47040edf182df2121702c1b237c8cff52e7",
                    "9eb8b90a2b797a4cce6c35eb3da0dfe3eec6f125b076c353301b2d82ed9d9377",
                    "2b6312e818992d9d323e457eb350824bcaa0f32162f565f336cf0a90fd983fc6",
                    "49613f580225a1696c484d45721c8e5c9a342557df434b9d33a020c86e3add0b",
                ],
            ),
        ] {
            let policy = PublicPolicy::new(bits, Duration::from_secs(2)).unwrap();
            assert_eq!(hex::encode(policy.id()), current_profile);
            let owner = PublicServer::new(identity(71), policy).unwrap();
            let h = hello(2, 1);
            let current = owner.cookie(&s, h, "127.0.0.1:1".parse().unwrap()).unwrap();
            for predecessor_profile in predecessor_profiles.into_iter().chain([historical_r19]) {
                let old = digest(predecessor_profile).unwrap();
                let mut predecessor = current.clone();
                predecessor.profile = predecessor_profile.into();
                predecessor.mac =
                    hex::encode(hmac(&owner.secret, &predecessor.unsigned().unwrap()));
                predecessor.signature = owner
                    .identity
                    .sign(&predecessor.server_message().unwrap())
                    .unwrap();
                validate_challenge_context(
                    &serde_json::to_vec(&predecessor).unwrap(),
                    &predecessor,
                    &h,
                    &s,
                    owner.identity.public_key(),
                    policy,
                    old,
                )
                .unwrap();
                assert_eq!(
                    owner
                        .validate(&predecessor, &s, true)
                        .unwrap_err()
                        .to_string(),
                    "PUBLIC_COOKIE_CONTEXT"
                );
                assert_eq!(
                    validate_challenge_context(
                        &serde_json::to_vec(&current).unwrap(),
                        &current,
                        &h,
                        &s,
                        owner.identity.public_key(),
                        policy,
                        old,
                    )
                    .unwrap_err()
                    .to_string(),
                    "PUBLIC_CHALLENGE_CONTEXT"
                );
            }
        }
        let mut c = server
            .cookie(&s, hello(2, 1), "127.0.0.1:1".parse().unwrap())
            .unwrap();
        for old_profile in [
            "947e9272b16ca79e339bda28b9c0c26e31d898ead9828bb5f1ca9e2e7c382bbd",
            "55f555756953a4c4ba713686909c6e0554238af4048864befc6ea54aaff35b67",
            "d6cf554e06987a2f2d271e9deca10c2332a15185aec3b9fb056e8c224ba71128",
            "788393e580ec629f29bda7976c93b25f5df09cf327cfca139b8f239e6aee53e6",
            "6f7b5a6018a8f78044c932b9559af21a3a02808c2773447ba96de0935816a41e",
            "5eb1d63ec9effefbc7acaeeb8ec059e5acdbc63f31e6f1c9d005a8d2dd842efd",
            "cf406b884745823ae050d3d51087d43da10c1abcbd655af9c29e84dd1492e0ec",
            "fdc9af27f01e2ffdb8e6a24b2303ed90d5d1d3ad88f2f08d686d780e29f0bd41",
            "b32629eb243707bb1baad647ece89f22845593b91dd58490dbd6ccc695528c1d",
            "ff9e0505125c8589cc29cdf359566986eb671409377fc01aac2abb41739f1dfe",
        ] {
            c.profile = old_profile.into();
            c.mac = hex::encode(hmac(&server.secret, &c.unsigned().unwrap()));
            c.signature = server.identity.sign(&c.server_message().unwrap()).unwrap();
            verify_hex_strict(
                server.identity.public_key(),
                &c.server_message().unwrap(),
                &c.signature,
            )
            .unwrap();
            assert_eq!(
                server.validate(&c, &s, true).unwrap_err().to_string(),
                "PUBLIC_COOKIE_CONTEXT"
            );
        }
        let default_server = PublicServer::new(identity(71), PublicPolicy::development()).unwrap();
        let h = hello(2, 1);
        let current = default_server
            .cookie(&s, h, "127.0.0.1:1".parse().unwrap())
            .unwrap();
        for old_profile in [
            "31dd4c31841a1416a2ad7e0d8026e7acaa234cddd8f89e9b1bca3f2ad2a1f6bc",
            "8f3026d7ba045e5c473b1655c8062e67e9334601d4d159f42c15ca28f30049f3",
            "896ca15c2035acfd2f2c7e229b847e531e3c21a03eab8f466ca910f6c3213386",
            "88d586d82a8708bf8b6718848bae990421b4efdec26da0c911a743f9d5750b8c",
        ] {
            let old = digest(old_profile).unwrap();
            let mut legacy = current.clone();
            legacy.profile = hex::encode(old);
            legacy.mac = hex::encode(hmac(&default_server.secret, &legacy.unsigned().unwrap()));
            legacy.signature = default_server
                .identity
                .sign(&legacy.server_message().unwrap())
                .unwrap();
            validate_challenge_context(
                &serde_json::to_vec(&legacy).unwrap(),
                &legacy,
                &h,
                &s,
                default_server.identity.public_key(),
                default_server.policy,
                old,
            )
            .unwrap();
            assert_eq!(
                default_server
                    .validate(&legacy, &s, true)
                    .unwrap_err()
                    .to_string(),
                "PUBLIC_COOKIE_CONTEXT"
            );
            assert_eq!(
                validate_challenge_context(
                    &serde_json::to_vec(&current).unwrap(),
                    &current,
                    &h,
                    &s,
                    default_server.identity.public_key(),
                    default_server.policy,
                    old
                )
                .unwrap_err()
                .to_string(),
                "PUBLIC_CHALLENGE_CONTEXT"
            );
        }
        let pool = Arc::new(Mutex::new(0));
        let bulk = BufferPermit::acquire(
            pool.clone(),
            MAX_OUTPUT_BYTES - CONTROL_OUTPUT_RESERVE,
            MAX_OUTPUT_BYTES - CONTROL_OUTPUT_RESERVE,
        )
        .unwrap();
        assert!(
            BufferPermit::acquire(pool.clone(), 1, MAX_OUTPUT_BYTES - CONTROL_OUTPUT_RESERVE)
                .is_err()
        );
        let control =
            BufferPermit::acquire(pool.clone(), response_maximum(2) * 4, MAX_OUTPUT_BYTES).unwrap();
        assert!(*pool.lock().unwrap() <= MAX_OUTPUT_BYTES);
        drop((bulk, control));
        assert_eq!(*pool.lock().unwrap(), 0);
    }
    #[test]
    fn r4_typed_full_and_poison_keep_lane_body_reservations_atomic() {
        let settings = Settings::development(Some(1)).unwrap();
        let server = server();
        let mut cookie = server
            .cookie(&settings, hello(1, 1), "127.0.0.1:1".parse().unwrap())
            .unwrap();
        let mutation = Arc::new(Mutex::new(0));
        let reads = Arc::new(Mutex::new(0));
        let body = Arc::new(Mutex::new(0));
        let full = BufferPermit::acquire(
            body.clone(),
            MAX_PAID_BODY_BYTES - READ_BODY_RESERVE,
            MAX_PAID_BODY_BYTES,
        )
        .unwrap();
        for _ in 0..64 {
            assert!(try_paid_permits(&cookie, &mutation, &reads, &body)
                .unwrap()
                .is_none());
            assert_eq!(
                *mutation.lock().unwrap(),
                0,
                "temporary lane must roll back"
            );
            assert_eq!(*reads.lock().unwrap(), 0);
            assert_eq!(
                *body.lock().unwrap(),
                MAX_PAID_BODY_BYTES - READ_BODY_RESERVE
            );
        }
        cookie.op = 2;
        let read = try_paid_permits(&cookie, &mutation, &reads, &body)
            .unwrap()
            .unwrap();
        assert_eq!(*reads.lock().unwrap(), 1);
        drop(read);
        assert_eq!(*reads.lock().unwrap(), 0);
        drop(full);
        cookie.op = 1;
        let held: Vec<_> = (0..MAX_MUTATING_GRANTS)
            .map(|_| BufferPermit::acquire(mutation.clone(), 1, MAX_MUTATING_GRANTS).unwrap())
            .collect();
        assert!(try_paid_permits(&cookie, &mutation, &reads, &body)
            .unwrap()
            .is_none());
        assert_eq!(*body.lock().unwrap(), 0);
        drop(held);
        let accepted = try_paid_permits(&cookie, &mutation, &reads, &body)
            .unwrap()
            .unwrap();
        assert_eq!(*mutation.lock().unwrap(), 1);
        assert_eq!(*body.lock().unwrap(), 3);
        drop(accepted);
        assert_eq!(*mutation.lock().unwrap(), 0);
        assert_eq!(*body.lock().unwrap(), 0);
        let poison = body.clone();
        assert!(thread::spawn(move || {
            let _held = poison.lock().unwrap();
            panic!("controlled poison");
        })
        .join()
        .is_err());
        assert_eq!(
            try_paid_permits(&cookie, &mutation, &reads, &body)
                .err()
                .unwrap()
                .to_string(),
            "PUBLIC_BUFFER_POOL"
        );
        assert_eq!(
            *mutation.lock().unwrap(),
            0,
            "poison must release its temporary lane"
        );
        assert_eq!(*reads.lock().unwrap(), 0);
    }
    #[test]
    fn r4_pending_heads_use_validated_readiness_and_original_expiry_boundaries() {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let settings = Settings::development(Some(1)).unwrap();
        let server = server();
        let epoch = Instant::now();
        let expiry = epoch + Duration::from_millis(2000);
        let mut connections = BTreeMap::new();
        let mut peers = Vec::new();
        for id in 0..8u64 {
            peers.push(TcpStream::connect(address).unwrap());
            let (socket, peer) = listener.accept().unwrap();
            socket.set_nonblocking(true).unwrap();
            let op = if id % 2 == 0 { 1 } else { 2 };
            let order = PendingOrder {
                sequence: 8 - id,
                entered_at: epoch,
            };
            let stage = match id {
                0 => Stage::Solution {
                    cookie: server.cookie(&settings, hello(op, 1), peer).unwrap(),
                    bytes: vec![],
                },
                1 => Stage::Hello(vec![]),
                2..=5 => Stage::WaitChallenge {
                    hello: hello(op, 1),
                    pending: order,
                },
                _ => Stage::WaitGrant {
                    cookie: server.cookie(&settings, hello(op, 1), peer).unwrap(),
                    pending: order,
                },
            };
            connections.insert(
                id,
                Connection {
                    _connection_permit: None, // Pure FIFO-order fixture, no served socket.
                    intake_lease: None,
                    observation: None,
                    id,
                    socket,
                    peer,
                    deadline: expiry,
                    stage,
                    total_deadline: epoch + Duration::from_secs(30),
                    permit: None,
                    lane_permit: None,
                    cancelled: Arc::new(AtomicBool::new(false)),
                },
            );
        }
        let heads = PendingHeads::collect(&connections, expiry - Duration::from_nanos(1));
        assert!(heads.is_head(PendingKind::Challenge, 1, 4));
        assert!(heads.is_head(PendingKind::Challenge, 2, 5));
        assert!(heads.is_head(PendingKind::Grant, 1, 6));
        assert!(heads.is_head(PendingKind::Grant, 2, 7));
        assert!(
            !heads.is_head(PendingKind::Challenge, 1, 0),
            "older unsolved accept is not a ready head"
        );
        for now in [expiry, expiry + Duration::from_nanos(1)] {
            let expired = PendingHeads::collect(&connections, now);
            assert!(expired
                .challenge
                .iter()
                .chain(&expired.grant)
                .all(Option::is_none));
        }
        for _ in 0..64 {
            let _ = PendingHeads::collect(&connections, epoch);
        }
        assert!(connections.values().all(|c| c.deadline == expiry
            && c.total_deadline == epoch + Duration::from_secs(30)
            && c.permit.is_none()
            && c.lane_permit.is_none()));
        let mut order = u64::MAX;
        assert_eq!(
            PendingOrder::next(&mut order).err().unwrap().to_string(),
            "PUBLIC_PENDING_ORDER"
        );
        assert_eq!(order, u64::MAX);
        drop((connections, peers));
    }
    #[test]
    fn r4_correctly_signed_old_and_new_challenges_are_incompatible_both_directions() {
        let settings = Settings::development(Some(1)).unwrap();
        let server = server();
        let hello = hello(2, 1);
        let current = server
            .cookie(&settings, hello, "127.0.0.1:1".parse().unwrap())
            .unwrap();
        validate_challenge_context(
            &serde_json::to_vec(&current).unwrap(),
            &current,
            &hello,
            &settings,
            server.identity.public_key(),
            server.policy,
            server.policy.id(),
        )
        .unwrap();
        for old in [
            "fdc9af27f01e2ffdb8e6a24b2303ed90d5d1d3ad88f2f08d686d780e29f0bd41",
            "b32629eb243707bb1baad647ece89f22845593b91dd58490dbd6ccc695528c1d",
            "ff9e0505125c8589cc29cdf359566986eb671409377fc01aac2abb41739f1dfe",
        ] {
            let expected = digest(old).unwrap();
            let mut legacy = current.clone();
            legacy.profile = old.into();
            legacy.mac = hex::encode(hmac(&server.secret, &legacy.unsigned().unwrap()));
            legacy.signature = server
                .identity
                .sign(&legacy.server_message().unwrap())
                .unwrap();
            verify_hex_strict(
                server.identity.public_key(),
                &legacy.server_message().unwrap(),
                &legacy.signature,
            )
            .unwrap();
            validate_challenge_context(
                &serde_json::to_vec(&legacy).unwrap(),
                &legacy,
                &hello,
                &settings,
                server.identity.public_key(),
                server.policy,
                expected,
            )
            .unwrap();
            assert_eq!(
                server
                    .validate(&legacy, &settings, true)
                    .unwrap_err()
                    .to_string(),
                "PUBLIC_COOKIE_CONTEXT"
            );
            assert_eq!(
                validate_challenge_context(
                    &serde_json::to_vec(&legacy).unwrap(),
                    &legacy,
                    &hello,
                    &settings,
                    server.identity.public_key(),
                    server.policy,
                    server.policy.id()
                )
                .unwrap_err()
                .to_string(),
                "PUBLIC_CHALLENGE_CONTEXT"
            );
            assert_eq!(
                validate_challenge_context(
                    &serde_json::to_vec(&current).unwrap(),
                    &current,
                    &hello,
                    &settings,
                    server.identity.public_key(),
                    server.policy,
                    expected
                )
                .unwrap_err()
                .to_string(),
                "PUBLIC_CHALLENGE_CONTEXT"
            );
        }
    }
    #[test]
    fn r4_real_paid_fifo_read_service_and_native_admission_after_holder_release() {
        let directory = tempfile::tempdir().unwrap();
        let clock = super::super::now().unwrap();
        let settings = Settings::development(Some(clock - 100)).unwrap();
        let source = Node::open(directory.path(), settings.clone(), 2).unwrap();
        let packet = source
            .make(
                source.active().unwrap().0,
                vec![],
                crate::development_public(0).unwrap(),
                clock - 50,
                4096,
            )
            .unwrap();
        let raw = serde_json::to_vec(&Request::Submit {
            packet: hex::encode(packet.encode().unwrap()),
        })
        .unwrap();
        let owner = shared(source);
        let observer = PublicRequestObserver::new(32).unwrap();
        let records = observer.clone();
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let metrics = Arc::new(Mutex::new(PublicMetrics::default()));
        let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let (signal, counters, node) = (stop.clone(), metrics.clone(), owner.clone());
        let worker = thread::spawn(move || {
            serve_public_protected_v3_with_request_observer(
                listener,
                node,
                Duration::from_secs(8),
                signal,
                PublicServer::new(identity(71), policy).unwrap(),
                counters,
                records,
            )
            .unwrap()
        });
        let mut held = Vec::new();
        for i in 0..8 {
            let caller = identity(80 + i);
            let mut h = hello(1, 1);
            h.caller = digest(caller.public_key()).unwrap();
            held.push(paid_grant(address, h, &caller, policy).unwrap());
        }
        let mut pending = Vec::new();
        for i in 0..3 {
            let caller = identity(90 + i);
            let mut h = hello(1, if i == 0 { raw.len() } else { 1 });
            h.caller = digest(caller.public_key()).unwrap();
            if i == 0 {
                h.digest = hash(b"public-request-body-v3", &[&raw]);
            }
            pending.push(paid_solution_only(address, h, &caller, policy).unwrap());
            wait_metric(&metrics, |m| m.pending_grant_entered == 9 + u64::from(i));
        }
        let read = call_public_protected_v3(
            address,
            &Request::Head,
            &settings,
            identity(71).public_key(),
            &identity(99),
            policy,
        )
        .unwrap();
        assert!(read.ok);
        assert_eq!(read.value["height"], 0);
        drop(held.pop());
        let (mut first, cookie, _, deadline) = pending.remove(0);
        let ready: Value =
            serde_json::from_slice(&client_frame(&mut first, 256, deadline).unwrap()).unwrap();
        assert_eq!(ready["cookie_digest"], hex::encode(cookie.id().unwrap()));
        for (socket, _, _, _) in &pending {
            socket.set_nonblocking(true).unwrap();
            assert_eq!(
                socket.peek(&mut [0; 1]).unwrap_err().kind(),
                std::io::ErrorKind::WouldBlock
            );
            socket.set_nonblocking(false).unwrap();
        }
        client_write(&mut first, &raw, deadline).unwrap();
        let response: Response = serde_json::from_slice(
            &client_frame(
                &mut first,
                response_maximum(1),
                Instant::now() + Duration::from_secs(2),
            )
            .unwrap(),
        )
        .unwrap();
        verify_hex_strict(
            identity(71).public_key(),
            &response.message().unwrap(),
            &response.signature,
        )
        .unwrap();
        assert!(response.ok, "{}", response.value);
        drop(first);
        let (mut second, cookie, _, deadline) = pending.remove(0);
        let ready: Value =
            serde_json::from_slice(&client_frame(&mut second, 256, deadline).unwrap()).unwrap();
        assert_eq!(ready["cookie_digest"], hex::encode(cookie.id().unwrap()));
        pending[0].0.set_nonblocking(true).unwrap();
        assert_eq!(
            pending[0].0.peek(&mut [0; 1]).unwrap_err().kind(),
            std::io::ErrorKind::WouldBlock
        );
        pending[0].0.set_nonblocking(false).unwrap();
        drop(second);
        let (mut third, cookie, _, deadline) = pending.remove(0);
        let ready: Value =
            serde_json::from_slice(&client_frame(&mut third, 256, deadline).unwrap()).unwrap();
        assert_eq!(ready["cookie_digest"], hex::encode(cookie.id().unwrap()));
        drop((third, held));
        assert_eq!(owner.lock().unwrap().stats().unwrap()["height"], 1);
        stop.store(true, Ordering::Release);
        let m = worker.join().unwrap();
        assert_eq!(m.completed_submit, 1);
        assert_eq!(m.work_started, 1);
        assert_eq!(m.work_finished, 1);
        assert_eq!(m.work_failed, 0);
        assert_eq!(m.peak_mutating_grants, 8);
        assert_eq!(m.lane_capacity_refusals, 0);
        assert_eq!(
            m.pending_challenge_entered,
            m.pending_challenge_granted + m.pending_challenge_closed
        );
        assert_eq!(
            m.pending_grant_entered,
            m.pending_grant_granted + m.pending_grant_closed
        );
        assert_eq!(m.mutating_grants_after_shutdown, 0);
        assert_eq!(m.read_grants_after_shutdown, 0);
        assert_eq!(m.paid_body_reserved_bytes_after_shutdown, 0);
        let snapshot = observer.snapshot();
        assert_eq!(snapshot.measurement_failures, 0);
        assert_eq!(snapshot.records_not_retained, 0);
        assert!(snapshot
            .records
            .iter()
            .all(|r| r.complete && r.physical_network_bytes.is_none()));
        assert_eq!(
            snapshot
                .records
                .iter()
                .filter(|r| r.full_work_started)
                .count(),
            1
        );
        assert!(snapshot
            .records
            .iter()
            .filter(|r| !r.task_created)
            .all(|r| !r.full_work_started && r.full_work_thread_cpu_ns.is_none()));
    }
    struct PendingErrorFixture {
        connections: BTreeMap<u64, Connection>,
        peer: TcpStream,
        intake: ListenerIntake,
        observer: PublicRequestObserver,
        metrics: Mutex<PublicMetrics>,
        stop: AtomicBool,
        server: PublicServer,
        settings: Settings,
    }
    impl PendingErrorFixture {
        fn new(kind: Option<PendingKind>) -> Self {
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            let peer = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
            peer.set_read_timeout(Some(Duration::from_secs(5))).unwrap();
            let (socket, address) = listener.accept().unwrap();
            let intake = ListenerIntake::new();
            let observer = PublicRequestObserver::new(1).unwrap();
            let accepted = AcceptedConnection {
                socket,
                intake_lease: None,
                connection_permit: Some(
                    BufferPermit::acquire(intake.connections.clone(), 1, MAX_CONNECTIONS).unwrap(),
                ),
                observation: observer.connection(),
            };
            let mut id = 0;
            let mut conn = accepted.into_connection(address, &mut id, &intake).unwrap();
            conn.intake_lease.as_ref().unwrap().protect().unwrap();
            conn.deadline = Instant::now() + Duration::from_secs(60);
            conn.total_deadline = conn.deadline;
            let server = server();
            let settings = Settings::development(Some(1)).unwrap();
            let cookie = server.cookie(&settings, hello(1, 1), address).unwrap();
            let pending = PendingOrder::next(&mut 0).unwrap();
            let mut metrics = PublicMetrics::default();
            conn.stage = match kind {
                Some(PendingKind::Challenge) => {
                    metrics.pending_challenge_entered = 1;
                    Stage::WaitChallenge {
                        hello: hello(1, 1),
                        pending,
                    }
                }
                Some(PendingKind::Grant) => {
                    metrics.pending_grant_entered = 1;
                    Stage::WaitGrant { cookie, pending }
                }
                None => Stage::Solution {
                    cookie,
                    bytes: Vec::new(),
                },
            };
            let record = conn.observation.as_ref().unwrap();
            record.request(1, [3; 32]);
            if let Some(kind) = kind {
                record.pending_started(matches!(kind, PendingKind::Grant), pending.entered_at);
            }
            Self {
                connections: BTreeMap::from([(id, conn)]),
                peer,
                intake,
                observer,
                metrics: Mutex::new(metrics),
                stop: AtomicBool::new(false),
                server,
                settings,
            }
        }
        fn finish_error(mut self, error: crate::Error, now: Instant, expired: bool) {
            let conn = self.connections.get_mut(&1).unwrap();
            let deadline = conn.deadline;
            // Use the reactor's actual consumed-stage transition and error
            // owner, then perform its original connection removal and Drop.
            let current = std::mem::replace(&mut conn.stage, Stage::Await);
            let phase = current.phase();
            let pending = current.pending();
            let cancelled = conn.cancelled.clone();
            record_stage_error(conn, phase, pending, &error, &self.metrics, &self.stop, now)
                .unwrap();
            assert_eq!(
                conn.deadline, deadline,
                "refusal must not move the deadline"
            );
            drop(current);
            drop(self.connections.remove(&1));
            assert!(self.connections.is_empty());
            assert!(cancelled.load(Ordering::Acquire));
            assert_eq!(*self.intake.connections.lock().unwrap(), 0);
            assert_eq!(*self.intake.body_pool.lock().unwrap(), 0);
            assert_eq!(*self.intake.mutating_grants.lock().unwrap(), 0);
            assert_eq!(*self.intake.read_grants.lock().unwrap(), 0);
            assert_eq!(*self.intake.output_pool.lock().unwrap(), 0);
            assert_eq!(self.peer.read(&mut [0u8; 1]).unwrap(), 0);
            let m = self.metrics.lock().unwrap();
            assert_eq!(m.retained_phase_errors.get(phase), Some(&1));
            assert_eq!(m.expired_connections, u64::from(expired));
            assert_eq!(
                m.expired_phase_counts.get(phase).copied().unwrap_or(0),
                u64::from(expired)
            );
            assert_eq!(m.pending_challenge_closed, m.pending_challenge_entered);
            assert_eq!(m.pending_grant_closed, m.pending_grant_entered);
            assert_eq!(m.pending_challenge_granted + m.pending_grant_granted, 0);
            assert_eq!(m.work_started + m.tasks_enqueued + m.body_bytes_received, 0);
            let snapshot = self.observer.snapshot();
            assert!(snapshot.coverage_complete());
            assert_eq!(snapshot.accepted_connections_seen, 1);
            assert_eq!(snapshot.records.len(), 1);
            let row = &snapshot.records[0];
            assert_eq!(row.terminal_phase, Some(phase));
            assert_eq!(
                row.terminal_error_code,
                error.code().map(crate::ErrorCode::as_str)
            );
            assert!(row.complete && row.connection_closed);
            assert!(!row.task_created && !row.dispatch_started && !row.full_work_started);
        }
    }

    #[test]
    fn r4_pending_stage_deadline_error_counts_expiry_once_and_releases_connection() {
        for kind in [PendingKind::Challenge, PendingKind::Grant] {
            let mut f = PendingErrorFixture::new(Some(kind));
            let conn = f.connections.get_mut(&1).unwrap();
            // Deterministically enter the inner check after the original
            // deadline. No sleep or public timeout/budget change is needed.
            conn.deadline = Instant::now() - Duration::from_nanos(1);
            let error = pending_alive(conn, &f.stop, conn.stage.phase()).unwrap_err();
            assert!(error.is(crate::ErrorCode::PublicRequestDeadline));
            f.finish_error(error, Instant::now(), true);
        }
    }

    #[test]
    fn r4_pending_early_stop_eof_and_cancelled_errors_are_not_expiry() {
        for case in ["stop", "eof", "cancelled"] {
            let mut f = PendingErrorFixture::new(Some(PendingKind::Grant));
            f.stop.store(case == "stop", Ordering::Release);
            let conn = f.connections.get_mut(&1).unwrap();
            if case == "eof" {
                f.peer.shutdown(std::net::Shutdown::Write).unwrap();
                // Wait only for the actual local FIN; do not infer EOF from
                // an unscheduled nonblocking observation.
                conn.socket
                    .set_read_timeout(Some(Duration::from_secs(5)))
                    .unwrap();
                conn.socket.set_nonblocking(false).unwrap();
            } else if case == "cancelled" {
                conn.deadline = Instant::now() - Duration::from_nanos(1);
                conn.cancelled.store(true, Ordering::Release);
            }
            let error = pending_alive(conn, &f.stop, conn.stage.phase()).unwrap_err();
            let expected = match case {
                "stop" => crate::ErrorCode::PublicRequestDeadline,
                "eof" => crate::ErrorCode::PublicEof,
                _ => crate::ErrorCode::PublicRequestCancelled,
            };
            assert!(error.is(expected));
            // The real stop error occurs before expiry, but the error owner
            // may observe it after expiry. It must remain shutdown evidence.
            let observed = if case == "stop" {
                assert!(Instant::now() < conn.deadline);
                conn.deadline + Duration::from_nanos(1)
            } else {
                Instant::now()
            };
            f.finish_error(error, observed, false);
        }
    }

    #[test]
    fn r4_cookie_time_refusal_counts_expiry_only_after_original_deadline() {
        for expired in [false, true] {
            let mut f = PendingErrorFixture::new(None);
            let conn = f.connections.get_mut(&1).unwrap();
            let Stage::Solution { cookie, .. } = &mut conn.stage else {
                panic!("original Solution stage required")
            };
            if expired {
                // Keep the issued, signed cookie and its two-second lifetime;
                // advance only this fixture's private monotonic server epoch.
                f.server.started = Instant::now() - Duration::from_secs(3);
                conn.deadline = f.server.started + Duration::from_millis(cookie.expires_tick_ms);
            } else {
                // validate also uses CookieExpired for impossible issue times.
                // Such a refusal must not create an expiry before the original
                // connection deadline, even though its code is recognized.
                cookie.issued_tick_ms = f.server.tick().unwrap() + 60_000;
                cookie.expires_tick_ms = cookie.issued_tick_ms + f.server.policy.lifetime_ms;
            }
            let error = f.server.validate(cookie, &f.settings, true).unwrap_err();
            assert!(error.is(crate::ErrorCode::PublicCookieExpired));
            f.finish_error(error, Instant::now(), expired);
        }
    }

    #[test]
    fn r4_unrelated_eof_after_deadline_keeps_its_original_error_class() {
        let mut f = PendingErrorFixture::new(None);
        f.peer.shutdown(std::net::Shutdown::Write).unwrap();
        let conn = f.connections.get_mut(&1).unwrap();
        conn.stage = Stage::Hello(Vec::new());
        conn.socket
            .set_read_timeout(Some(Duration::from_secs(5)))
            .unwrap();
        conn.socket.set_nonblocking(false).unwrap();
        conn.deadline = Instant::now() - Duration::from_nanos(1);
        let error = read_available(&mut conn.socket, &mut Vec::new(), HELLO_BYTES).unwrap_err();
        assert!(error.is(crate::ErrorCode::PublicEof));
        f.finish_error(error, Instant::now(), false);
    }

    #[test]
    fn r4_paid_pending_eof_original_expiry_and_shutdown_never_create_body_or_work() {
        let directory = tempfile::tempdir().unwrap();
        let settings = Settings::development(Some(super::super::now().unwrap() - 100)).unwrap();
        let node = shared(Node::open(directory.path(), settings, 2).unwrap());
        let before = node.lock().unwrap().read_active().unwrap();
        let observer = PublicRequestObserver::new(16).unwrap();
        let records = observer.clone();
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let metrics = Arc::new(Mutex::new(PublicMetrics::default()));
        let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let (signal, counters, owner) = (stop.clone(), metrics.clone(), node.clone());
        let worker = thread::spawn(move || {
            serve_public_protected_v3_with_request_observer(
                listener,
                owner,
                Duration::from_secs(8),
                signal,
                PublicServer::new(identity(71), policy).unwrap(),
                counters,
                records,
            )
            .unwrap()
        });
        let mut holders = Vec::new();
        for i in 0..8 {
            let caller = identity(80 + i);
            let mut h = hello(1, 1);
            h.caller = digest(caller.public_key()).unwrap();
            holders.push(paid_grant(address, h, &caller, policy).unwrap());
        }
        let create = |n| {
            let caller = identity(n);
            let mut h = hello(1, 1);
            h.caller = digest(caller.public_key()).unwrap();
            paid_solution_only(address, h, &caller, policy).unwrap()
        };
        let cancelled = create(90);
        wait_metric(&metrics, |m| m.pending_grant_entered == 9);
        drop(cancelled);
        wait_metric(&metrics, |m| m.pending_grant_closed == 1);
        let (mut expired, cookie, _, _) = create(91);
        wait_metric(&metrics, |m| m.pending_grant_entered == 10);
        let original_interval = (cookie.issued_tick_ms, cookie.expires_tick_ms);
        // The inspection read deliberately waits longer than the server's2s
        // cookie to distinguish server expiry from a client's earlier timeout.
        // It is not a change to the public client's original read budget.
        assert_eq!(
            client_frame(&mut expired, 256, Instant::now() + Duration::from_secs(3))
                .unwrap_err()
                .to_string(),
            "FRAME_EOF"
        );
        assert_eq!(
            (cookie.issued_tick_ms, cookie.expires_tick_ms),
            original_interval
        );
        wait_metric(&metrics, |m| m.pending_grant_closed == 2);
        assert!(
            metrics
                .lock()
                .unwrap()
                .expired_phase_counts
                .get("solution")
                .copied()
                .unwrap_or(0)
                >= 1
        );
        let stopping = create(92);
        wait_metric(&metrics, |m| m.pending_grant_entered == 11);
        stop.store(true, Ordering::Release);
        let m = worker.join().unwrap();
        assert_eq!(
            m.spent_reservations, 11,
            "one reservation per complete valid Solution"
        );
        assert_eq!(m.pending_grant_granted, 8);
        assert_eq!(m.pending_grant_closed, 3);
        assert_eq!(
            m.pending_grant_entered,
            m.pending_grant_granted + m.pending_grant_closed
        );
        assert_eq!(m.work_started, 0);
        assert_eq!(m.tasks_enqueued, 0);
        assert_eq!(m.body_bytes_received, 0);
        assert_eq!(m.paid_body_reserved_bytes_after_shutdown, 0);
        assert_eq!(m.mutating_grants_after_shutdown, 0);
        assert_eq!(m.read_grants_after_shutdown, 0);
        assert_eq!(node.lock().unwrap().read_active().unwrap(), before);
        drop((expired, stopping, holders));
        let snap = observer.snapshot();
        assert_eq!(snap.accepted_connections_seen, 11);
        assert_eq!(snap.records_not_retained, 0);
        assert_eq!(snap.measurement_failures, 0);
        let pending: Vec<_> = snap
            .records
            .iter()
            .filter(|r| r.frames[2].complete && !r.frames[3].complete)
            .collect();
        assert_eq!(pending.len(), 3);
        assert!(pending.iter().all(|r| r.complete
            && !r.task_created
            && !r.dispatch_started
            && !r.full_work_started
            && r.full_work_thread_cpu_ns.is_none()
            && r.dispatch_thread_cpu_ns.is_none()
            && r.frames[4].bytes_read == 0));
    }
    #[test]
    fn r4_challenge_burst_waits_with_existing_read_reserve_and_actual_shutdown() {
        let directory = tempfile::tempdir().unwrap();
        let settings = Settings::development(Some(super::super::now().unwrap() - 100)).unwrap();
        let node = shared(Node::open(directory.path(), settings.clone(), 2).unwrap());
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let metrics = Arc::new(Mutex::new(PublicMetrics::default()));
        let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let (signal, counters) = (stop.clone(), metrics.clone());
        let worker = thread::spawn(move || {
            serve_public_protected_v3_with_metrics(
                listener,
                node,
                Duration::from_secs(4),
                signal,
                PublicServer::new(identity(71), policy).unwrap(),
                counters,
            )
            .unwrap()
        });
        let mut held = Vec::new();
        let deadline = Instant::now() + Duration::from_secs(2);
        for i in 0..48u8 {
            let mut socket = TcpStream::connect(address).unwrap();
            let mut h = hello(1, 1);
            h.caller = digest(identity(80 + i).public_key()).unwrap();
            client_write(&mut socket, &h.encode(), deadline).unwrap();
            held.push(socket);
        }
        let read = call_public_protected_v3(
            address,
            &Request::Head,
            &settings,
            identity(71).public_key(),
            &identity(129),
            policy,
        )
        .unwrap();
        assert!(read.ok);
        for socket in &mut held {
            let c: Cookie =
                serde_json::from_slice(&client_frame(socket, 2048, deadline).unwrap()).unwrap();
            verify_hex_strict(
                identity(71).public_key(),
                &c.server_message().unwrap(),
                &c.signature,
            )
            .unwrap();
        }
        drop(held);
        stop.store(true, Ordering::Release);
        let m = worker.join().unwrap();
        assert_eq!(m.issued_challenges, 49);
        assert_eq!(m.challenge_budget_refusals, 0);
        assert!(m.peak_pending_challenge > 1);
        assert!(m.peak_connections <= MAX_CONNECTIONS);
        assert_eq!(
            m.pending_challenge_entered,
            m.pending_challenge_granted + m.pending_challenge_closed
        );
        assert_eq!(
            m.pending_grant_entered,
            m.pending_grant_granted + m.pending_grant_closed
        );
        assert_eq!(m.completed_read, 1);
        assert_eq!(m.work_started, 0);
        assert_eq!(m.paid_body_reserved_bytes_after_shutdown, 0);
        assert_eq!(m.mutating_grants_after_shutdown, 0);
        assert_eq!(m.read_grants_after_shutdown, 0);
    }
    #[test]
    fn pool_body_guard_checks_shape_before_vector_allocation_and_closed_metadata() {
        let request = Request::PoolSubmitBundle {
            pool_context: "ab".repeat(32),
            transactions: vec!["cd".repeat(MIN_POOL_RAW)],
        };
        let bytes = serde_json::to_vec(&request).unwrap();
        assert_eq!(canonical_request(&bytes, 4).unwrap(), request);
        for rows in [
            vec![],
            vec!["cd".repeat(MIN_POOL_RAW - 1)],
            vec!["cd".repeat(MAX_POOL_RAW + 1)],
            vec!["cd".repeat(MIN_POOL_RAW); MAX_POOL_MEMBERS + 1],
            vec!["CD".repeat(MIN_POOL_RAW)],
        ] {
            let raw = serde_json::to_vec(&Request::PoolSubmitBundle {
                pool_context: "ab".repeat(32),
                transactions: rows,
            })
            .unwrap();
            assert!(canonical_request(&raw, 4).is_err());
        }
        for change in [
            bytes
                .iter()
                .map(|b| if *b == b'c' { b'G' } else { *b })
                .collect::<Vec<_>>(),
            bytes[..bytes.len() - 1].to_vec(),
        ] {
            assert!(canonical_request(&change, 4).is_err());
        }
        let maximum = Request::PoolSubmitBundle {
            pool_context: "ab".repeat(32),
            transactions: vec!["cd".repeat(MAX_POOL_RAW); MAX_POOL_MEMBERS],
        };
        let raw = serde_json::to_vec(&maximum).unwrap();
        assert!(raw.len() <= MAX_POOL_BODY);
        canonical_request(&raw, 4).unwrap();
        assert!(Hello::parse(&hello(4, MAX_POOL_BODY + 1).encode()).is_err());
        assert!(Hello::parse(&hello(5, MAX_READ_BODY + 1).encode()).is_err());
        for raw in [
            br#"{"op":"pool_status","enable":true}"#.as_slice(),
            br#"{"op":"pool_prune"}"#,
            br#"{"op":"pool_reset"}"#,
        ] {
            assert!(canonical_request(raw, 5).is_err());
        }
        assert!(canonical_request(&bytes, 1).is_err());
    }
    #[test]
    fn v2_magic_profile_and_signature_domains_are_rejected_exactly() {
        let new_policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let old_policy =
            super::super::public_v2::PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        assert_ne!(new_policy.id(), old_policy.id());
        let mut old = hello(2, 10).encode();
        old[..4].copy_from_slice(b"PPH2");
        assert!(Hello::parse(&old).is_err());
        let s = Settings::development(Some(1)).unwrap();
        let server = server();
        let c = server
            .cookie(&s, hello(2, 10), "127.0.0.1:1".parse().unwrap())
            .unwrap();
        let mut old_cookie = c.clone();
        old_cookie.schema = "public-resource-cookie-v2".into();
        assert!(server.validate(&old_cookie, &s, true).is_err());
        let id = c.id().unwrap();
        let nonce = 77u64;
        let signer = identity(72);
        let old_message = hash(b"public-caller-sign-v2", &[&id, &nonce.to_le_bytes()]);
        let new_message = hash(b"public-caller-sign-v3", &[&id, &nonce.to_le_bytes()]);
        let signature = signer.sign(&old_message).unwrap();
        assert!(verify_hex_strict(signer.public_key(), &new_message, &signature).is_err());
    }
    #[test]
    fn canonical_streaming_rejects_escaped_packets_and_extra_fields() {
        let request = Request::Submit {
            packet: "aa".repeat(1024),
        };
        let raw = serde_json::to_vec(&request).unwrap();
        assert_eq!(canonical_request(&raw, 1).unwrap(), request);
        assert!(canonical_request(br#"{"op":"submit","packet":"\u0061a"}"#, 1).is_err());
        assert!(canonical_request(br#"{"op":"submit","packet":"Aa"}"#, 1).is_err());
        assert!(canonical_request(br#"{"op":"head","authority":true}"#, 2).is_err());
        assert!(canonical_request(br#" {"op":"head"}"#, 2).is_err());
        assert!(canonical_request(br#"{"op":"head"}"#, 3).is_err());
    }
    #[test]
    fn hmac_sha256_matches_rfc4231_and_fixed_32_byte_oracle_vectors() {
        // RFC 4231 section 4.2. Zero-extending its 20-byte key to 32
        // bytes produces the same 64-byte HMAC key block.
        let mut key = [0; 32];
        key[..20].fill(0x0b);
        assert_eq!(
            hex::encode(hmac(&key, b"Hi There")),
            "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"
        );
        // Cross-checked with Python stdlib hmac.new(key,message,sha256).
        let key = std::array::from_fn(|i| i as u8);
        assert_eq!(
            hex::encode(hmac(&key, b"public-v2 fixed 32-byte key vector")),
            "fe60fb506037734bc465fbae6d80d241404b7ed60d34a1cde0c74334053a8e28"
        );
    }
    #[test]
    fn failed_output_closes_only_that_connection_and_later_honest_request_succeeds() {
        let directory = tempfile::tempdir().unwrap();
        let s = Settings::development(Some(super::super::now().unwrap() - 100)).unwrap();
        let node = Node::open(directory.path(), s.clone(), 2).unwrap();
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let signal = stop.clone();
        let server = server();
        let policy = server.policy;
        let key = server.identity.public_key().to_owned();
        server.fail_next_output.store(true, Ordering::Release);
        let worker = thread::spawn(move || {
            serve_public_protected_v3(
                listener,
                shared(node),
                Duration::from_secs(5),
                signal,
                server,
            )
            .unwrap()
        });
        assert!(
            call_public_protected_v3(address, &Request::Head, &s, &key, &identity(72), policy)
                .is_err()
        );
        let reply =
            call_public_protected_v3(address, &Request::Head, &s, &key, &identity(72), policy)
                .unwrap();
        assert!(reply.ok);
        assert_eq!(reply.value["height"], 0);
        stop.store(true, Ordering::Release);
        let m = worker.join().unwrap();
        assert_eq!(m.output_serialization_failures, 1);
        assert_eq!(m.completed_read, 2);
        assert_eq!(m.delivered_response_frames, 1);
        assert_eq!(m.output_reserved_bytes_after_shutdown, 0);
        assert_eq!(m.paid_body_reserved_bytes_after_shutdown, 0);
        assert_eq!(m.mutating_grants_after_shutdown, 0);
        assert_eq!(m.read_grants_after_shutdown, 0);
    }
    #[test]
    fn fixed_preface_checks_all_bounds_before_paid_body_allocation() {
        assert!(Hello::parse(&hello(1, MAX_BODY).encode()).is_ok());
        assert!(Hello::parse(&hello(1, MAX_BODY + 1).encode()).is_err());
        assert!(Hello::parse(&hello(2, MAX_READ_BODY).encode()).is_ok());
        assert!(Hello::parse(&hello(2, MAX_READ_BODY + 1).encode()).is_err());
        assert!(Hello::parse(&hello(9, 1).encode()).is_err());
        assert!(Hello::parse(&hello(1, 0).encode()).is_err());
        let mut bytes = hello(1, 1).encode();
        bytes[5] = 1;
        assert!(Hello::parse(&bytes).is_err());
        let body = serde_json::to_vec(&Request::Submit {
            packet: "00".repeat(MAX_PACKET),
        })
        .unwrap();
        assert!(body.len() <= MAX_BODY);
        let page = super::super::Page {
            schema: "pon-native-history-v1".into(),
            network: "00".repeat(32),
            parameters: "00".repeat(32),
            genesis: "00".repeat(32),
            tip: "00".repeat(32),
            after: "00".repeat(32),
            packets: vec!["00".repeat(MAX_PACKET)],
            next: "00".repeat(32),
            complete: true,
        };
        let s = Settings::development(Some(1)).unwrap();
        let server = server();
        let cookie = server
            .cookie(&s, hello(3, 1), "127.0.0.1:1".parse().unwrap())
            .unwrap();
        // Codec/wire boundary only. These synthetic zero bytes are not valid work.
        let response = response(
            &server,
            &s,
            &cookie,
            Ok(serde_json::to_value(page).unwrap()),
            &|| Ok(()),
        )
        .unwrap();
        assert!(response.len() <= MAX_RESPONSE + 4);
    }
    #[test]
    fn cookie_binds_every_authority_and_resource_field_and_restart_epoch() {
        let s = Settings::development(Some(1)).unwrap();
        let server = server();
        let cookie = server
            .cookie(&s, hello(2, 1), "127.0.0.1:1".parse().unwrap())
            .unwrap();
        server.validate(&cookie, &s, true).unwrap();
        for field in [
            "network",
            "parameters",
            "genesis",
            "server",
            "epoch",
            "connection_nonce",
            "peer_binding",
            "caller",
            "client_nonce",
            "body_digest",
            "profile",
        ] {
            let mut value = serde_json::to_value(&cookie).unwrap();
            value[field] = json!("ff".repeat(32));
            let tampered: Cookie = serde_json::from_value(value).unwrap();
            assert!(server.validate(&tampered, &s, true).is_err(), "{field}");
        }
        for field in [
            "op",
            "body_len",
            "bits",
            "lifetime_ms",
            "issued_tick_ms",
            "expires_tick_ms",
        ] {
            let mut value = serde_json::to_value(&cookie).unwrap();
            value[field] = json!(value[field].as_u64().unwrap() + 1);
            let tampered: Cookie = serde_json::from_value(value).unwrap();
            assert!(server.validate(&tampered, &s, true).is_err(), "{field}");
        }
        let restarted = PublicServer::new(identity(71), server.policy).unwrap();
        assert!(restarted.validate(&cookie, &s, true).is_err());
        assert_ne!(
            cookie.id().unwrap(),
            server
                .cookie(&s, hello(2, 1), "127.0.0.1:1".parse().unwrap())
                .unwrap()
                .id()
                .unwrap()
        );
    }
    #[test]
    fn spent_cache_never_evicts_live_tokens_when_full() {
        let mut cache = Spent::new();
        for i in 0..MAX_SPENT {
            cache
                .reserve(hash(b"test-spent", &[&(i as u64).to_le_bytes()]), 100, 0)
                .unwrap();
        }
        assert_eq!(
            cache
                .reserve(hash(b"extra", &[]), 100, 0)
                .unwrap_err()
                .to_string(),
            "PUBLIC_SPENT_CAPACITY"
        );
        let first = hash(b"test-spent", &[&0_u64.to_le_bytes()]);
        assert_eq!(
            cache.reserve(first, 100, 0).unwrap_err().to_string(),
            "PUBLIC_TICKET_REPLAY"
        );
        cache.cleanup(99);
        assert_eq!(cache.rows.len(), MAX_SPENT);
        cache.cleanup(100);
        assert!(cache.rows.is_empty());
        assert_eq!(
            cache.reserve(first, 100, 100).unwrap_err().to_string(),
            "PUBLIC_COOKIE_EXPIRED"
        );
    }
    #[test]
    fn reservations_survive_queues_and_release_on_disconnect_and_dropped_output() {
        let lanes = Arc::new(Mutex::new(0));
        let connection_lane =
            Arc::new(BufferPermit::acquire(lanes.clone(), 1, MAX_READ_GRANTS).unwrap());
        let task_lane = connection_lane.clone();
        // Task completion leaves the connection's Output-stage reservation.
        drop(task_lane);
        assert_eq!(*lanes.lock().unwrap(), 1);
        let running_task_lane = connection_lane.clone();
        // Disconnect cannot release a grant still held by native execution.
        drop(connection_lane);
        assert_eq!(*lanes.lock().unwrap(), 1);
        drop(running_task_lane);
        assert_eq!(*lanes.lock().unwrap(), 0);
        let pool = Arc::new(Mutex::new(0));
        let permit =
            BufferPermit::acquire(pool.clone(), MAX_BODY * 3, MAX_PAID_BODY_BYTES).unwrap();
        assert!(BufferPermit::acquire(pool.clone(), MAX_BODY * 3, MAX_PAID_BODY_BYTES).is_err());
        let (tx, rx) = mpsc::sync_channel(1);
        tx.send(permit).ok().unwrap();
        assert_eq!(*pool.lock().unwrap(), MAX_BODY * 3);
        // Receiver disposal releases queued bodies; no guest state is written.
        drop(rx);
        assert_eq!(*pool.lock().unwrap(), 0);
        let output = Arc::new(Mutex::new(0));
        let mut held = Vec::new();
        while let Ok(p) = BufferPermit::acquire(output.clone(), MAX_RESPONSE * 4, MAX_OUTPUT_BYTES)
        {
            held.push(p);
        }
        assert_eq!(held.len(), MAX_OUTPUT_BYTES / (MAX_RESPONSE * 4));
        assert!(BufferPermit::acquire(output.clone(), MAX_RESPONSE * 4, MAX_OUTPUT_BYTES).is_err());
        let (tx, rx) = mpsc::sync_channel(8);
        for permit in held {
            tx.send(permit).ok().unwrap();
        }
        assert!(*output.lock().unwrap() <= MAX_OUTPUT_BYTES);
        drop(rx);
        assert_eq!(*output.lock().unwrap(), 0);
    }
    fn fragmented_call(
        address: SocketAddr,
        request: &Request,
        s: &Settings,
        server_key: &str,
        delay_ms: u64,
        policy: PublicPolicy,
    ) -> Response {
        let caller = identity(72);
        let raw = serde_json::to_vec(request).unwrap();
        let hello = Hello {
            op: request_op(request).unwrap(),
            len: raw.len(),
            caller: digest(caller.public_key()).unwrap(),
            digest: hash(b"public-request-body-v3", &[&raw]),
            client_nonce: entropy().unwrap(),
        };
        let mut stream = TcpStream::connect(address).unwrap();
        stream.set_nodelay(true).unwrap();
        stream
            .set_write_timeout(Some(Duration::from_secs(5)))
            .unwrap();
        let encoded = hello.encode();
        stream.write_all(&encoded[..54]).unwrap();
        thread::sleep(Duration::from_millis(delay_ms));
        stream.write_all(&encoded[54..]).unwrap();
        let cookie: Cookie = serde_json::from_slice(
            &client_frame(&mut stream, 2048, Instant::now() + Duration::from_secs(2)).unwrap(),
        )
        .unwrap();
        assert_eq!(cookie.profile, hex::encode(policy.id()));
        assert_eq!(cookie.server, server_key);
        assert_eq!(cookie.network, hex::encode(s.network()));
        assert_eq!(cookie.body_digest, hex::encode(hello.digest));
        verify_hex_strict(
            server_key,
            &cookie.server_message().unwrap(),
            &cookie.signature,
        )
        .unwrap();
        let id = cookie.id().unwrap();
        let nonce = (0..1_048_576)
            .find(|n| winner(id, *n, policy.bits))
            .unwrap();
        let mut solution = b"PPS3".to_vec();
        solution.extend(id);
        solution.extend(nonce.to_le_bytes());
        solution.extend(
            hex::decode(
                caller
                    .sign(&hash(
                        b"public-caller-sign-v3",
                        &[&id, &nonce.to_le_bytes()],
                    ))
                    .unwrap(),
            )
            .unwrap(),
        );
        stream.write_all(&solution[..54]).unwrap();
        thread::sleep(Duration::from_millis(100));
        stream.write_all(&solution[54..]).unwrap();
        let ready: Value = serde_json::from_slice(
            &client_frame(&mut stream, 256, Instant::now() + Duration::from_secs(2)).unwrap(),
        )
        .unwrap();
        assert_eq!(ready["cookie_digest"], hex::encode(id));
        let chunks: Vec<_> = raw.chunks(raw.len().div_ceil(4)).collect();
        for (index, chunk) in chunks.iter().enumerate() {
            if index > 0 {
                thread::sleep(Duration::from_millis(delay_ms));
            }
            stream.write_all(chunk).unwrap();
        }
        let bytes = client_frame(
            &mut stream,
            MAX_RESPONSE,
            Instant::now() + Duration::from_millis(WORK_MS + OUTPUT_MS),
        )
        .unwrap();
        let reply: Response = serde_json::from_slice(&bytes).unwrap();
        assert_eq!(reply.cookie_digest, hex::encode(id));
        assert_eq!(reply.request_digest, hex::encode(hello.digest));
        verify_hex_strict(server_key, &reply.message().unwrap(), &reply.signature).unwrap();
        reply
    }
    #[test]
    fn honest_fragmented_small_frames_and_body_100_to_300_ms_need_no_retry() {
        let directory = tempfile::tempdir().unwrap();
        let clock = super::super::now().unwrap();
        let s = Settings::development(Some(clock - 100)).unwrap();
        let node = Node::open(directory.path(), s.clone(), 2).unwrap();
        let packet = node
            .make(
                s.genesis(),
                vec![],
                crate::development_public(0).unwrap(),
                clock - 90,
                4096,
            )
            .unwrap();
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let server_key = identity(71).public_key().to_owned();
        let policy = PublicPolicy::new(8, Duration::from_millis(500)).unwrap();
        let signal = stop.clone();
        let worker = thread::spawn(move || {
            serve_public_protected_v3(
                listener,
                shared(node),
                Duration::from_secs(15),
                signal,
                PublicServer::new(identity(71), policy).unwrap(),
            )
            .unwrap()
        });
        for delay in [100, 200, 300] {
            assert!(fragmented_call(address, &Request::Head, &s, &server_key, delay, policy).ok);
        }
        // Body completion is >500 ms after issue. Valid paid grant uses its own
        // 5 s body deadline rather than the already elapsed solve-cookie deadline.
        let reply = fragmented_call(
            address,
            &Request::Submit {
                packet: hex::encode(packet.encode().unwrap()),
            },
            &s,
            &server_key,
            300,
            policy,
        );
        assert!(reply.ok, "{}", reply.value);
        assert_eq!(reply.value["block"], hex::encode(packet.id().unwrap()));
        stop.store(true, Ordering::Release);
        let m = worker.join().unwrap();
        assert_eq!(m.completed_read, 3);
        assert_eq!(m.completed_submit, 1);
        assert_eq!(m.work_started, 1);
        assert_eq!(m.expired_connections, 0);
        assert_eq!(m.delivered_response_frames, 4);
        assert_eq!(m.unknown_caller_durable_rows, 0);
        assert_eq!(m.paid_body_reserved_bytes_after_shutdown, 0);
        assert_eq!(m.output_reserved_bytes_after_shutdown, 0);
        assert!(m.peak_paid_body_bytes <= MAX_PAID_BODY_BYTES);
        assert!(m.peak_output_reserved_bytes <= MAX_OUTPUT_BYTES);
    }
    #[test]
    fn slow_initial_frames_cannot_occupy_read_worker_or_renew_absolute_deadline() {
        let directory = tempfile::tempdir().unwrap();
        let s = Settings::development(Some(super::super::now().unwrap() - 100)).unwrap();
        let node = Node::open(directory.path(), s.clone(), 2).unwrap();
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let server_key = identity(71).public_key().to_owned();
        let policy = PublicPolicy::new(8, Duration::from_secs(2)).unwrap();
        let signal = stop.clone();
        let worker = thread::spawn(move || {
            serve_public_protected_v3(
                listener,
                shared(node),
                Duration::from_secs(8),
                signal,
                PublicServer::new(identity(71), policy).unwrap(),
            )
            .unwrap()
        });
        let mut slow: Vec<_> = (0..3)
            .map(|_| {
                let mut stream = TcpStream::connect(address).unwrap();
                stream.write_all(b"P").unwrap();
                stream
            })
            .collect();
        let hello = hello(2, 1).encode();
        let started = Instant::now();
        let mut honest_attempts = 0;
        for i in 1..=25 {
            thread::sleep(Duration::from_millis(100));
            for stream in &mut slow {
                let _ = stream.write_all(&hello[i..i + 1]);
            }
            if [3, 8, 15].contains(&i) {
                honest_attempts += 1;
                let reply = call_public_protected_v3(
                    address,
                    &Request::Head,
                    &s,
                    &server_key,
                    &identity(72),
                    policy,
                )
                .unwrap();
                assert!(reply.ok);
            }
        }
        assert!(started.elapsed() > Duration::from_secs(2));
        stop.store(true, Ordering::Release);
        let m = worker.join().unwrap();
        assert_eq!(honest_attempts, 3);
        assert_eq!(m.completed_read, 3);
        assert!(m.expired_connections >= 3);
        assert_eq!(m.work_started, 0);
        assert!(m.peak_connections <= MAX_CONNECTIONS);
        assert_eq!(
            m.peak_paid_body_bytes,
            serde_json::to_vec(&Request::Head).unwrap().len() * 3
        );
    }
}

#[cfg(all(test, target_os = "linux"))]
mod paid_settlement_consistency_tests {
    use super::*;

    fn server() -> PublicServer {
        PublicServer::new(
            DevelopmentIdentity::from_secret_hex(&hex::encode([71; 32])).unwrap(),
            PublicPolicy::new(8, Duration::from_secs(2)).unwrap(),
        )
        .unwrap()
    }

    #[test]
    fn paid_dispatch_known_sample_cannot_hide_failed_reservation_return() {
        let server = server();
        let metrics = Mutex::new(PublicMetrics::default());
        let permit = PaidMutationCpuPermit::acquire(&server, &metrics).unwrap();
        let measurement = MutationCpuMeasurement::for_permit(Some(&permit));
        let observer = PublicRequestObserver::new(1).unwrap();
        let connection = observer.connection().unwrap();
        let task = connection.task();
        // Actual local corruption at the reservation boundary; not a forged
        // remote proof. Keep known CPU and the already completed Native fact.
        server.mutation_cpu.lock().unwrap().in_flight = 0;
        assert!(permit
            .finish_observed(&measurement, &server, &metrics, Some(&task))
            .is_some());
        let observed = metrics.lock().unwrap();
        assert_eq!(observed.mutation_cpu_clock_failures, 1);
        assert!(observed.mutation_cpu_charged_ns > 0);
        assert!(!server.mutation_cpu_domain().accounting_available());
        drop((task, connection));
        let snapshot = observer.snapshot();
        assert!(snapshot.coverage_complete());
        let row = &snapshot.records[0];
        let phase = row
            .submit_phases
            .iter()
            .find(|phase| phase.phase == SubmitPhase::CpuSettle)
            .unwrap();
        assert!(phase.started && phase.completed);
        assert_eq!(phase.accepted, Some(false));
        let actual = row.cpu_settlement.unwrap();
        assert!(actual.owner_cpu_known && actual.scoped_worker_cpu_known);
        assert!(actual.live_paid_cpu_known && actual.residual_cpu_known);
        assert!(!actual.budget_settled);
        assert_eq!(actual.continuous_journal_persisted, None);
    }

    #[test]
    fn paid_dispatch_known_settlement_keeps_original_cpu_decomposition() {
        let server = server();
        let metrics = Mutex::new(PublicMetrics::default());
        let permit = PaidMutationCpuPermit::acquire(&server, &metrics).unwrap();
        let measurement = MutationCpuMeasurement::for_permit(Some(&permit));
        assert!(permit.finish(&measurement, &server, &metrics).is_some());
        let observed = metrics.lock().unwrap();
        assert_eq!(observed.mutation_cpu_clock_failures, 0);
        assert_eq!(observed.mutation_cpu_reservations, 1);
        assert_eq!(observed.mutation_cpu_in_flight_after_shutdown, 0);
        assert_eq!(
            observed.mutation_cpu_charged_ns,
            observed.mutation_full_work_cpu_ns + observed.mutation_dispatch_excluding_work_cpu_ns
        );
        assert_eq!(server.mutation_cpu.lock().unwrap().in_flight, 0);
        assert!(server.mutation_cpu_domain().accounting_available());
    }

    #[test]
    fn cancelled_owner_retains_actual_scoped_work_until_join_and_original_settlement() {
        for failed_worker_clock in [false, true] {
            let server = server();
            let metrics = Mutex::new(PublicMetrics::default());
            let observer = PublicRequestObserver::new(1).unwrap();
            let connection = observer.connection().unwrap();
            let task = connection.task();
            let permit = PaidMutationCpuPermit::acquire(&server, &metrics).unwrap();
            let measurement = MutationCpuMeasurement::for_permit(Some(&permit));
            measurement
                .workers
                .fail_next_finish
                .store(failed_worker_clock, Ordering::Release);
            let stop = Arc::new(AtomicBool::new(false));
            let cancelled = Arc::new(AtomicBool::new(false));
            let deadline = Instant::now() + Duration::from_millis(WORK_MS);
            permit
                .live
                .bind_public_request(deadline, stop.clone(), cancelled.clone())
                .unwrap();
            task.dispatch_started();
            let (started_tx, started_rx) = mpsc::sync_channel(1);
            let (continue_tx, continue_rx) = mpsc::sync_channel(1);
            thread::scope(|scope| {
                let workers = &measurement.workers;
                let child = scope.spawn(move || {
                    let _interval = workers.worker_started().unwrap();
                    started_tx.send(()).unwrap();
                    continue_rx.recv().unwrap();
                    // Already admitted, non-preemptive remainder after the
                    // real request cancellation. This is metering work, not a
                    // W1 proof or a native-state/confirmation success fixture.
                    let mut value = 1u64;
                    for i in 0..200_000u64 {
                        value = std::hint::black_box(value.wrapping_mul(31).wrapping_add(i));
                    }
                    std::hint::black_box(value);
                });
                workers.worker_spawn_succeeded();
                started_rx.recv().unwrap();
                cancelled.store(true, Ordering::Release);
                let error = task_alive(deadline, &stop, &cancelled).unwrap_err();
                task.dispatch_error(&error);
                connection.terminal_error("await", &error);
                drop(connection);
                let pending = observer.snapshot();
                assert!(pending.records[0].connection_closed);
                assert!(!pending.records[0].task_closed && !pending.records[0].complete);
                assert!(pending.records[0].cpu_settlement.is_none());
                continue_tx.send(()).unwrap();
                child.join().unwrap();
            });
            let children = measurement.workers.complete();
            assert_eq!(children.is_some(), !failed_worker_clock);
            if let Some(cpu) = children {
                assert!(cpu > 0);
            }
            let owner = permit.finish_observed(&measurement, &server, &metrics, Some(&task));
            task.dispatch_finished(owner, false);
            drop(task);
            let snapshot = observer.snapshot();
            assert!(snapshot.coverage_complete());
            let row = &snapshot.records[0];
            assert_eq!(row.dispatch_accepted, Some(false));
            assert_eq!(row.terminal_error_code, Some("PUBLIC_REQUEST_CANCELLED"));
            assert!(row.lifecycle.task_closed_ns >= row.lifecycle.connection_closed_ns);
            let actual = row.cpu_settlement.unwrap();
            let observed = metrics.lock().unwrap();
            assert_eq!(actual.owner_cpu_ns, owner);
            assert_eq!(actual.scoped_worker_cpu_ns, children);
            assert_eq!(actual.budget_settled, !failed_worker_clock);
            if failed_worker_clock {
                assert_eq!(actual.total_cpu_ns, None);
                assert_eq!(actual.residual_cpu_ns, None);
                assert!(observed.mutation_cpu_clock_failures > 0);
            } else {
                let total = owner.unwrap().checked_add(children.unwrap()).unwrap();
                assert_eq!(actual.total_cpu_ns, Some(total));
                assert_eq!(observed.mutation_cpu_charged_ns, total);
                assert_eq!(
                    actual.live_paid_cpu_ns.unwrap() + actual.residual_cpu_ns.unwrap(),
                    total
                );
                assert_eq!(observed.mutation_cpu_clock_failures, 0);
            }
            let encoded = serde_json::to_value(actual).unwrap();
            assert_eq!(encoded["schema"], "public-v3-cpu-settlement-observation-v2");
            assert_eq!(encoded["scoped_worker_cpu_ns"], serde_json::json!(children));
        }
    }

    #[test]
    fn paid_malformed_work_encoding_settles_without_starting_full_verification() {
        use trnm_crypto_primitives::pon_work::{CELLS, Q};

        let directory = tempfile::tempdir().unwrap();
        let clock = super::super::now().unwrap();
        let settings = Settings::development(Some(clock - 100)).unwrap();
        let node = Node::open(directory.path(), settings.clone(), 2).unwrap();
        let packet = node
            .make(
                settings.genesis(),
                vec![],
                crate::development_public(0).unwrap(),
                clock - 90,
                4096,
            )
            .unwrap();
        let owner = Mutex::new(node);
        let before = owner.lock().unwrap().read_active().unwrap();
        for (offset, expected) in [
            (0, "WORK:Version"),
            (4, "WORK:Field"),
            (4 + CELLS * 4, "WORK:Field"),
            (4 + 2 * CELLS * 4, "WORK:Field"),
        ] {
            let mut malformed = packet.clone();
            if offset == 0 {
                malformed.proof[0] ^= 1;
            } else {
                malformed.proof[offset..offset + 4].copy_from_slice(&(Q as u32).to_le_bytes());
            }
            let request = Request::Submit {
                packet: hex::encode(malformed.encode().unwrap()),
            };
            let server = server();
            let metrics = Mutex::new(PublicMetrics::default());
            // Use the actual paid dispatcher and its original settlement without
            // a socket, artificial CPU debt or replacement work verifier.
            let permit = PaidMutationCpuPermit::acquire(&server, &metrics).unwrap();
            let measurement = MutationCpuMeasurement::for_permit(Some(&permit));
            assert_eq!(server.mutation_cpu.lock().unwrap().in_flight, 1);
            let error = public_dispatch(
                &owner,
                request,
                Instant::now() + Duration::from_secs(10),
                &AtomicBool::new(false),
                &AtomicBool::new(false),
                &metrics,
                PublicDispatchObservation {
                    observation: None,
                    mutation_cpu: Some(&measurement),
                    arithmetic_facts: None,
                    w1_rejection_cache: None,
                },
            )
            .unwrap_err();
            assert_eq!(error.to_string(), expected);
            assert!(!error.requires_owner_stop());
            assert_eq!(measurement.full_work_ns.get(), None);
            assert!(!measurement.unavailable.get());
            let charged = permit.finish(&measurement, &server, &metrics).unwrap();
            let observed = metrics.lock().unwrap();
            assert_eq!(observed.work_started, 0);
            assert_eq!(observed.work_finished, 0);
            assert_eq!(observed.work_failed, 0);
            assert_eq!(observed.mutation_cpu_reservations, 1);
            assert_eq!(observed.mutation_cpu_refusals, 0);
            assert_eq!(observed.mutation_cpu_clock_failures, 0);
            assert_eq!(observed.mutation_full_work_cpu_ns, 0);
            assert_eq!(observed.mutation_dispatch_excluding_work_cpu_ns, charged);
            assert_eq!(observed.mutation_cpu_charged_ns, charged);
            assert!(charged > 0);
            drop(observed);
            assert_eq!(server.mutation_cpu.lock().unwrap().in_flight, 0);
            assert!(server.mutation_cpu_domain().accounting_available());
            assert_eq!(owner.lock().unwrap().read_active().unwrap(), before);
        }
    }
}

#[cfg(test)]
mod cpu_start_wait_tests {
    use super::*;

    fn server() -> PublicServer {
        PublicServer::new(
            DevelopmentIdentity::from_secret_hex(&hex::encode([91; 32])).unwrap(),
            PublicPolicy::new(8, Duration::from_secs(2)).unwrap(),
        )
        .unwrap()
    }

    #[test]
    fn queued_cpu_start_uses_real_refill_and_the_original_single_reservation() {
        let server = server();
        let metrics = Mutex::new(PublicMetrics::default());
        let started = {
            let mut budget = server.mutation_cpu.lock().unwrap();
            budget.credit_ns = i128::from(MUTATION_CPU_START_RESERVE_NS) - 10_000_000;
            budget.updated = Instant::now();
            budget.updated
        };
        let permit = PaidMutationCpuPermit::acquire_before(
            &server,
            &metrics,
            started + Duration::from_secs(1),
            &AtomicBool::new(false),
            &AtomicBool::new(false),
        )
        .unwrap();
        assert!(started.elapsed() >= Duration::from_millis(35));
        assert_eq!(server.mutation_cpu.lock().unwrap().in_flight, 1);
        assert_eq!(metrics.lock().unwrap().mutation_cpu_reservations, 1);
        assert_eq!(metrics.lock().unwrap().mutation_cpu_refusals, 0);
        permit.finish(&MutationCpuMeasurement::default(), &server, &metrics);
        let budget = server.mutation_cpu.lock().unwrap();
        assert_eq!(budget.in_flight, 0);
        assert!(!budget.unavailable);
        assert!(budget.credit_ns < i128::from(MUTATION_CPU_BURST_NS));
    }

    #[test]
    fn impossible_refill_retains_one_budget_refusal_without_start_or_refund() {
        let server = server();
        let metrics = Mutex::new(PublicMetrics::default());
        {
            let mut budget = server.mutation_cpu.lock().unwrap();
            budget.credit_ns = -10_000_000_000;
            budget.updated = Instant::now();
        }
        let error = PaidMutationCpuPermit::acquire_before(
            &server,
            &metrics,
            Instant::now() + Duration::from_millis(50),
            &AtomicBool::new(false),
            &AtomicBool::new(false),
        )
        .err()
        .unwrap();
        assert_eq!(error.to_string(), "PUBLIC_MUTATION_CPU_BUDGET");
        let budget = server.mutation_cpu.lock().unwrap();
        assert_eq!(budget.in_flight, 0);
        assert!(budget.credit_ns < 0);
        assert!(!budget.unavailable);
        assert_eq!(metrics.lock().unwrap().mutation_cpu_reservations, 0);
        assert_eq!(metrics.lock().unwrap().mutation_cpu_refusals, 1);
    }

    #[test]
    fn cancellation_during_refill_wait_never_returns_or_refunds_a_permit() {
        let server = server();
        let metrics = Mutex::new(PublicMetrics::default());
        {
            let mut budget = server.mutation_cpu.lock().unwrap();
            budget.credit_ns = 0;
            budget.updated = Instant::now();
        }
        let cancelled = AtomicBool::new(false);
        let stop = AtomicBool::new(false);
        let error = thread::scope(|scope| {
            scope.spawn(|| {
                thread::sleep(Duration::from_millis(15));
                cancelled.store(true, Ordering::Release);
            });
            PaidMutationCpuPermit::acquire_before(
                &server,
                &metrics,
                Instant::now() + Duration::from_secs(1),
                &stop,
                &cancelled,
            )
            .err()
            .unwrap()
        });
        assert_eq!(error.to_string(), "PUBLIC_REQUEST_CANCELLED");
        let budget = server.mutation_cpu.lock().unwrap();
        assert_eq!(budget.in_flight, 0);
        assert!(!budget.unavailable);
        assert!(budget.credit_ns < i128::from(MUTATION_CPU_START_RESERVE_NS));
        assert_eq!(metrics.lock().unwrap().mutation_cpu_reservations, 0);
    }

    #[test]
    fn unavailable_and_expired_cpu_wait_never_start_native_dispatch() {
        let server = server();
        let metrics = Mutex::new(PublicMetrics::default());
        server.mutation_cpu.lock().unwrap().unavailable = true;
        let failed = PaidMutationCpuPermit::acquire_before(
            &server,
            &metrics,
            Instant::now() + Duration::from_secs(1),
            &AtomicBool::new(false),
            &AtomicBool::new(false),
        )
        .err()
        .unwrap();
        assert_eq!(failed.to_string(), "PUBLIC_MUTATION_CPU_UNAVAILABLE");
        let deadline = Instant::now();
        let expected =
            task_alive(deadline, &AtomicBool::new(false), &AtomicBool::new(false)).unwrap_err();
        let failed = PaidMutationCpuPermit::acquire_before(
            &server,
            &metrics,
            deadline,
            &AtomicBool::new(false),
            &AtomicBool::new(false),
        )
        .err()
        .unwrap();
        assert_eq!(failed.to_string(), expected.to_string());
        assert_eq!(server.mutation_cpu.lock().unwrap().in_flight, 0);
        assert_eq!(metrics.lock().unwrap().mutation_cpu_reservations, 0);
    }

    #[test]
    fn expiry_while_waiting_does_not_close_another_actual_reservation() {
        let server = server();
        let metrics = Mutex::new(PublicMetrics::default());
        let running = PaidMutationCpuPermit::acquire(&server, &metrics).unwrap();
        {
            let mut budget = server.mutation_cpu.lock().unwrap();
            budget.credit_ns = 0; // Controlled debt, not a traffic-cost claim.
            budget.updated = Instant::now();
        }
        let error = PaidMutationCpuPermit::acquire_before(
            &server,
            &metrics,
            Instant::now() + Duration::from_millis(20),
            &AtomicBool::new(false),
            &AtomicBool::new(false),
        )
        .err()
        .unwrap();
        assert_eq!(error.to_string(), "PUBLIC_REQUEST_DEADLINE");
        assert_eq!(server.mutation_cpu.lock().unwrap().in_flight, 1);
        assert_eq!(metrics.lock().unwrap().mutation_cpu_reservations, 1);
        assert_eq!(metrics.lock().unwrap().mutation_cpu_refusals, 0);
        running.finish(&MutationCpuMeasurement::default(), &server, &metrics);
        let budget = server.mutation_cpu.lock().unwrap();
        assert_eq!(budget.in_flight, 0);
        assert!(!budget.unavailable);
    }

    #[test]
    fn shared_clock_uncertainty_during_wait_is_not_retried_until_deadline() {
        let server = server();
        let metrics = Mutex::new(PublicMetrics::default());
        {
            let mut budget = server.mutation_cpu.lock().unwrap();
            budget.credit_ns = 0;
            budget.updated = Instant::now();
        }
        let error = thread::scope(|scope| {
            scope.spawn(|| {
                thread::sleep(Duration::from_millis(15));
                server.mutation_cpu.lock().unwrap().unavailable = true;
            });
            PaidMutationCpuPermit::acquire_before(
                &server,
                &metrics,
                Instant::now() + Duration::from_secs(1),
                &AtomicBool::new(false),
                &AtomicBool::new(false),
            )
            .err()
            .unwrap()
        });
        assert_eq!(error.to_string(), "PUBLIC_MUTATION_CPU_UNAVAILABLE");
        let budget = server.mutation_cpu.lock().unwrap();
        assert!(budget.unavailable);
        assert_eq!(budget.in_flight, 0);
        assert_eq!(metrics.lock().unwrap().mutation_cpu_reservations, 0);
    }
}

impl PublicServer {
    fn listener_intake(&self) -> Result<Arc<ListenerIntake>> {
        Ok(self
            .mutation_cpu
            .lock()
            .map_err(|_| "PUBLIC_MUTATION_CPU_UNAVAILABLE")?
            .intake
            .clone())
    }
}
#[cfg(test)]
#[path = "public_v3/intake_domain_tests.rs"]
mod intake_domain_tests;

#[cfg(test)]
#[path = "public_v3/unpaid_pressure_tests.rs"]
mod unpaid_pressure_tests;

#[cfg(all(test, target_os = "linux"))]
#[path = "public_v3/caller_grant_tests.rs"]
mod caller_grant_tests;

#[cfg(test)]
mod completion_deadline_tests {
    use super::*;

    struct Fixture {
        connections: BTreeMap<u64, Connection>,
        peer: TcpStream,
        cancelled: Arc<AtomicBool>,
        intake: ListenerIntake,
        observer: PublicRequestObserver,
        task: Option<TaskObservation>,
        metrics: Arc<Mutex<PublicMetrics>>,
    }
    impl Fixture {
        fn new(deadline: Instant, total_deadline: Instant) -> Self {
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            let peer = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
            peer.set_read_timeout(Some(Duration::from_secs(5))).unwrap();
            let (socket, address) = listener.accept().unwrap();
            let intake = ListenerIntake::new();
            let observer = PublicRequestObserver::new(1).unwrap();
            let accepted = AcceptedConnection {
                socket,
                intake_lease: None,
                connection_permit: Some(
                    BufferPermit::acquire(intake.connections.clone(), 1, MAX_CONNECTIONS).unwrap(),
                ),
                observation: observer.connection(),
            };
            let mut id = 0;
            let mut conn = accepted.into_connection(address, &mut id, &intake).unwrap();
            conn.deadline = deadline;
            conn.total_deadline = total_deadline;
            conn.stage = Stage::Await;
            conn.intake_lease.as_ref().unwrap().protect().unwrap();
            conn.lane_permit = Some(Arc::new(PaidLanePermit {
                _global: BufferPermit::acquire(
                    intake.mutating_grants.clone(),
                    1,
                    MAX_MUTATING_GRANTS,
                )
                .unwrap(),
                _caller: None,
            }));
            let record = conn.observation.as_ref().unwrap();
            record.request(1, [0x55; 32]);
            let task = record.task();
            // A preexisting dispatch observation is a fixture, not W1 execution.
            // Transport refusal must preserve its native outcome and CPU value.
            task.dispatch_started();
            task.dispatch_finished(Some(123), true);
            let cancelled = conn.cancelled.clone();
            Self {
                connections: BTreeMap::from([(id, conn)]),
                peer,
                cancelled,
                intake,
                observer,
                task: Some(task),
                metrics: Arc::new(Mutex::new(PublicMetrics::default())),
            }
        }
        fn finished(&mut self, bytes: Result<Vec<u8>>) -> Finished {
            Finished {
                id: 1,
                bytes,
                permit: Some(
                    BufferPermit::acquire(self.intake.output_pool.clone(), 128, MAX_OUTPUT_BYTES)
                        .unwrap(),
                ),
                _observation: Some(self.task.take().unwrap()),
            }
        }
        fn assert_released(&mut self) {
            assert!(self.connections.is_empty());
            assert!(self.cancelled.load(Ordering::Acquire));
            assert_eq!(*self.intake.connections.lock().unwrap(), 0);
            assert_eq!(*self.intake.body_pool.lock().unwrap(), 0);
            assert_eq!(*self.intake.mutating_grants.lock().unwrap(), 0);
            assert_eq!(*self.intake.output_pool.lock().unwrap(), 0);
            assert_eq!(self.peer.read(&mut [0u8; 1]).unwrap(), 0);
            let snapshot = self.observer.snapshot();
            assert!(snapshot.coverage_complete());
            assert_eq!(snapshot.accepted_connections_seen, 1);
            let row = &snapshot.records[0];
            assert_eq!(row.dispatch_accepted, Some(true));
            assert_eq!(row.dispatch_thread_cpu_ns, Some(123));
            assert!(!row.response_frame_complete);
            let m = self.metrics.lock().unwrap();
            assert_eq!(m.executor_refusals, 0);
            assert_eq!(m.work_failed, 0);
            assert_eq!(m.mutation_cpu_charged_ns, 0);
        }
    }

    #[test]
    fn unreserved_completion_bytes_close_without_output_or_native_outcome_rewrite() {
        let now = Instant::now();
        let mut f = Fixture::new(now + Duration::from_secs(10), now + Duration::from_secs(30));
        let mut done = f.finished(Ok(vec![1, 2, 3]));
        // Model a worker regression after successful native dispatch: bytes
        // exist, but their original output owner no longer holds a permit.
        // The final owner must close locally, not deliver unreserved output.
        drop(done.permit.take());
        assert_eq!(*f.intake.output_pool.lock().unwrap(), 0);
        apply_finished_connection(
            &mut f.connections,
            done,
            &f.metrics,
            now,
            now + Duration::from_secs(60),
            &AtomicBool::new(false),
        )
        .unwrap();
        f.assert_released();
        let m = f.metrics.lock().unwrap();
        assert_eq!(m.output_admission_refusals, 1);
        assert_eq!(m.output_serialization_failures, 0);
        assert_eq!(m.delivered_response_frames, 0);
        assert_eq!(m.expired_connections, 0);
        assert_eq!(m.abandoned_tasks, 0);
        assert_eq!(m.retained_phase_errors.get("output_admission"), Some(&1));
        assert!(!m.retained_phase_errors.contains_key("output"));
        let snapshot = f.observer.snapshot();
        let row = &snapshot.records[0];
        assert_eq!(row.terminal_phase, Some("output_admission"));
        assert_eq!(row.terminal_error_code, Some("PUBLIC_BUFFER_CAPACITY"));
        let diagnostic = serde_json::to_value(row.error_diagnostics.terminal).unwrap();
        assert_eq!(diagnostic["kind"], "capacity");
    }

    #[test]
    fn completion_at_or_after_work_deadline_cannot_start_output_or_rewrite_native_outcome() {
        let deadline = Instant::now();
        for (late_ns, failed_encoding) in [(0, false), (1, false), (0, true)] {
            let mut f = Fixture::new(deadline, deadline + Duration::from_secs(30));
            let done = f.finished(if failed_encoding {
                Err("PUBLIC_OUTPUT_LIMIT".into())
            } else {
                Ok(vec![1, 2, 3])
            });
            apply_finished_connection(
                &mut f.connections,
                done,
                &f.metrics,
                deadline + Duration::from_nanos(late_ns),
                deadline + Duration::from_secs(60),
                &AtomicBool::new(false),
            )
            .unwrap();
            f.assert_released();
            let m = f.metrics.lock().unwrap();
            assert_eq!(m.expired_connections, 1);
            assert_eq!(m.expired_phase_counts.get("work"), Some(&1));
            assert_eq!(m.abandoned_tasks, 1);
            assert_eq!(m.output_serialization_failures, u64::from(failed_encoding));
            assert_eq!(
                m.retained_phase_errors.get("output").copied().unwrap_or(0),
                u64::from(failed_encoding)
            );
            let snapshot = f.observer.snapshot();
            let row = &snapshot.records[0];
            assert_eq!(row.terminal_phase, Some("work"));
            assert_eq!(row.terminal_error_code, Some("PUBLIC_REQUEST_DEADLINE"));
            let diagnostic = serde_json::to_value(row.error_diagnostics.terminal).unwrap();
            assert_eq!(diagnostic["kind"], "cancelled");
        }
    }

    #[test]
    fn completion_gate_enforces_original_total_service_stop_and_cancel_before_encoding_error() {
        let now = Instant::now();
        for (total_secs, service_secs, stopped, cancelled, phase, code, expired) in [
            (0, 20, false, false, "work", "PUBLIC_REQUEST_DEADLINE", true),
            (30, 0, false, false, "work", "PUBLIC_REQUEST_DEADLINE", true),
            (
                30,
                20,
                true,
                false,
                "shutdown",
                "PUBLIC_REQUEST_CANCELLED",
                false,
            ),
            (
                30,
                20,
                false,
                true,
                "work",
                "PUBLIC_REQUEST_CANCELLED",
                false,
            ),
        ] {
            let mut f = Fixture::new(
                now + Duration::from_secs(10),
                now + Duration::from_secs(total_secs),
            );
            f.cancelled.store(cancelled, Ordering::Release);
            let done = f.finished(Err("PUBLIC_OUTPUT_LIMIT".into()));
            apply_finished_connection(
                &mut f.connections,
                done,
                &f.metrics,
                now,
                now + Duration::from_secs(service_secs),
                &AtomicBool::new(stopped),
            )
            .unwrap();
            f.assert_released();
            let m = f.metrics.lock().unwrap();
            assert_eq!(m.expired_connections, u64::from(expired));
            assert_eq!(m.abandoned_tasks, 1);
            assert_eq!(m.output_serialization_failures, 1);
            assert_eq!(m.retained_phase_errors.get("output"), Some(&1));
            if !expired {
                assert_eq!(m.retained_phase_errors.get(phase), Some(&1));
            }
            let snapshot = f.observer.snapshot();
            let row = &snapshot.records[0];
            assert_eq!(row.terminal_phase, Some(phase));
            assert_eq!(row.terminal_error_code, Some(code));
            let diagnostic = serde_json::to_value(row.error_diagnostics.terminal).unwrap();
            assert_eq!(diagnostic["kind"], "cancelled");
        }
    }

    #[test]
    fn timely_completion_transfers_output_under_original_total_and_service_caps() {
        let now = Instant::now();
        for (total_secs, service_secs) in [(30, 20), (1, 20), (30, 2)] {
            let total = now + Duration::from_secs(total_secs);
            let end = now + Duration::from_secs(service_secs);
            let mut f = Fixture::new(now + Duration::from_secs(10), total);
            let done = f.finished(Ok(vec![1, 2, 3]));
            apply_finished_connection(
                &mut f.connections,
                done,
                &f.metrics,
                now,
                end,
                &AtomicBool::new(false),
            )
            .unwrap();
            let conn = &f.connections[&1];
            assert_eq!(conn.total_deadline, total);
            assert_eq!(
                conn.deadline,
                total.min(end).min(now + Duration::from_millis(OUTPUT_MS))
            );
            assert!(matches!(&conn.stage,
                Stage::Output { bytes, cursor: 0, .. } if bytes == &[1, 2, 3]));
            assert!(!f.cancelled.load(Ordering::Acquire));
            assert_eq!(*f.intake.output_pool.lock().unwrap(), 128);
            let live = f.observer.snapshot();
            assert!(live.records[0].task_closed);
            assert!(!live.records[0].connection_closed && !live.records[0].complete);
            assert_eq!(f.metrics.lock().unwrap().expired_connections, 0);
            assert_eq!(f.metrics.lock().unwrap().abandoned_tasks, 0);
            f.connections.clear();
            f.assert_released();
        }
    }

    #[test]
    fn rejected_completion_releases_output_before_connection_slot_and_close_observation() {
        let now = Instant::now();
        let mut f = Fixture::new(now, now + Duration::from_secs(30));
        let done = f.finished(Ok(vec![1, 2, 3]));
        let mut connections = std::mem::take(&mut f.connections);
        let metrics = f.metrics.clone();
        let slots = f.intake.connections.clone();
        let held = slots.lock().unwrap();
        let worker = thread::spawn(move || {
            let result = apply_finished_connection(
                &mut connections,
                done,
                &metrics,
                now,
                now + Duration::from_secs(60),
                &AtomicBool::new(false),
            );
            (connections, result)
        });
        // Real peer EOF proves Connection destruction reached its socket. Its
        // original slot is still blocked, so the Finished output must already
        // have died while the connection-close observer must remain open.
        let eof = f.peer.read(&mut [0u8; 1]);
        let output_reserved = *f.intake.output_pool.lock().unwrap();
        let before_slot_release = f.observer.snapshot();
        let slot_reserved = *held;
        drop(held);
        let (connections, result) = worker.join().unwrap();
        f.connections = connections;
        result.unwrap();
        assert!(matches!(eof, Ok(0)), "{eof:?}");
        assert_eq!(slot_reserved, 1);
        assert_eq!(output_reserved, 0);
        let row = &before_slot_release.records[0];
        assert!(row.task_closed);
        assert!(!row.connection_closed && !row.complete);
        assert_eq!(row.dispatch_accepted, Some(true));
        f.assert_released();
    }

    #[test]
    fn completion_gate_keeps_live_serialization_and_orphan_outcomes_distinct() {
        let now = Instant::now();
        let mut live = Fixture::new(now + Duration::from_secs(10), now + Duration::from_secs(30));
        let done = live.finished(Err("PUBLIC_OUTPUT_LIMIT".into()));
        apply_finished_connection(
            &mut live.connections,
            done,
            &live.metrics,
            now,
            now + Duration::from_secs(60),
            &AtomicBool::new(false),
        )
        .unwrap();
        live.assert_released();
        {
            let m = live.metrics.lock().unwrap();
            assert_eq!(m.output_serialization_failures, 1);
            assert_eq!(m.expired_connections, 0);
            assert_eq!(m.abandoned_tasks, 0);
            assert_eq!(m.retained_phase_errors.get("output"), Some(&1));
        }
        assert_eq!(
            live.observer.snapshot().records[0].terminal_phase,
            Some("serialization")
        );

        let mut orphan = Fixture::new(now, now + Duration::from_secs(30));
        let done = orphan.finished(Ok(vec![1, 2, 3]));
        orphan.connections[&1]
            .observation
            .as_ref()
            .unwrap()
            .terminal_error("work", &"PUBLIC_REQUEST_CANCELLED".into());
        orphan.connections.clear();
        assert_eq!(*orphan.intake.output_pool.lock().unwrap(), 128);
        assert!(!orphan.observer.snapshot().records[0].complete);
        apply_finished_connection(
            &mut orphan.connections,
            done,
            &orphan.metrics,
            now,
            now + Duration::from_secs(60),
            &AtomicBool::new(false),
        )
        .unwrap();
        orphan.assert_released();
        let m = orphan.metrics.lock().unwrap();
        assert_eq!(m.expired_connections, 0);
        assert_eq!(m.abandoned_tasks, 0);
        assert_eq!(m.output_serialization_failures, 0);
        assert_eq!(
            orphan.observer.snapshot().records[0].terminal_error_code,
            Some("PUBLIC_REQUEST_CANCELLED")
        );
    }

    #[test]
    fn late_completion_cannot_revive_work_deadline_or_lose_native_outcome() {
        let deadline = Instant::now();
        for (now, bytes) in [
            (deadline, Ok(vec![1, 2, 3])),
            (deadline + Duration::from_nanos(1), Ok(vec![1, 2, 3])),
            (deadline, Err("PUBLIC_OUTPUT_LIMIT".into())),
        ] {
            let mut fixture = Fixture::new(deadline, deadline + Duration::from_secs(30));
            let serialization_failed = bytes.is_err();
            let done = fixture.finished(bytes);
            apply_finished_connection(
                &mut fixture.connections,
                done,
                &fixture.metrics,
                now,
                deadline + Duration::from_secs(60),
                &AtomicBool::new(false),
            )
            .unwrap();
            assert!(fixture.connections.is_empty());
            fixture.assert_released();
            let metrics = fixture.metrics.lock().unwrap();
            assert_eq!(metrics.expired_connections, 1);
            assert_eq!(metrics.expired_phase_counts.get("work"), Some(&1));
            assert_eq!(
                metrics.output_serialization_failures,
                u64::from(serialization_failed)
            );
            assert_eq!(
                metrics
                    .retained_phase_errors
                    .get("output")
                    .copied()
                    .unwrap_or(0),
                u64::from(serialization_failed)
            );
            assert_eq!(metrics.executor_refusals, 0);
            let snapshot = fixture.observer.snapshot();
            assert!(snapshot.coverage_complete());
            let record = &snapshot.records[0];
            assert_eq!(record.dispatch_accepted, Some(true));
            assert_eq!(record.dispatch_thread_cpu_ns, Some(123));
            // The transport deadline stays primary even if output encoding also
            // failed. Its real failure event is retained in the output counters;
            // neither event replaces the already-observed native outcome.
            assert_eq!(record.terminal_phase, Some("work"));
            assert_eq!(record.terminal_error_code, Some("PUBLIC_REQUEST_DEADLINE"));
            let diagnostic = serde_json::to_value(record.error_diagnostics.terminal).unwrap();
            assert_eq!(diagnostic["kind"], "cancelled");
            assert!(!record.response_frame_complete);
        }
    }

    #[test]
    fn timely_completion_keeps_output_bytes_and_original_total_deadline() {
        let deadline = Instant::now() + Duration::from_secs(10);
        for total_deadline in [
            deadline + Duration::from_secs(1),
            deadline + Duration::from_secs(30),
        ] {
            let now = deadline - Duration::from_nanos(1);
            let mut fixture = Fixture::new(deadline, total_deadline);
            let done = fixture.finished(Ok(vec![1, 2, 3]));
            apply_finished_connection(
                &mut fixture.connections,
                done,
                &fixture.metrics,
                now,
                deadline + Duration::from_secs(60),
                &AtomicBool::new(false),
            )
            .unwrap();
            let connection = &fixture.connections[&1];
            assert_eq!(
                connection.deadline,
                total_deadline.min(now + Duration::from_millis(OUTPUT_MS))
            );
            assert_eq!(connection.total_deadline, total_deadline);
            assert!(matches!(&connection.stage,
                Stage::Output { bytes, cursor: 0, .. } if bytes == &[1, 2, 3]));
            assert!(!fixture.cancelled.load(Ordering::Acquire));
            assert_eq!(*fixture.intake.connections.lock().unwrap(), 1);
            assert_eq!(*fixture.intake.output_pool.lock().unwrap(), 128);
            assert_eq!(fixture.metrics.lock().unwrap().expired_connections, 0);
            fixture.connections.clear();
            fixture.assert_released();
        }
    }

    #[test]
    fn queued_completion_expiry_keeps_worker_reservations_until_actual_release() {
        let now = Instant::now();
        let mut fixture = Fixture::new(now, now + Duration::from_secs(30));
        let mut done = fixture.finished(Ok(vec![1, 2, 3]));
        // Exercise a separate, still-live owner of real request reservations.
        // Production workers normally destroy Task before sending Finished; a
        // completion gate must nevertheless never release another owner's grant
        // or mark that owner's task observation closed while it still holds data.
        struct WorkerResources {
            _raw_body: Vec<u8>,
            _body: BufferPermit,
            _lane: Arc<PaidLanePermit>,
            _observation: Option<TaskObservation>,
        }
        let resources = WorkerResources {
            _raw_body: vec![0; 64],
            _body: BufferPermit::acquire(fixture.intake.body_pool.clone(), 64, MAX_PAID_BODY_BYTES)
                .unwrap(),
            _lane: fixture.connections[&1]
                .lane_permit
                .as_ref()
                .unwrap()
                .clone(),
            _observation: done._observation.take(),
        };
        let (finished_tx, finished_rx) = mpsc::sync_channel(8);
        let (sent_tx, sent_rx) = mpsc::channel();
        let (release_tx, release_rx) = mpsc::channel();
        thread::scope(|scope| {
            let release_worker = release_tx;
            let worker = scope.spawn(move || {
                finished_tx.send(done).unwrap();
                sent_tx.send(()).unwrap();
                // Sender drop also releases this test worker on assertion panic.
                let _ = release_rx.recv();
                // Actual bytes, then body/lane reservations, then task observer.
                drop(resources);
            });
            sent_rx.recv_timeout(Duration::from_secs(5)).unwrap();
            let done = finished_rx.try_recv().unwrap();
            apply_finished_connection(
                &mut fixture.connections,
                done,
                &fixture.metrics,
                now,
                now + Duration::from_secs(60),
                &AtomicBool::new(false),
            )
            .unwrap();
            assert!(fixture.connections.is_empty());
            assert!(fixture.cancelled.load(Ordering::Acquire));
            assert_eq!(*fixture.intake.connections.lock().unwrap(), 0);
            assert_eq!(*fixture.intake.output_pool.lock().unwrap(), 0);
            assert_eq!(*fixture.intake.body_pool.lock().unwrap(), 64);
            assert_eq!(*fixture.intake.mutating_grants.lock().unwrap(), 1);
            assert_eq!(fixture.peer.read(&mut [0u8; 1]).unwrap(), 0);
            let pending = fixture.observer.snapshot();
            let record = &pending.records[0];
            assert!(record.connection_closed);
            assert!(!record.task_closed && !record.complete);
            assert_eq!(record.dispatch_accepted, Some(true));
            assert_eq!(record.dispatch_thread_cpu_ns, Some(123));
            release_worker.send(()).unwrap();
            worker.join().unwrap();
        });
        fixture.assert_released();
        assert_eq!(fixture.metrics.lock().unwrap().expired_connections, 1);
    }

    #[test]
    fn completion_for_closed_connection_releases_only_its_output_reservation() {
        let now = Instant::now();
        let mut fixture = Fixture::new(now, now + Duration::from_secs(30));
        let done = fixture.finished(Ok(vec![1, 2, 3]));
        fixture.connections.clear();
        assert_eq!(*fixture.intake.output_pool.lock().unwrap(), 128);
        assert!(!fixture.observer.snapshot().records[0].complete);
        apply_finished_connection(
            &mut fixture.connections,
            done,
            &fixture.metrics,
            now,
            now + Duration::from_secs(60),
            &AtomicBool::new(false),
        )
        .unwrap();
        fixture.assert_released();
        let metrics = fixture.metrics.lock().unwrap();
        assert_eq!(metrics.expired_connections, 0);
        assert_eq!(metrics.abandoned_tasks, 0);
        assert_eq!(metrics.output_serialization_failures, 0);
    }
}
