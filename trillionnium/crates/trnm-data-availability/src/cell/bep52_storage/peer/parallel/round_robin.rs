//! Explicit scheduling of the same bounded nonblocking data steps.
//! All arrays are per-round metadata; original buffers and publication remain
//! owned by the existing fetch loop.

use super::*;

/// Select the order of the existing steps without changing their quantum.
/// Legacy entry points keep their original per-peer burst path.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellBep52StorageServiceScheduleV1 {
    PerPeerBurst(CellBep52StorageServiceQuantumV1),
    RoundRobin(CellBep52StorageServiceQuantumV1),
}

impl CellBep52StorageServiceScheduleV1 {
    pub fn quantum(self) -> CellBep52StorageServiceQuantumV1 {
        match self {
            Self::PerPeerBurst(quantum) | Self::RoundRobin(quantum) => quantum,
        }
    }
}

/// Inclusive nanosecond bounds; the last slot is above all bounds. These
/// bounded coarse histograms do not identify exact p95/p99 values.
pub const CELL_BEP52_READY_LATENCY_BOUNDS_NS_V1: [u64; 7] = [
    1_000,
    10_000,
    100_000,
    1_000_000,
    10_000_000,
    100_000_000,
    1_000_000_000,
];

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellBep52StorageReadyLatencyV1 {
    pub samples: Option<u64>,
    pub total_ns: Option<u64>,
    pub maximum_ns: Option<u64>,
    pub buckets: [Option<u64>; 8],
}

impl CellBep52StorageReadyLatencyV1 {
    fn new() -> Self {
        Self {
            samples: Some(0),
            total_ns: Some(0),
            maximum_ns: Some(0),
            buckets: [Some(0); 8],
        }
    }

    fn record(&mut self, elapsed: Duration) {
        self.samples = self.samples.and_then(|v| v.checked_add(1));
        let ns = u64::try_from(elapsed.as_nanos()).ok();
        self.total_ns = self.total_ns.zip(ns).and_then(|(v, n)| v.checked_add(n));
        self.maximum_ns = self.maximum_ns.zip(ns).map(|(v, n)| v.max(n));
        if let Some(ns) = ns {
            let bucket = CELL_BEP52_READY_LATENCY_BOUNDS_NS_V1
                .iter()
                .position(|bound| ns <= *bound)
                .unwrap_or(7);
            self.buckets[bucket] = self.buckets[bucket].and_then(|v| v.checked_add(1));
        } else {
            self.buckets = [None; 8];
        }
    }

    pub fn complete(&self) -> bool {
        self.samples.is_some()
            && self.total_ns.is_some()
            && self.maximum_ns.is_some()
            && self.buckets.iter().all(Option::is_some)
    }
}

/// Identical bounded observation for both new scheduled choices. Legacy
/// quantum APIs take no new timestamps. Overflow is sticky incomplete.
/// Store-return includes the whole store call, not exclusive commit or fsync.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellBep52StorageScheduleReportV1 {
    pub schedule: CellBep52StorageServiceScheduleV1,
    pub outer_rounds: Option<u64>,
    pub rounds_without_network_progress: Option<u64>,
    pub round_robin_sweeps: Option<u64>,
    pub round_robin_sweeps_without_network_progress: Option<u64>,
    pub largest_round_step_calls: usize,
    pub largest_round_step_calls_without_network_progress: usize,
    pub ready_to_store_start: CellBep52StorageReadyLatencyV1,
    pub ready_to_store_return: CellBep52StorageReadyLatencyV1,
}

impl CellBep52StorageScheduleReportV1 {
    pub(super) fn new(schedule: CellBep52StorageServiceScheduleV1) -> Self {
        Self {
            schedule,
            outer_rounds: Some(0),
            rounds_without_network_progress: Some(0),
            round_robin_sweeps: Some(0),
            round_robin_sweeps_without_network_progress: Some(0),
            largest_round_step_calls: 0,
            largest_round_step_calls_without_network_progress: 0,
            ready_to_store_start: CellBep52StorageReadyLatencyV1::new(),
            ready_to_store_return: CellBep52StorageReadyLatencyV1::new(),
        }
    }

    pub(super) fn record_round(&mut self, calls: usize, network_progress: bool) {
        self.outer_rounds = self.outer_rounds.and_then(|v| v.checked_add(1));
        self.largest_round_step_calls = self.largest_round_step_calls.max(calls);
        if !network_progress {
            self.largest_round_step_calls_without_network_progress = self
                .largest_round_step_calls_without_network_progress
                .max(calls);
            self.rounds_without_network_progress = self
                .rounds_without_network_progress
                .and_then(|v| v.checked_add(1));
        }
    }

    fn record_sweep(&mut self, network_progress: bool) {
        self.round_robin_sweeps = self.round_robin_sweeps.and_then(|v| v.checked_add(1));
        if !network_progress {
            self.round_robin_sweeps_without_network_progress = self
                .round_robin_sweeps_without_network_progress
                .and_then(|v| v.checked_add(1));
        }
    }

    pub(super) fn record_ready(&mut self, ready: Instant, start: Instant, end: Instant) {
        self.ready_to_store_start
            .record(start.duration_since(ready));
        self.ready_to_store_return.record(end.duration_since(ready));
    }

