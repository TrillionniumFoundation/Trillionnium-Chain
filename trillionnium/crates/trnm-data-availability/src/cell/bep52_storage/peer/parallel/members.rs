//! Opt-in bounded scheduling of several independently pinned members.
//!
//! Cursors share the original transport owner. A member reserves endpoint slots
//! until completion. Shared endpoints/chunk digests serialize in caller order,
//! so ordinary serial sources retain order and later members reuse verified CAS.
//! Payload staging counts only unverified ChunkStaging bytes. Socket/frame,
//! metadata, SQLite and temporary cache/complete-verification read buffers are
//! excluded. Synchronous cache/hash/verification work still uses this thread;
//! no CPU preemption, fully nonblocking I/O or process-RSS guarantee is added.

use super::*;

#[derive(Clone, Copy, Debug)]
pub(in crate::cell) struct ScheduledMemberInput<'a> {
    pub binding: &'a CellBep52StorageBindingV2,
    pub endpoints: &'a [SocketAddr],
    pub local_peer_id: [u8; 20],
    pub policy: CellBep52StorageParallelismV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(in crate::cell) struct MemberScheduleLimits {
    pub maximum_members: usize,
    pub maximum_peers: usize,
    pub maximum_staged_payload_bytes: usize,
}

impl MemberScheduleLimits {
    pub(in crate::cell) fn validate(self) -> CellResultV1<()> {
        let chunk = crate::cell::MAX_CHUNK_BYTES as usize;
        require(
            (1..=MAX_CELL_BEP52_PARALLEL_PEERS_V1).contains(&self.maximum_members)
                && (1..=MAX_CELL_BEP52_PARALLEL_PEERS_V1).contains(&self.maximum_peers)
                && (chunk..=self.maximum_peers * chunk)
                    .contains(&self.maximum_staged_payload_bytes),
            "BEP52 member scheduling reservation",
        )
    }
}

pub(in crate::cell) struct ScheduledMemberResult {
    pub position: usize,
    pub report: CellBep52StorageParallelFetchReportV1,
    /// Includes cache preparation and final complete-byte verification.
    /// Concurrent member durations overlap; they are not batch wall time.
    pub elapsed: Duration,
}

pub(in crate::cell) struct MemberScheduleResult {
    pub members: Vec<ScheduledMemberResult>,
    pub completion_order: Vec<usize>,
    pub peak_active_members: usize,
    /// Endpoint slots held by admitted, unfinished members, including setup.
    pub peak_reserved_peers: usize,
    pub peak_active_peers: usize,
    pub peak_staged_payload_bytes: usize,
    pub idle_polls: u64,
}

struct MemberState<'a> {
    position: usize,
    input: ScheduledMemberInput<'a>,
    began: Instant,
    chunk_digests: BTreeSet<CellDigestV1>,
    missing: BTreeSet<CellDigestV1>,
    assigned: BTreeSet<CellDigestV1>,
    report: CellBep52StorageFetchReportV2,
    pending: Vec<setup::PendingPeer>,
    active: Vec<ActivePeer>,
    staged_bytes: usize,
    peak_active_peers: usize,
    peak_staged_bytes: usize,
}

impl<'a> MemberState<'a> {
    fn prepare(
        position: usize,
        input: ScheduledMemberInput<'a>,
        store: &CellStoreV1,
        session: &mut CellBep52PeerSessionV1,
    ) -> CellResultV1<Self> {
        let began = Instant::now();
        let (missing, report) =
            prepare_fetch_pinned(store, input.binding, None, input.endpoints, session)?;
        let pending = if missing.is_empty() {
            Vec::new()
        } else {
            setup::admit(input.binding, input.endpoints, input.local_peer_id, session)?
        };
        Ok(Self {
            position,
            input,
            began,
            chunk_digests: input
                .binding
                .manifest()
                .chunks()
                .iter()
                .map(|c| c.sha256)
                .collect(),
            missing,
            assigned: BTreeSet::new(),
            report,
            pending,
            active: Vec::new(),
            staged_bytes: 0,
            peak_active_peers: 0,
            peak_staged_bytes: 0,
        })
    }

    fn conflicts_with(&self, next: ScheduledMemberInput<'_>) -> bool {
        next.endpoints
            .iter()
            .any(|endpoint| self.input.endpoints.contains(endpoint))
            || next
                .binding
                .manifest()
                .chunks()
                .iter()
                .any(|chunk| self.chunk_digests.contains(&chunk.sha256))
    }

