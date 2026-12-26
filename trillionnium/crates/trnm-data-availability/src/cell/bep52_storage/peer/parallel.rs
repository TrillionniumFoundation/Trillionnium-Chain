//! Explicit bounded parallel data phase for independently pinned BEP52 chunks.
//! Unix connect/handshake/metadata and data cursors share the original owner.
//! Other platforms retain bounded serial setup and nonblocking data cursors.

use std::collections::VecDeque;

use super::*;
use crate::cell::bep52_peer::{IncomingFrame, OutgoingFrame};

#[cfg(unix)]
mod members;
mod round_robin;
#[cfg(unix)]
pub(in crate::cell) use members::{
    fetch_storage_members_scheduled, MemberScheduleLimits, ScheduledMemberInput,
};
#[cfg(unix)]
mod setup;
mod staging;
pub use round_robin::{
    CellBep52StorageReadyLatencyV1, CellBep52StorageReadyScheduledFetchReportV1,
    CellBep52StorageScheduleReportV1, CellBep52StorageServiceScheduleV1,
    CELL_BEP52_READY_LATENCY_BOUNDS_NS_V1,
};
#[cfg(unix)]
mod idle_wait;
#[cfg(unix)]
pub use idle_wait::{
    CellBep52StorageWaitKindV1, CellBep52StorageWaitReportV1, CellBep52StorageWaitV1,
    CELL_BEP52_IDLE_WAIT_COUNT_NAMES_V1,
};
#[cfg(test)]
mod timing_tests;
use staging::ChunkStaging;

pub const MAX_CELL_BEP52_PARALLEL_PEERS_V1: usize = 8;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellBep52StorageParallelismV1 {
    maximum_peers: usize,
    window: CellBep52StorageRequestWindowV1,
}

impl CellBep52StorageParallelismV1 {
    pub fn new(
        maximum_peers: usize,
        window: CellBep52StorageRequestWindowV1,
    ) -> CellResultV1<Self> {
        require(
            (1..=MAX_CELL_BEP52_PARALLEL_PEERS_V1).contains(&maximum_peers),
            "BEP52 parallel peer bound",
        )?;
        Ok(Self {
            maximum_peers,
            window,
        })
    }

    pub fn maximum_staged_payload_bytes(self) -> usize {
        self.maximum_peers * crate::cell::MAX_CHUNK_BYTES as usize
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellBep52StorageParallelFetchReportV1 {
    pub fetch: CellBep52StorageFetchReportV2,
    pub peak_active_peers: usize,
    /// Original private chunk buffers only, excluding socket/frame/metadata
    /// buffers and SQLite's own cache. This is not process RSS measurement.
    pub peak_staged_payload_bytes: usize,
}

/// Successful ready-set publications, separately named from the per-chunk API.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellBep52StorageReadyBatchFetchReportV1 {
    pub parallel: CellBep52StorageParallelFetchReportV1,
    pub successful_publication_batches: u64,
    pub published_chunks: u64,
    pub largest_publication_batch: usize,
}

/// A fixed maximum number of existing nonblocking data-step calls per peer
/// in one poll round. This is not a frame, request-window or wall-time bound.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellBep52StorageServiceQuantumV1 {
    SingleStep,
    UpTo64Steps,
}

impl CellBep52StorageServiceQuantumV1 {
    pub fn maximum(self) -> usize {
        match self {
            Self::SingleStep => 1,
            Self::UpTo64Steps => 64,
        }
    }
}

/// Data-phase ActivePeer step attempts only. Setup and control-window work are
/// outside this scope. Overflow is sticky None, never a valid zero or refund.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellBep52StorageServiceReportV1 {
    pub maximum_steps_per_peer_round: usize,
    pub step_calls: Option<u64>,
    pub peer_service_rounds: Option<u64>,
    pub largest_peer_service_calls: usize,
}