    pub fn complete(&self) -> bool {
        self.outer_rounds.is_some()
            && self.rounds_without_network_progress.is_some()
            && self.round_robin_sweeps.is_some()
            && self.round_robin_sweeps_without_network_progress.is_some()
            && self.ready_to_store_start.complete()
            && self.ready_to_store_return.complete()
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellBep52StorageReadyScheduledFetchReportV1 {
    pub ready_quantum: CellBep52StorageReadyQuantumFetchReportV1,
    pub scheduling: CellBep52StorageScheduleReportV1,
}

pub(super) struct Round<'a> {
    pub binding: &'a CellBep52StorageBindingV2,
    pub content: Option<&'a PinnedCellVersionContentV2<'a>>,
    pub missing: &'a BTreeSet<CellDigestV1>,
    pub assigned: &'a mut BTreeSet<CellDigestV1>,
    pub policy: CellBep52StorageParallelismV1,
    pub session: &'a mut CellBep52PeerSessionV1,
    pub service: &'a mut CellBep52StorageServiceReportV1,
    pub scheduling: &'a mut CellBep52StorageScheduleReportV1,
    pub peak_staged_payload_bytes: &'a mut usize,
    pub ready: &'a mut [Option<CellDigestV1>; MAX_CELL_BEP52_PARALLEL_PEERS_V1],
    pub ready_at: &'a mut [Option<Instant>; MAX_CELL_BEP52_PARALLEL_PEERS_V1],
}

pub(super) struct Outcome {
    pub progress: bool,
    pub network_progress: bool,
    pub step_calls: usize,
}

impl Round<'_> {
    pub(super) fn run<const STEPS: usize>(
        &mut self,
        active: &mut Vec<ActivePeer>,
    ) -> CellResultV1<Outcome> {
        let mut failed = [false; MAX_CELL_BEP52_PARALLEL_PEERS_V1];
        let mut calls = [0; MAX_CELL_BEP52_PARALLEL_PEERS_V1];
        let mut outcome = Outcome {
            progress: false,
            network_progress: false,
            step_calls: 0,
        };
        for _ in 0..STEPS {
            // The original absolute owner deadline, never a renewed interval.
            self.session.check(self.session.deadline())?;
            let mut sweep_progress = false;
            let mut attempted = false;
            for position in 0..active.len() {
                if failed[position] || self.ready[position].is_some() {
                    continue;
                }
                // Only the first visit may assign; later visits neither allocate
                // nor need another scan of the already bounded staging set.
                let already_staged: usize = if calls[position] == 0 {
                    active
                        .iter()
                        .filter_map(|peer| peer.chunk.as_ref())
                        .map(|chunk| chunk.bytes.len())
                        .sum()
                } else {
                    0
                };
                let result = (|| {
                    // Exactly one assignment opportunity in this outer round.
                    // Completion cannot acquire a second buffer before store.
                    if calls[position] == 0
                        && assign_rarest_chunk(
                            active,
                            position,
                            &failed,
                            self.binding,
                            self.missing,
                            self.assigned,
                            self.session,
                        )?
                    {
                        outcome.progress = true;
                        let staged =
                            already_staged + active[position].chunk.as_ref().unwrap().bytes.len();
                        require(
                            staged <= self.policy.maximum_staged_payload_bytes(),
                            "BEP52 parallel staging reservation",
                        )?;
                        *self.peak_staged_payload_bytes =
                            (*self.peak_staged_payload_bytes).max(staged);
                    }
                    let peer = &mut active[position];
                    calls[position] += 1;
                    outcome.step_calls += 1;
                    attempted = true;
                    self.service.record_step(calls[position]);
                    let made_progress = peer.step(self.policy.window, self.session)?;
                    outcome.progress |= made_progress;
                    outcome.network_progress |= made_progress;
                    sweep_progress |= made_progress;
                    if peer.chunk.as_ref().is_some_and(ChunkStaging::complete) {
                        let chunk = peer.chunk.as_ref().unwrap();
                        normal_phase_measure!(
                            ReceiverChunkCheck,
                            verify_pinned_storage_chunk(
                                self.binding,
                                self.content,
                                chunk.index as usize,
                                &chunk.bytes,
                                self.session.deadline()
                            )
                        )?;
                        self.session.check(self.session.deadline())?;
                        self.ready[position] = Some(chunk.digest);
                        self.ready_at[position] = Some(Instant::now());
                    }
                    Ok(())
                })();
                if let Err(error) = result {
                    let peer = &active[position];
                    self.session.record_peer_refusal(peer.address, &error);
                    if let Some(chunk) = &peer.chunk {
                        self.assigned.remove(&chunk.digest);
                    }
                    failed[position] = true;
                }
            }
            if attempted {
                self.scheduling.record_sweep(sweep_progress);
            }
            // No network progress in a complete sweep ends the inner loop.
            // No sleep, polling wait, setup, batch-fill wait or new admission.
            if !sweep_progress {
                break;
            }
        }
        // Stable slots survive the whole round. Removing a peer cannot change
        // another peer's calls, completion or timestamp slot. Publication uses
        // digest tags rather than these former vector indices.
        for position in (0..active.len()).rev() {
            if failed[position] {
                active.remove(position);
            }
        }
        Ok(outcome)
    }
}
