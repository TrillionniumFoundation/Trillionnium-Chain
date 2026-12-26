//! Explicit bounded parallel data phase for independently pinned BEP52 chunks.
//! Unix connect/handshake/metadata and data cursors share the original owner.
//! Other platforms retain bounded serial setup and nonblocking data cursors.

use std::collections::VecDeque;

use super::*;
use crate::cell::bep52_peer::{IncomingFrame, OutgoingFrame};

#[cfg(unix)]
mod setup;
mod staging;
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
fn assign_rarest_chunk(
    active: &mut [ActivePeer],
    position: usize,
    binding: &CellBep52StorageBindingV2,
    missing: &BTreeSet<CellDigestV1>,
    assigned: &mut BTreeSet<CellDigestV1>,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<bool> {
    if active[position].chunk.is_some() || active[position].state.choked {
        Ok(false)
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
                    .filter(|peer| !peer.state.known_absent(index))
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
        let Some((index, chunk)) = selected else {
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
    fetch_parallel_pinned(store, binding, None, peers, local_peer_id, policy, session)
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
    fetch_parallel_pinned(
        store,
        binding,
        Some(content),
        peers,
        local_peer_id,
        policy,
        session,
    )
}

fn fetch_parallel_pinned(
    store: &CellStoreV1,
    binding: &CellBep52StorageBindingV2,
    content: Option<&PinnedCellVersionContentV2<'_>>,
    peers: &[SocketAddr],
    local_peer_id: [u8; 20],
    policy: CellBep52StorageParallelismV1,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<CellBep52StorageParallelFetchReportV1> {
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
                progress |= peer.step(policy.window, session)?;
                if peer.chunk.as_ref().is_some_and(ChunkStaging::complete) {
                    let chunk = peer.chunk.as_ref().unwrap();
                    verify_pinned_storage_chunk(
                        binding,
                        content,
                        chunk.index as usize,
                        &chunk.bytes,
                        session.deadline(),
                    )?;
                    session.check(session.deadline())?;
                    store.put_chunk_with_deadline(
                        &binding.manifest().chunks()[chunk.index as usize],
                        &chunk.bytes,
                        Some(session.deadline()),
                    )?;
                    missing.remove(&chunk.digest);
                    assigned.remove(&chunk.digest);
                    report.downloaded_chunks += 1;
                    report.downloaded_bytes += chunk.bytes.len() as u64;
                    report.supplying_peers.insert(peer.address);
                    peer.chunk = None;
                    progress = true;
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
        if !progress {
            // Fixed, short local polling granularity; remote control frames do
            // not alter any outstanding request deadline or owner reservation.
            std::thread::sleep(Duration::from_millis(1));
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
    Ok(CellBep52StorageParallelFetchReportV1 {
        fetch: report,
        peak_active_peers,
        peak_staged_payload_bytes,
    })
}
