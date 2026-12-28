//! Explicit member scheduling under one existing complete-release owner.

use super::*;
use crate::cell::bep52_storage::{
    fetch_storage_members_scheduled, CellBep52StorageParallelFetchReportV1, MemberScheduleLimits,
    ScheduledMemberInput,
};

pub const CELL_BEP52_RELEASE_MEMBER_SCHEDULE_PROFILE_V1: &str =
    "cell-bep52-release-member-schedule-v1";

/// Local concurrency only: no new wire format, content authority or quota.
/// Caps fit the existing eight-peer profile. Payload staging is global across
/// members and is never multiplied by the number of concurrent members.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellBep52ReleaseMemberScheduleV1 {
    limits: MemberScheduleLimits,
}

impl CellBep52ReleaseMemberScheduleV1 {
    pub fn new(
        maximum_members: usize,
        maximum_peers: usize,
        maximum_staged_payload_bytes: usize,
    ) -> CellResultV1<Self> {
        let limits = MemberScheduleLimits {
            maximum_members,
            maximum_peers,
            maximum_staged_payload_bytes,
        };
        limits.validate()?;
        Ok(Self { limits })
    }
}

/// Canonically ordered member selection and caller-approved locations.
#[derive(Clone, Copy, Debug)]
pub struct CellBep52ReleaseScheduledMemberV1<'a> {
    pub index: usize,
    pub peers: CellBep52ReleaseParallelPeersV1<'a>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellBep52ReleaseScheduledMemberReportV1 {
    pub index: usize,
    pub report: CellBep52StorageParallelFetchReportV1,
    /// Concurrent member durations overlap and are not batch wall time.
    pub elapsed: Duration,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellBep52ReleaseScheduleReportV1 {
    pub members: Vec<CellBep52ReleaseScheduledMemberReportV1>,
    pub completion_order: Vec<usize>,
    pub peak_active_members: usize,
    pub peak_reserved_peers: usize,
    pub peak_active_peers: usize,
    /// Unverified ChunkStaging payload only. Socket/frame/metadata/SQLite and
    /// temporary cache/complete-verification read buffers are excluded.
    pub peak_staged_payload_bytes: usize,
    pub idle_polls: u64,
}

impl CellBep52ReleaseSessionV2<'_> {
    /// Preserve the absolute deadline, cancellation latch, refusal history and
    /// all transport/readback reservations. Shared endpoints/chunks serialize
    /// in caller order; independent members can overlap. No receiver thread,
    /// cloned session, refund or silent fallback is introduced.
    /// Cache preparation/hash/full verification still synchronously occupy
    /// this shared thread; socket overlap is not a real-time or fully
    /// nonblocking CPU/storage-I/O guarantee.
    ///
    /// This fetches selected members only. Original verify_complete is still
    /// required for full-version readback and grants no loader/use authority.
    /// An empty batch is an explicit no-op under the existing current owner.
    pub fn fetch_members_scheduled(
        &mut self,
        store: &CellStoreV1,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
        members: &[CellBep52ReleaseScheduledMemberV1<'_>],
        schedule: CellBep52ReleaseMemberScheduleV1,
    ) -> CellResultV1<CellBep52ReleaseScheduleReportV1> {
        self.current(expected_plan, expected)?;
        require(
            members.len() <= self.plan.bindings.len()
                && members.windows(2).all(|pair| pair[0].index < pair[1].index),
            "BEP52 scheduled canonical member selection",
        )?;
        let inputs: Vec<_> = members
            .iter()
            .map(|member| {
                let binding = self
                    .plan
                    .bindings
                    .get(member.index)
                    .ok_or(CellErrorV1::Invalid("BEP52 release member index"))?;
                Ok(ScheduledMemberInput {
                    binding,
                    endpoints: member.peers.endpoints,
                    local_peer_id: member.peers.local_peer_id,
                    policy: member.peers.policy,
                })
            })
            .collect::<CellResultV1<_>>()?;
        let observed =
            fetch_storage_members_scheduled(store, &inputs, schedule.limits, &mut self.session)?;
        self.current(expected_plan, expected)?;
        Ok(CellBep52ReleaseScheduleReportV1 {
            members: observed
                .members
                .into_iter()
                .map(|member| CellBep52ReleaseScheduledMemberReportV1 {
                    index: members[member.position].index,
                    report: member.report,
                    elapsed: member.elapsed,
                })
                .collect(),
            completion_order: observed
                .completion_order
                .into_iter()
                .map(|position| members[position].index)
                .collect(),
            peak_active_members: observed.peak_active_members,
            peak_reserved_peers: observed.peak_reserved_peers,
            peak_active_peers: observed.peak_active_peers,
            peak_staged_payload_bytes: observed.peak_staged_payload_bytes,
            idle_polls: observed.idle_polls,
        })
    }
}