    fn service(
        &mut self,
        store: &CellStoreV1,
        session: &mut CellBep52PeerSessionV1,
        maximum_staged: usize,
        staged: &mut usize,
        peak_staged: &mut usize,
    ) -> CellResultV1<(bool, usize)> {
        let binding = self.input.binding;
        let mut progress = setup::advance(&mut self.pending, &mut self.active, binding, session)?;
        // Capture before any peer can be removed later in this same round.
        // Other members do not change while this member is being serviced.
        let active_after_setup = self.active.len();
        self.peak_active_peers = self.peak_active_peers.max(active_after_setup);
        let mut position = 0;
        while position < self.active.len() && !self.missing.is_empty() {
            // Use the same current rarest selector as one-member fetch, without
            // allocating a buffer until its exact size fits the global bound.
            let result = (|| -> CellResultV1<()> {
                if let Some((index, chunk)) = select_rarest_chunk(
                    &self.active,
                    position,
                    &[false; MAX_CELL_BEP52_PARALLEL_PEERS_V1],
                    binding,
                    &self.missing,
                    &self.assigned,
                    session,
                )? {
                    let size = chunk.size as usize;
                    if staged
                        .checked_add(size)
                        .is_some_and(|total| total <= maximum_staged)
                    {
                        self.active[position].chunk = Some(ChunkStaging::new(
                            index as u32,
                            chunk.sha256,
                            chunk.size,
                            session,
                        )?);
                        self.assigned.insert(chunk.sha256);
                        let actual = self.active[position].chunk.as_ref().unwrap().bytes.len();
                        *staged += actual;
                        self.staged_bytes += actual;
                        require(
                            actual == size && *staged <= maximum_staged,
                            "BEP52 scheduled original chunk reservation",
                        )?;
                        *peak_staged = (*peak_staged).max(*staged);
                        self.peak_staged_bytes = self.peak_staged_bytes.max(self.staged_bytes);
                        progress = true;
                    }
                }
                let peer = &mut self.active[position];
                // Original queued-request, choke, correlation and deadline rules.
                progress |= peer.step(self.input.policy.window, session)?;
                if peer.chunk.as_ref().is_some_and(ChunkStaging::complete) {
                    let chunk = peer.chunk.as_ref().unwrap();
                    verify_pinned_storage_chunk(
                        binding,
                        None,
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
                    self.missing.remove(&chunk.digest);
                    self.assigned.remove(&chunk.digest);
                    self.report.downloaded_chunks += 1;
                    self.report.downloaded_bytes += chunk.bytes.len() as u64;
                    self.report.supplying_peers.insert(peer.address);
                    *staged -= chunk.bytes.len();
                    self.staged_bytes -= chunk.bytes.len();
                    peer.chunk = None;
                    progress = true;
                }
                Ok(())
            })();
            if let Err(error) = result {
                let peer = &self.active[position];
                session.record_peer_refusal(peer.address, &error);
                if let Some(chunk) = &peer.chunk {
                    self.assigned.remove(&chunk.digest);
                    *staged -= chunk.bytes.len();
                    self.staged_bytes -= chunk.bytes.len();
                }
                // Releasing private memory never refunds wire/work charges.
                self.active.remove(position);
            } else {
                position += 1;
            }
            session.check(session.deadline())?;
        }
        let any_eligible = self.active.iter().any(|peer| {
            binding
                .manifest()
                .chunks()
                .iter()
                .enumerate()
                .any(|(index, chunk)| {
                    self.missing.contains(&chunk.sha256) && !peer.state.known_absent(index)
                })
        });
        require(
            self.missing.is_empty()
                || !self.pending.is_empty()
                || !self.assigned.is_empty()
                || self.active.iter().any(|peer| peer.state.choked)
                || any_eligible,
            "BEP52 storage pinned chunks unavailable",
        )?;
        Ok((progress, active_after_setup))
    }

    fn finish(
        mut self,
        store: &CellStoreV1,
        session: &mut CellBep52PeerSessionV1,
    ) -> CellResultV1<ScheduledMemberResult> {
        require(
            self.missing.is_empty() && self.assigned.is_empty() && self.staged_bytes == 0,
            "BEP52 scheduled member terminal state",
        )?;
        self.pending.clear();
        for peer in self.active.drain(..) {
            let _ = peer.stream.shutdown(Shutdown::Write);
        }
        // Original per-member complete-byte check. The release's separately
        // metered full-version readback remains unchanged and required.
        verify_complete_pinned(store, self.input.binding, None, session)?;
        session.record_completed_fetch()?;
        Ok(ScheduledMemberResult {
            position: self.position,
            report: CellBep52StorageParallelFetchReportV1 {
                fetch: self.report,
                peak_active_peers: self.peak_active_peers,
                peak_staged_payload_bytes: self.peak_staged_bytes,
            },
            elapsed: self.began.elapsed(),
        })
    }
}

/// Invariant: unfinished members own disjoint endpoint/chunk sets, reserved
/// peer slots fit the global cap, and the sum of private buffers equals staged.
/// next only increases; a terminal member is removed and published exactly
/// once. Empty/cached work finishes immediately. Idle rounds recheck the same
/// owner before polling. Owned cursors/sockets are dropped on every return.
pub(in crate::cell) fn fetch_storage_members_scheduled(
    store: &CellStoreV1,
    inputs: &[ScheduledMemberInput<'_>],
    limits: MemberScheduleLimits,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<MemberScheduleResult> {
    limits.validate()?;
    for input in inputs {
        require(
            input.endpoints.len() <= input.policy.maximum_peers
                && input.endpoints.len() <= limits.maximum_peers,
            "BEP52 scheduled endpoint reservation",
        )?;
        // Preflight every selected member before any manifest/CAS access or
        // connection. Shared endpoints across members still serialize.
        require(
            input.endpoints.iter().collect::<BTreeSet<_>>().len() == input.endpoints.len(),
            "BEP52 scheduled duplicate endpoint",
        )?;
        require(
            input.endpoints.iter().all(|peer| {
                peer.port() != 0 && !peer.ip().is_unspecified() && !peer.ip().is_multicast()
            }),
            "BEP52 scheduled explicit endpoint",
        )?;
    }
    session.check(session.deadline())?;
    let mut members: Vec<Option<ScheduledMemberResult>> = (0..inputs.len()).map(|_| None).collect();
    let mut active: Vec<MemberState<'_>> = Vec::new();
    let mut completion_order = Vec::new();
    let mut next = 0;
    let mut staged = 0;
    let mut peak_staged = 0;
    let mut peak_members = 0;
    let mut peak_reserved_peers = 0;
    let mut peak_active_peers = 0;
    let mut idle_polls = 0;
    while next < inputs.len() || !active.is_empty() {
        session.check(session.deadline())?;
        let mut progress = false;
        while next < inputs.len() && active.len() < limits.maximum_members {
            let input = inputs[next];
            let reserved: usize = active.iter().map(|m| m.input.endpoints.len()).sum();
            if reserved + input.endpoints.len() > limits.maximum_peers
                || active.iter().any(|member| member.conflicts_with(input))
            {
                break;
            }
            let member = MemberState::prepare(next, input, store, session)?;
            if member.missing.is_empty() {
                completion_order.push(next);
                members[next] = Some(member.finish(store, session)?);
            } else {
                active.push(member);
                peak_members = peak_members.max(active.len());
                peak_reserved_peers = peak_reserved_peers.max(reserved + input.endpoints.len());
            }
            next += 1;
            progress = true;
        }
        let mut position = 0;
        while position < active.len() {
            let other_active: usize = active
                .iter()
                .enumerate()
                .filter(|(index, _)| *index != position)
                .map(|(_, member)| member.active.len())
                .sum();
            let (made_progress, serviced_active) = active[position].service(
                store,
                session,
                limits.maximum_staged_payload_bytes,
                &mut staged,
                &mut peak_staged,
            )?;
            progress |= made_progress;
            peak_active_peers = peak_active_peers.max(other_active + serviced_active);
            if active[position].missing.is_empty() {
                let member = active.remove(position);
                let slot = member.position;
                completion_order.push(slot);
                members[slot] = Some(member.finish(store, session)?);
                progress = true;
            } else {
                position += 1;
            }
        }
        if !progress {
            idle_polls += 1;
            session.check(session.deadline())?;
            std::thread::sleep(Duration::from_millis(1));
        }
    }
    require(staged == 0, "BEP52 scheduled final staging ownership")?;
    session.check(session.deadline())?;
    Ok(MemberScheduleResult {
        members: members
            .into_iter()
            .map(|member| member.ok_or(CellErrorV1::Invalid("BEP52 scheduled missing result")))
            .collect::<CellResultV1<_>>()?,
        completion_order,
        peak_active_members: peak_members,
        peak_reserved_peers,
        peak_active_peers,
        peak_staged_payload_bytes: peak_staged,
        idle_polls,
    })
}
