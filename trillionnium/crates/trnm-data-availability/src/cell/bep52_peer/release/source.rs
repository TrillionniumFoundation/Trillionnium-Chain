//! Explicit complete-release source owner; legacy serving remains unchanged.

use super::*;
use crate::cell::bep52_storage::{
    CellBep52SourceWorkLimitsV1, CellBep52SourceWorkUsageV1, SourceWorkBudget,
};

use std::collections::BTreeMap;

pub const CELL_BEP52_RELEASE_SOURCE_PROFILE_V1: &str = "cell-bep52-release-source-work-budget-v1";

mod partial;
pub use partial::{
    CellBep52PartialMemberV1, CellBep52ReleasePartialSourceSessionV1,
    CELL_BEP52_RELEASE_PARTIAL_SOURCE_PROFILE_V1,
};

mod prepared_partial;
pub use prepared_partial::{
    CellBep52ReleasePreparedPartialSourceSessionV1,
    CELL_BEP52_RELEASE_PREPARED_PARTIAL_SOURCE_PROFILE_V1,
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

/// Explicit preparation-before-advertisement adapter. It consumes the original
/// source owner without replacing its work, transport, cancellation or deadline
/// reservations. The legacy source owner's Send properties remain unchanged;
/// this adapter additionally borrows the exact store of each prepared member.
pub struct CellBep52ReleasePreparedSourceSessionV1<'a> {
    source: CellBep52ReleaseSourceSessionV1<'a>,
    prepared: BTreeMap<usize, CellBep52StorageSeedV2<'a>>,
}

impl<'a> CellBep52ReleasePreparedSourceSessionV1<'a> {
    pub fn new(source: CellBep52ReleaseSourceSessionV1<'a>) -> Self {
        Self {
            source,
            prepared: BTreeMap::new(),
        }
    }
    pub fn usage(&self) -> &CellBep52PeerUsageV1 {
        self.source.usage()
    }
    pub fn source_usage(&self) -> &CellBep52SourceWorkUsageV1 {
        self.source.source_usage()
    }
    pub fn operation_id(&self) -> CellDigestV1 {
        self.source.operation_id()
    }
    pub fn deadline(&self) -> Instant {
        self.source.deadline()
    }
    pub fn cancellation_handle(&self) -> Arc<AtomicBool> {
        self.source.cancellation_handle()
    }
    pub fn refusals(&self) -> &[(SocketAddr, String)] {
        self.source.refusals()
    }

    /// Optional ordinary serving retains this same source owner's reservation.
    /// A prepared token is never consumed or refunded by this legacy path.
    pub fn serve_member_unprepared(
        &mut self,
        store: &CellStoreV1,
        index: usize,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
        stream: TcpStream,
        local_peer_id: [u8; 20],
    ) -> CellResultV1<()> {
        self.source
            .serve_member(store, index, expected_plan, expected, stream, local_peer_id)
    }
    /// Check a complete member before its endpoint is advertised. Preparation
    /// keeps this owner's original deadline, cancellation and source-work
    /// charges. It does not reserve or open a network connection. The retained
    /// seed borrows the exact store and binding; it is consumed by one call to
    /// `serve_prepared_member` and cannot be transferred to another owner.
    ///
    /// Preparing before accept avoids spending a receiver's short handshake
    /// timeout on a full multi-hundred-megabyte source readback. This is not a
    /// durable availability promise: requested chunks are still re-read and
    /// validated under the same work reservation while serving.
    pub fn prepare_member(
        &mut self,
        store: &'a CellStoreV1,
        index: usize,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
    ) -> CellResultV1<()> {
        self.source.work.begin_cpu_scope()?;
        let result = self.prepare_inner(store, index, expected_plan, expected);
        let final_cpu = self.source.work.finish_cpu_scope();
        let seed = result?;
        final_cpu?;
        self.prepared.insert(index, seed);
        Ok(())
    }

    fn prepare_inner(
        &mut self,
        store: &'a CellStoreV1,
        index: usize,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
    ) -> CellResultV1<CellBep52StorageSeedV2<'a>> {
        self.source.release.current(expected_plan, expected)?;
        self.source.work.checkpoint()?;
        require(
            !self.prepared.contains_key(&index),
            "BEP52 release member already prepared",
        )?;
        let binding = self
            .source
            .release
            .plan
            .bindings
            .get(index)
            .ok_or(CellErrorV1::Invalid("BEP52 release member index"))?;
        CellBep52StorageSeedV2::prepare_metered(
            store,
            binding,
            CellReleaseLimitsV1 {
                max_payload_bytes: binding.manifest().size(),
                max_chunks: binding.manifest().chunks().len() as u64,
                deadline: self.source.release.limits.deadline,
            },
            &mut self.source.release.session,
            &mut self.source.work,
        )
    }

    /// Serve one previously prepared member with no second full pre-handshake
    /// readback. The accepted socket is charged to this same transport owner.
    /// The prepared seed is consumed even if wire serving fails; no retry gets
    /// a new allowance and no alternate store can be supplied at this stage.
    pub fn serve_prepared_member(
        &mut self,
        index: usize,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
        stream: TcpStream,
        local_peer_id: [u8; 20],
    ) -> CellResultV1<()> {
        self.source.work.begin_cpu_scope()?;
        let result =
            self.serve_prepared_inner(index, expected_plan, expected, stream, local_peer_id);
        let final_cpu = self.source.work.finish_cpu_scope();
        match result {
            Ok(()) => final_cpu,
            Err(error) => Err(error),
        }
    }

    fn serve_prepared_inner(
        &mut self,
        index: usize,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
        stream: TcpStream,
        local_peer_id: [u8; 20],
    ) -> CellResultV1<()> {
        self.source.release.current(expected_plan, expected)?;
        self.source.work.checkpoint()?;
        require(
            self.prepared.contains_key(&index),
            "BEP52 release member not prepared or already consumed",
        )?;
        self.source.release.session.connection()?;
        let seed = self
            .prepared
            .remove(&index)
            .ok_or(CellErrorV1::Invalid("BEP52 release prepared member absent"))?;
        seed.serve_admitted_connection_with_work(
            stream,
            local_peer_id,
            &mut self.source.release.session,
            Some(&mut self.source.work),
        )
    }
}
