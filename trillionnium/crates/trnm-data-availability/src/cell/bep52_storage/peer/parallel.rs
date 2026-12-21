//! Explicit bounded parallel data phase for independently pinned BEP52 chunks.
//! Unix connection/metadata admission and data frames are interleaved with
//! nonblocking cursors under one caller-owned session. Other targets retain
//! bounded serial setup; their setup latency has not gained the Unix guarantee.

use std::collections::VecDeque;

use super::*;
use crate::cell::bep52_peer::{IncomingFrame, OutgoingFrame};

mod staging;
use staging::ChunkStaging;
#[cfg(unix)]
mod setup;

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

struct ActivePeer {
    address: SocketAddr,
    stream: TcpStream,
    state: PeerState,
    incoming: IncomingFrame,
    outgoing: VecDeque<(u32, OutgoingFrame)>,
    chunk: Option<ChunkStaging>,
    choke_deadline: Option<Instant>,
}

impl ActivePeer {
    fn assign(
        &mut self,
        binding: &CellBep52StorageBindingV2,
        missing: &BTreeSet<CellDigestV1>,
        assigned: &mut BTreeSet<CellDigestV1>,
        session: &mut CellBep52PeerSessionV1,
    ) -> CellResultV1<bool> {
        if self.chunk.is_some() || self.state.choked {
            return Ok(false);
        }
        for (index, chunk) in binding.manifest().chunks().iter().enumerate() {
            if missing.contains(&chunk.sha256)
                && !assigned.contains(&chunk.sha256)
                && !self.state.known_absent(index)
            {
                self.chunk = Some(ChunkStaging::new(
                    index as u32,
                    chunk.sha256,
                    chunk.size,
                    session,
                )?);
                assigned.insert(chunk.sha256);
                return Ok(true);
            }
        }
        Ok(false)
    }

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
    fetch_parallel::<false>(store, binding, peers, local_peer_id, policy, session)
        .map(|report| report.parallel)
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
    fetch_parallel::<true>(store, binding, peers, local_peer_id, policy, session)
}

fn fetch_parallel<const READY_BATCH: bool>(
    store: &CellStoreV1,
    binding: &CellBep52StorageBindingV2,
    peers: &[SocketAddr],
    local_peer_id: [u8; 20],
    policy: CellBep52StorageParallelismV1,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<CellBep52StorageReadyBatchFetchReportV1> {
    require(
        peers.len() <= policy.maximum_peers,
        "BEP52 parallel endpoint reservation",
    )?;
    let (mut missing, mut report) = prepare_fetch(store, binding, peers, session)?;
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
            // An admitted supplier can finish without opening every candidate.
            // Exhausted owners with no admitted peer still fail in connection().
            if !active.is_empty() && !session.has_connection_allowance() {
                break;
            }
            session.connection()?;
            let connection = (|| {
                let (stream, state) = connect_peer(binding, *peer, local_peer_id, session)?;
                // Non-Unix setup remains serial, but ordinary unchoke waits
                // belong to the shared data loop rather than admission.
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
    let mut successful_publication_batches = 0;
    let mut published_chunks = 0;
    let mut largest_publication_batch = 0;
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
        // Digest tags are bounded metadata, never an additional chunk buffer.
        // A tag is set only after this round's original binding verification.
        let mut ready = [None; MAX_CELL_BEP52_PARALLEL_PEERS_V1];
        let mut position = 0;
        while position < active.len() {
            let already_staged: usize = active
                .iter()
                .filter_map(|peer| peer.chunk.as_ref())
                .map(|chunk| chunk.bytes.len())
                .sum();
            let peer = &mut active[position];
            let result = (|| {
                if peer.assign(binding, &missing, &mut assigned, session)? {
                    progress = true;
                    let staged = already_staged + peer.chunk.as_ref().unwrap().bytes.len();
                    require(
                        staged <= policy.maximum_staged_payload_bytes(),
                        "BEP52 parallel staging reservation",
                    )?;
                    peak_staged_payload_bytes = peak_staged_payload_bytes.max(staged);
                }
                progress |= peer.step(policy.window, session)?;
                if peer.chunk.as_ref().is_some_and(ChunkStaging::complete) {
                    let chunk = peer.chunk.as_ref().unwrap();
                    normal_phase_measure!(
                        ReceiverChunkCheck,
                        binding.verify_storage_chunk_until(
                            chunk.index,
                            &chunk.bytes,
                            Some(session.deadline()),
                        )
                    )?;
                    session.check(session.deadline())?;
                    if READY_BATCH {
                        ready[position] = Some(chunk.digest);
                    } else {
                        normal_phase_measure!(
                            ReceiverChunkPublish,
                            store.put_chunk_with_deadline(
                                &binding.manifest().chunks()[chunk.index as usize],
                                &chunk.bytes,
                                Some(session.deadline()),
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
                store.put_chunk_batch_with_deadline(&chunks, Some(session.deadline()))?;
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
        if !progress {
            // Fixed, short local polling granularity; remote control frames do
            // not alter any outstanding request deadline or owner reservation.
            normal_phase_measure!(
                NoProgressSleep,
                std::thread::sleep(Duration::from_millis(1))
            );
        }
    }
    // Closing an unneeded pending peer does not refund its attempted connection
    // or bytes. No worker or detached socket can outlive this operation.
    #[cfg(unix)]
    drop(pending);
    for peer in active {
        let _ = peer.stream.shutdown(Shutdown::Write);
    }
    require(
        missing.is_empty(),
        "BEP52 storage pinned chunks unavailable",
    )?;
    verify_complete(store, binding, session)?;
    session.record_completed_fetch()?;
    Ok(CellBep52StorageReadyBatchFetchReportV1 {
        parallel: CellBep52StorageParallelFetchReportV1 {
            fetch: report,
            peak_active_peers,
            peak_staged_payload_bytes,
        },
        successful_publication_batches,
        published_chunks,
        largest_publication_batch,
    })
}

#[cfg(test)]
mod timing_tests;
