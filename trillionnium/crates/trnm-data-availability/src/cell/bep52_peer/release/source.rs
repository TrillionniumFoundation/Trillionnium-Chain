//! Explicit complete-release source owner; legacy serving remains unchanged.

use super::*;
use crate::cell::bep52_storage::{
    CellBep52SourceWorkLimitsV1, CellBep52SourceWorkUsageV1, SourceWorkBudget,
};

pub const CELL_BEP52_RELEASE_SOURCE_PROFILE_V1: &str = "cell-bep52-release-source-work-budget-v1";

mod partial;
pub use partial::{
    CellBep52PartialMemberV1, CellBep52ReleasePartialSourceSessionV1,
    CELL_BEP52_RELEASE_PARTIAL_SOURCE_PROFILE_V1,
};

/// Owns one release transport reservation and one source-work reservation.
/// Neither member changes, rejected sockets, nor retries recreate either owner.
/// The actual thread-CPU profile is currently Linux-only and fails closed on
/// unsupported clocks. It provides cooperative checks, not hard preemption.
pub struct CellBep52ReleaseSourceSessionV1<'a> {
    release: CellBep52ReleaseSessionV2<'a>,
    work: SourceWorkBudget,
}

impl<'a> CellBep52ReleaseSourceSessionV1<'a> {
    pub fn new(
        release: CellBep52ReleaseSessionV2<'a>,
        limits: CellBep52SourceWorkLimitsV1,
    ) -> CellResultV1<Self> {
        Ok(Self {
            release,
            work: SourceWorkBudget::new(limits)?,
        })
    }

    pub fn usage(&self) -> &CellBep52PeerUsageV1 {
        self.release.usage()
    }

    pub fn source_usage(&self) -> &CellBep52SourceWorkUsageV1 {
        self.work.usage()
    }

    pub fn operation_id(&self) -> CellDigestV1 {
        self.release.operation_id()
    }

    pub fn deadline(&self) -> Instant {
        self.release.deadline()
    }

    pub fn cancellation_handle(&self) -> Arc<AtomicBool> {
        self.release.cancellation_handle()
    }

    pub fn refusals(&self) -> &[(SocketAddr, String)] {
        self.release.refusals()
    }

    /// Reserves the connection before preparing any source bytes. Preparation,
    /// ordinary piece requests, cross-piece hash requests and failed loads all
    /// use this same source reservation. Caller-owned accept/wait is outside.
    pub fn serve_member(
        &mut self,
        store: &CellStoreV1,
        index: usize,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
        stream: TcpStream,
        local_peer_id: [u8; 20],
    ) -> CellResultV1<()> {
        self.work.begin_cpu_scope()?;
        let result = self.serve_inner(store, index, expected_plan, expected, stream, local_peer_id);
        let final_cpu = self.work.finish_cpu_scope();
        // Even a refused source load reaches the final CPU observation.
        // Preserve the first concrete refusal rather than a generic latch.
        match result {
            Ok(()) => final_cpu,
            Err(error) => Err(error),
        }
    }

    fn serve_inner(
        &mut self,
        store: &CellStoreV1,
        index: usize,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
        stream: TcpStream,
        local_peer_id: [u8; 20],
    ) -> CellResultV1<()> {
        self.release.current(expected_plan, expected)?;
        self.work.checkpoint()?;
        let binding = self
            .release
            .plan
            .bindings
            .get(index)
            .ok_or(CellErrorV1::Invalid("BEP52 release member index"))?;
        self.release.session.connection()?;
        let seed = match CellBep52StorageSeedV2::prepare_metered(
            store,
            binding,
            CellReleaseLimitsV1 {
                max_payload_bytes: binding.manifest().size(),
                max_chunks: binding.manifest().chunks().len() as u64,
                deadline: self.release.limits.deadline,
            },
            &mut self.release.session,
            &mut self.work,
        ) {
            Ok(seed) => seed,
            Err(error) => {
                self.release
                    .session
                    .record_connection_refusal(stream.peer_addr().ok(), &error);
                return Err(error);
            }
        };
        seed.serve_admitted_connection_with_work(
            stream,
            local_peer_id,
            &mut self.release.session,
            Some(&mut self.work),
        )
    }
}