impl CellBep52StorageServiceReportV1 {
    fn new(maximum_steps_per_peer_round: usize) -> Self {
        Self {
            maximum_steps_per_peer_round,
            step_calls: Some(0),
            peer_service_rounds: Some(0),
            largest_peer_service_calls: 0,
        }
    }

    fn record_step(&mut self, call_in_round: usize) {
        if call_in_round == 1 {
            self.peer_service_rounds = self.peer_service_rounds.and_then(|v| v.checked_add(1));
        }
        self.step_calls = self.step_calls.and_then(|v| v.checked_add(1));
        self.largest_peer_service_calls = self.largest_peer_service_calls.max(call_in_round);
    }

    pub fn complete(&self) -> bool {
        self.step_calls.is_some() && self.peer_service_rounds.is_some()
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellBep52StorageReadyQuantumFetchReportV1 {
    pub ready_batch: CellBep52StorageReadyBatchFetchReportV1,
    pub service: CellBep52StorageServiceReportV1,
}

struct ActivePeer {
    address: SocketAddr,
    stream: TcpStream,
    state: PeerState,
    incoming: IncomingFrame,
    outgoing: VecDeque<(u32, OutgoingFrame)>,
    chunk: Option<ChunkStaging>,
    choke_deadline: Option<Instant>,
}

// Availability is only a scheduling hint. Unknown bitfields remain possible
// suppliers, and each selected chunk still passes the original pinned checks.
// Count admitted peers only: never delay a usable peer for pending admission.
fn select_rarest_chunk<'a>(
    active: &[ActivePeer],
    position: usize,
    excluded: &[bool; MAX_CELL_BEP52_PARALLEL_PEERS_V1],
    binding: &'a CellBep52StorageBindingV2,
    missing: &BTreeSet<CellDigestV1>,
    assigned: &BTreeSet<CellDigestV1>,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<Option<(usize, &'a crate::cell::CellChunkV1)>> {
    if active[position].chunk.is_some() || active[position].state.choked {
        Ok(None)
    } else {
        let mut selected = None;
        let mut rarest = usize::MAX;
        for (index, chunk) in binding.manifest().chunks().iter().enumerate() {
            if index % 256 == 0 {
                session.check(session.deadline())?;
            }
            if missing.contains(&chunk.sha256)
                && !assigned.contains(&chunk.sha256)
                && !active[position].state.known_absent(index)
            {
                let suppliers = active
                    .iter()
                    .enumerate()
                    .filter(|(slot, peer)| !excluded[*slot] && !peer.state.known_absent(index))
                    .count();
                // Strict improvement preserves manifest order for equal rarity.
                if suppliers < rarest {
                    selected = Some((index, chunk));
                    rarest = suppliers;
                    if suppliers == 1 {
                        break;
                    }
                }
            }
        }
        Ok(selected)
    }
}

fn assign_rarest_chunk(
    active: &mut [ActivePeer],
    position: usize,
    excluded: &[bool; MAX_CELL_BEP52_PARALLEL_PEERS_V1],
    binding: &CellBep52StorageBindingV2,
    missing: &BTreeSet<CellDigestV1>,
    assigned: &mut BTreeSet<CellDigestV1>,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<bool> {
    let Some((index, chunk)) = select_rarest_chunk(
        active, position, excluded, binding, missing, assigned, session,
    )?
    else {
        return Ok(false);
    };
    active[position].chunk = Some(ChunkStaging::new(
        index as u32,
        chunk.sha256,
        chunk.size,
        session,
    )?);
    assigned.insert(chunk.sha256);
    Ok(true)
}

impl ActivePeer {
    fn step(
        &mut self,
        window: CellBep52StorageRequestWindowV1,
        session: &mut CellBep52PeerSessionV1,
    ) -> CellResultV1<bool> {
        // Initial waiting starts on the first actual data-phase service. A
        // later unchoked-to-choked transition fixes the next episode below.
        // The same episode remains bounded while a chunk is still staged.
        let choke_deadline = if self.state.choked {
            Some(match self.choke_deadline {
                Some(deadline) => deadline,
                None => {
                    let deadline = session.request_deadline()?;
                    self.choke_deadline = Some(deadline);
                    deadline
                }
            })
        } else {
            None
        };
        let deadline = if let Some(chunk) = &mut self.chunk {
            while let Some((begin, body)) = chunk.next_request(&self.state, window, session)? {
                self.outgoing
                    .push_back((begin, OutgoingFrame::new(&body, session)?));
            }
            chunk.deadline(session)?
        } else {
            session.deadline()
        };
        // Never replace an outstanding request's original deadline. If its
        // chunk drains while still choked, retain the earlier episode bound.
        let deadline = choke_deadline.map_or(deadline, |choke| deadline.min(choke));
        session.check(deadline)?;
        let mut progress = false;
        if let Some((begin, frame)) = self.outgoing.front_mut() {
            let (complete, made_progress) = frame.step(&mut self.stream, session, deadline)?;
            progress |= made_progress;
            if complete {
                self.chunk.as_mut().unwrap().mark_issued(*begin)?;
                self.outgoing.pop_front();
            }
        }
        let (body, made_progress) = self.incoming.step(&mut self.stream, session, deadline)?;
        progress |= made_progress;
        if let Some(body) = body {
            let was_choked = self.state.choked;
            if let Some(chunk) = &mut self.chunk {
                chunk.accept(&body, &mut self.state, session)?;
            } else {
                self.state.control(&body)?;
            }
            match (was_choked, self.state.choked) {
                (false, true) => self.choke_deadline = Some(session.request_deadline()?),
                (true, false) => self.choke_deadline = None,
                _ => {}
            }
        }
        Ok(progress)
    }
}

/// Opt into parallel original-chunk transfers. No session is cloned, subdivided,
/// reset or refunded, and no incomplete chunk is shared between peers.
pub fn fetch_cell_bep52_storage_parallel_v1(
    store: &CellStoreV1,
    binding: &CellBep52StorageBindingV2,
    peers: &[SocketAddr],
    local_peer_id: [u8; 20],
    policy: CellBep52StorageParallelismV1,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<CellBep52StorageParallelFetchReportV1> {
    fetch_parallel_pinned::<false, 1, false>(
        store,
        binding,
        None,
        peers,
        local_peer_id,
        policy,
        session,
    )
    .map(|report| report.ready_batch.parallel)
}

/// Acquire one member under an independently pinned TCV2 content view. The
/// complete original manifest, cached bytes and private received chunks must
/// match that view. A final ordered scan checks both full payload digests before
/// recording completion. The original 4 MiB storage-chunk cap is unchanged.
///
/// The SHA-256 CAS and BEP52 identifiers remain locators. Their collision or
/// unavailability can still cause refusal; they cannot replace the strong byte
/// checks on this path. This is not complete-version approval, authentication,
/// current permission, a FinalUse grant or whole-system PQ qualification.
/// The legacy parallel entry point retains its original contract.
pub fn fetch_cell_bep52_storage_parallel_with_content_v2(
    store: &CellStoreV1,
    binding: &CellBep52StorageBindingV2,
    content: &PinnedCellVersionContentV2<'_>,
    peers: &[SocketAddr],
    local_peer_id: [u8; 20],
    policy: CellBep52StorageParallelismV1,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<CellBep52StorageParallelFetchReportV1> {
    fetch_parallel_pinned::<false, 1, false>(
        store,
        binding,
        Some(content),
        peers,
        local_peer_id,
        policy,
        session,
    )
    .map(|report| report.ready_batch.parallel)
}

/// Opt into one FULL transaction for the verified chunks already ready in the
/// same poll round. No wait fills a batch: at most one original buffer per
/// active peer is borrowed, with no additional payload copy or reservation.
/// Each chunk retains the binding check and the store's full input validation.
/// The writer permit, zero-WAL checkpoint, FULL commit and final ordered
/// readback use their original policies and the same caller-owned deadline.
///
/// Unlike the per-chunk API, a batch storage error ends this operation directly.
/// A pre-commit SQL failure rolls back only that batch; earlier publications
/// remain. A commit or post-commit error does not prove no bytes were written.
/// Re-entry must use fresh verified cache reads and the same unrefunded owner.
/// Success reports count only batches whose store call returned success.
///
/// The legacy per-chunk nine-part publication observer does not cover this
/// explicit batch API. The normal throughput example uses a separate schema
/// and refuses to combine its ready-batch flag with those phase diagnostics.
pub fn fetch_cell_bep52_storage_parallel_ready_batch_v1(
    store: &CellStoreV1,
    binding: &CellBep52StorageBindingV2,
    peers: &[SocketAddr],
    local_peer_id: [u8; 20],
    policy: CellBep52StorageParallelismV1,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<CellBep52StorageReadyBatchFetchReportV1> {
    fetch_parallel_pinned::<true, 1, false>(
        store,
        binding,
        None,
        peers,
        local_peer_id,
        policy,
        session,
    )
    .map(|report| report.ready_batch)
}

/// Opt into a fixed service quantum before the existing round-end ready batch.
/// Each call uses the original nonblocking step, buffers, request window,
/// absolute deadlines and owner checks. Stop on no progress, a complete chunk,
/// or an original error; never wait to fill a batch or assign a second chunk.
/// The next retained peer runs after at most Q calls. With at most eight peers,
/// a round has at most 8*Q calls; this is not a wall-time scheduling guarantee.
///
/// Both fixed choices collect the same service counters. The old APIs retain
/// Q=1 without this counting. Storage success/error semantics, final ordered
/// readback and the legacy phase-observer limitation are those of the explicit
/// ready-batch API above. A failed operation has no successful aggregate report.
pub fn fetch_cell_bep52_storage_parallel_ready_quantum_v1(
    store: &CellStoreV1,
    binding: &CellBep52StorageBindingV2,
    peers: &[SocketAddr],
    local_peer_id: [u8; 20],
    policy: CellBep52StorageParallelismV1,
    quantum: CellBep52StorageServiceQuantumV1,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<CellBep52StorageReadyQuantumFetchReportV1> {
    match quantum {
        CellBep52StorageServiceQuantumV1::SingleStep => fetch_parallel_pinned::<true, 1, true>(
            store,
            binding,
            None,
            peers,
            local_peer_id,
            policy,
            session,
        ),
        CellBep52StorageServiceQuantumV1::UpTo64Steps => fetch_parallel_pinned::<true, 64, true>(
            store,
            binding,
            None,
            peers,
            local_peer_id,
            policy,
            session,
        ),
    }
}

/// Explicit scheduling experiment with the same observation for both choices.
/// Legacy APIs keep their original defaults and take no new timestamps.
/// Round robin changes only the bounded order of original data-step attempts:
/// one call per eligible peer per sweep, at most Q sweeps, ending immediately
/// after a sweep without network progress. It never waits to enlarge a batch.
/// Ready peers cannot acquire another chunk before the original store succeeds.
/// Errors and unrefunded caller-owned budgets retain ready-batch semantics.
pub fn fetch_cell_bep52_storage_parallel_ready_scheduled_v1(
    store: &CellStoreV1,
    binding: &CellBep52StorageBindingV2,
    peers: &[SocketAddr],
    local_peer_id: [u8; 20],
    policy: CellBep52StorageParallelismV1,
    schedule: CellBep52StorageServiceScheduleV1,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<CellBep52StorageReadyScheduledFetchReportV1> {
    use CellBep52StorageServiceQuantumV1::{SingleStep, UpTo64Steps};
    use CellBep52StorageServiceScheduleV1::{PerPeerBurst, RoundRobin};
    match schedule {
        PerPeerBurst(SingleStep) => {
            fetch_parallel_scheduled_pinned::<true, 1, true, false, true, false>(
                store,
                (binding, None),
                peers,
                local_peer_id,
                policy,
                session,
                #[cfg(unix)]
                None,
            )
        }
        PerPeerBurst(UpTo64Steps) => {
            fetch_parallel_scheduled_pinned::<true, 64, true, false, true, false>(
                store,
                (binding, None),
                peers,
                local_peer_id,
                policy,
                session,
                #[cfg(unix)]
                None,
            )
        }
        RoundRobin(SingleStep) => {
            fetch_parallel_scheduled_pinned::<true, 1, true, true, true, false>(
                store,
                (binding, None),
                peers,
                local_peer_id,
                policy,
                session,
                #[cfg(unix)]
                None,
            )
        }
        RoundRobin(UpTo64Steps) => {
            fetch_parallel_scheduled_pinned::<true, 64, true, true, true, false>(
                store,
                (binding, None),
                peers,
                local_peer_id,
                policy,
                session,
                #[cfg(unix)]
                None,
            )
        }
    }
}

/// Explicit Unix idle-wait experiment over the original scheduled transfer.
/// The caller retains `wait.report()` on both success and error. Readiness is
/// only a wake hint; it grants no bytes, validation or publication completion.
/// All older APIs retain their original sleep and take no new timestamps.
#[cfg(unix)]
pub fn fetch_cell_bep52_storage_parallel_ready_wait_v1(
    store: &CellStoreV1,
    binding: &CellBep52StorageBindingV2,
    peers: &[SocketAddr],
    local_peer_id: [u8; 20],
    policy: CellBep52StorageParallelismV1,
    wait: &mut CellBep52StorageWaitV1,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<CellBep52StorageReadyScheduledFetchReportV1> {
    use CellBep52StorageServiceQuantumV1::{SingleStep, UpTo64Steps};
    use CellBep52StorageServiceScheduleV1::{PerPeerBurst, RoundRobin};
    match wait.schedule() {
        PerPeerBurst(SingleStep) => {
            fetch_parallel_scheduled_pinned::<true, 1, true, false, true, true>(
                store,
                (binding, None),
                peers,
                local_peer_id,
                policy,
                session,
                Some(wait),
            )
        }
        PerPeerBurst(UpTo64Steps) => {
            fetch_parallel_scheduled_pinned::<true, 64, true, false, true, true>(
                store,
                (binding, None),
                peers,
                local_peer_id,
                policy,
                session,
                Some(wait),
            )
        }
        RoundRobin(SingleStep) => {
            fetch_parallel_scheduled_pinned::<true, 1, true, true, true, true>(
                store,
                (binding, None),
                peers,
                local_peer_id,
                policy,
                session,
                Some(wait),
            )
        }
        RoundRobin(UpTo64Steps) => {
            fetch_parallel_scheduled_pinned::<true, 64, true, true, true, true>(
                store,
                (binding, None),
                peers,
                local_peer_id,
                policy,
                session,
                Some(wait),
            )
        }
    }
}

fn fetch_parallel_pinned<const READY_BATCH: bool, const STEPS: usize, const COUNT_SERVICE: bool>(
    store: &CellStoreV1,
    binding: &CellBep52StorageBindingV2,
    content: Option<&PinnedCellVersionContentV2<'_>>,
    peers: &[SocketAddr],
    local_peer_id: [u8; 20],
    policy: CellBep52StorageParallelismV1,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<CellBep52StorageReadyQuantumFetchReportV1> {
    fetch_parallel_scheduled_pinned::<READY_BATCH, STEPS, COUNT_SERVICE, false, false, false>(
        store,
        (binding, content),
        peers,
        local_peer_id,
        policy,
        session,
        #[cfg(unix)]
        None,
    )
    .map(|report| report.ready_quantum)
}

fn fetch_parallel_scheduled_pinned<
    const READY_BATCH: bool,
    const STEPS: usize,
    const COUNT_SERVICE: bool,
    const ROUND_ROBIN: bool,
    const COUNT_SCHEDULE: bool,
    const OBSERVE_WAIT: bool,
>(
    store: &CellStoreV1,
    pin: (
        &CellBep52StorageBindingV2,
        Option<&PinnedCellVersionContentV2<'_>>,
    ),
    peers: &[SocketAddr],
    local_peer_id: [u8; 20],
    policy: CellBep52StorageParallelismV1,
    session: &mut CellBep52PeerSessionV1,
    #[cfg(unix)] mut wait: Option<&mut CellBep52StorageWaitV1>,
) -> CellResultV1<CellBep52StorageReadyScheduledFetchReportV1> {
    let (binding, content) = pin;
    require(
        peers.len() <= policy.maximum_peers,
        "BEP52 parallel endpoint reservation",
    )?;
    let (mut missing, mut report) = prepare_fetch_pinned(store, binding, content, peers, session)?;
    let mut active = Vec::new();
    #[cfg(unix)]
    let mut pending = if missing.is_empty() {
        Vec::new()
    } else {
        setup::admit(binding, peers, local_peer_id, session)?
    };
    #[cfg(not(unix))]
    if !missing.is_empty() {
        for peer in peers {
            if session.refused_peer(*peer) {
                continue;
            }
            if !active.is_empty() && !session.has_connection_allowance() {
                break;
            }
            session.connection()?;
            let connection = (|| {
                let (stream, state) = connect_peer(binding, *peer, local_peer_id, session)?;
                // Unchoke belongs to the nonblocking data phase: one admitted
                // choked peer must not stop every already-ready peer. Keep its
                // original deadline and the single shared session reservation.
                stream.set_nonblocking(true)?;
                Ok(ActivePeer {
                    address: *peer,
                    stream,
                    state,
                    incoming: IncomingFrame::default(),
                    outgoing: VecDeque::new(),
                    chunk: None,
                    choke_deadline: None,
                })
            })();
            match connection {
                Ok(peer) => active.push(peer),
                Err(error) => session.record_peer_refusal(*peer, &error),
            }
            session.check(session.deadline())?;
        }
    }
    let mut peak_active_peers = active.len();
    let mut peak_staged_payload_bytes = 0;
    let mut assigned = BTreeSet::new();
    let mut successful_publication_batches = 0;
    let mut published_chunks = 0;
    let mut largest_publication_batch = 0;
    let mut service = CellBep52StorageServiceReportV1::new(STEPS);
    let quantum = if STEPS == 1 {
        CellBep52StorageServiceQuantumV1::SingleStep
    } else {
        CellBep52StorageServiceQuantumV1::UpTo64Steps
    };
    let mut scheduling = CellBep52StorageScheduleReportV1::new(if ROUND_ROBIN {
        CellBep52StorageServiceScheduleV1::RoundRobin(quantum)
    } else {
        CellBep52StorageServiceScheduleV1::PerPeerBurst(quantum)
    });
    while !missing.is_empty() {
        session.check(session.deadline())?;
        let mut progress = false;
        #[cfg(unix)]
        let setup_pending = {
            progress |= setup::advance(&mut pending, &mut active, binding, session)?;
            !pending.is_empty()
        };
        #[cfg(not(unix))]
        let setup_pending = false;
        peak_active_peers = peak_active_peers.max(active.len());
        if active.is_empty() && !setup_pending {
            break;
        }
        // Bounded digest tags for verified complete chunks; no additional payload buffer.
        let mut ready = [None; MAX_CELL_BEP52_PARALLEL_PEERS_V1];
        let mut ready_at = [None; MAX_CELL_BEP52_PARALLEL_PEERS_V1];
        let mut network_progress = false;
        let mut round_step_calls = 0;
        if ROUND_ROBIN {
            let outcome = round_robin::Round {
                binding,
                content,
                missing: &missing,
                assigned: &mut assigned,
                policy,
                session,
                service: &mut service,
                scheduling: &mut scheduling,
                peak_staged_payload_bytes: &mut peak_staged_payload_bytes,
                ready: &mut ready,
                ready_at: &mut ready_at,
            }
            .run::<STEPS>(&mut active)?;
            progress |= outcome.progress;
            network_progress |= outcome.network_progress;
            round_step_calls = outcome.step_calls;
        } else {
            let mut position = 0;
            while position < active.len() {
                let already_staged: usize = active
                    .iter()
                    .filter_map(|peer| peer.chunk.as_ref())
                    .map(|chunk| chunk.bytes.len())
                    .sum();
                let result = (|| {
                    if assign_rarest_chunk(
                        &mut active,
                        position,
                        &[false; MAX_CELL_BEP52_PARALLEL_PEERS_V1],
                        binding,
                        &missing,
                        &mut assigned,
                        session,
                    )? {
                        progress = true;
                        let staged =
                            already_staged + active[position].chunk.as_ref().unwrap().bytes.len();
                        require(
                            staged <= policy.maximum_staged_payload_bytes(),
                            "BEP52 parallel staging reservation",
                        )?;
                        peak_staged_payload_bytes = peak_staged_payload_bytes.max(staged);
                    }
                    let peer = &mut active[position];
                    if COUNT_SERVICE {
                        for call in 1..=STEPS {
                            service.record_step(call);
                            if COUNT_SCHEDULE {
                                round_step_calls += 1;
                            }
                            let made_progress = peer.step(policy.window, session)?;
                            progress |= made_progress;
                            if COUNT_SCHEDULE {
                                network_progress |= made_progress;
                            }
                            if !made_progress
                                || peer.chunk.as_ref().is_some_and(ChunkStaging::complete)
                            {
                                break;
                            }
                        }
                    } else {
                        progress |= peer.step(policy.window, session)?;
                    }
                    if peer.chunk.as_ref().is_some_and(ChunkStaging::complete) {
                        let chunk = peer.chunk.as_ref().unwrap();
                        normal_phase_measure!(
                            ReceiverChunkCheck,
                            verify_pinned_storage_chunk(
                                binding,
                                content,
                                chunk.index as usize,
                                &chunk.bytes,
                                session.deadline()
                            )
                        )?;
                        session.check(session.deadline())?;
                        if READY_BATCH {
                            ready[position] = Some(chunk.digest);
                            if COUNT_SCHEDULE {
                                ready_at[position] = Some(Instant::now());
                            }
                        } else {
                            normal_phase_measure!(
                                ReceiverChunkPublish,
                                store.put_chunk_with_deadline(
                                    &binding.manifest().chunks()[chunk.index as usize],
                                    &chunk.bytes,
                                    Some(session.deadline())
                                )
                            )?;
                            missing.remove(&chunk.digest);
                            assigned.remove(&chunk.digest);
                            report.downloaded_chunks += 1;
                            report.downloaded_bytes += chunk.bytes.len() as u64;
                            report.supplying_peers.insert(peer.address);
                            peer.chunk = None;
                            progress = true;
                        }
                    }
                    Ok(())
                })();
                if let Err(error) = result {
                    let peer = &mut active[position];
                    session.record_peer_refusal(peer.address, &error);
                    if let Some(chunk) = &peer.chunk {
                        assigned.remove(&chunk.digest);
                    }
                    active.remove(position);
                } else {
                    position += 1;
                }
                if missing.is_empty() {
                    break;
                }
            }
        }
        if COUNT_SCHEDULE {
            scheduling.record_round(round_step_calls, network_progress);
        }
        if READY_BATCH && ready.iter().any(Option::is_some) {
            session.check(session.deadline())?;
            let count = {
                let chunks: Vec<_> = active
                    .iter()
                    .filter_map(|peer| peer.chunk.as_ref())
                    .filter(|chunk| ready.contains(&Some(chunk.digest)))
                    .map(|chunk| {
                        (
                            &binding.manifest().chunks()[chunk.index as usize],
                            chunk.bytes.as_slice(),
                        )
                    })
                    .collect();
                // The store revalidates every member, retains its existing
                // eight-chunk bound, and runs the unchanged writer transaction.
                let store_started = COUNT_SCHEDULE.then(Instant::now);
                ready_batch_measure!(
                    session.operation_id(),
                    binding.manifest_id(),
                    &chunks,
                    normal_batch_publication_measure!(
                        chunks.len(),
                        store.put_chunk_batch_with_deadline(&chunks, Some(session.deadline()))
                    )
                )?;
                if let Some(start) = store_started {
                    let end = Instant::now();
                    for at in ready_at.iter().flatten() {
                        scheduling.record_ready(*at, start, end);
                    }
                }
                chunks.len()
            };
            for peer in &mut active {
                if peer
                    .chunk
                    .as_ref()
                    .is_some_and(|chunk| ready.contains(&Some(chunk.digest)))
                {
                    let chunk = peer.chunk.take().unwrap();
                    missing.remove(&chunk.digest);
                    assigned.remove(&chunk.digest);
                    report.downloaded_chunks += 1;
                    report.downloaded_bytes += chunk.bytes.len() as u64;
                    report.supplying_peers.insert(peer.address);
                }
            }
            successful_publication_batches += 1;
            published_chunks += count as u64;
            largest_publication_batch = largest_publication_batch.max(count);
            progress = true;
        }
        let any_eligible = active.iter().any(|peer| {
            binding
                .manifest()
                .chunks()
                .iter()
                .enumerate()
                .any(|(index, chunk)| {
                    missing.contains(&chunk.sha256) && !peer.state.known_absent(index)
                })
        });
        if !setup_pending
            && assigned.is_empty()
            && !active.iter().any(|peer| peer.state.choked)
            && !any_eligible
        {
            break;
        }
        #[cfg(unix)]
        if OBSERVE_WAIT {
            let wait = wait.as_deref_mut().ok_or(CellErrorV1::Invalid(
                "BEP52 explicit idle wait observation absent",
            ))?;
            if progress {
                wait.original_progress();
            } else {
                wait.wait(&active, &pending, session)?;
            }
            continue;
        }
        if !progress {
            // Fixed, short local polling granularity; remote control frames do
            // not alter any outstanding request deadline or owner reservation.
            normal_phase_measure!(
                NoProgressSleep,
                std::thread::sleep(Duration::from_millis(1))
            );
        }
    }
    // Unneeded setup sockets are dropped with their already-spent costs.
    // No worker or detached socket outlives the caller-owned operation.
    #[cfg(unix)]
    drop(pending);
    for peer in active {
        let _ = peer.stream.shutdown(Shutdown::Write);
    }
    require(
        missing.is_empty(),
        "BEP52 storage pinned chunks unavailable",
    )?;
    verify_complete_pinned(store, binding, content, session)?;
    session.record_completed_fetch()?;
    Ok(CellBep52StorageReadyScheduledFetchReportV1 {
        ready_quantum: CellBep52StorageReadyQuantumFetchReportV1 {
            ready_batch: CellBep52StorageReadyBatchFetchReportV1 {
                parallel: CellBep52StorageParallelFetchReportV1 {
                    fetch: report,
                    peak_active_peers,
                    peak_staged_payload_bytes,
                },
                successful_publication_batches,
                published_chunks,
                largest_publication_batch,
            },
            service,
        },
        scheduling,
    })
}

#[cfg(test)]
mod service_count_tests {
    use super::*;

    #[test]
    fn service_quantum_counter_overflow_is_sticky_incomplete() {
        let mut report = CellBep52StorageServiceReportV1::new(64);
        report.record_step(1);
        report.record_step(2);
        assert_eq!(report.step_calls, Some(2));
        assert_eq!(report.peer_service_rounds, Some(1));
        assert_eq!(report.largest_peer_service_calls, 2);
        assert!(report.complete());
        report.step_calls = Some(u64::MAX);
        report.peer_service_rounds = Some(u64::MAX);
        report.record_step(1);
        assert_eq!(report.step_calls, None);
        assert_eq!(report.peer_service_rounds, None);
        assert!(!report.complete());
        report.record_step(2);
        report.record_step(1);
        assert_eq!(report.step_calls, None);
        assert_eq!(report.peer_service_rounds, None);
        assert_eq!(report.largest_peer_service_calls, 2);
    }
}
