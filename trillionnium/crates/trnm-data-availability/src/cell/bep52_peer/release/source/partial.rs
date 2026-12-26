//! Opt-in partial source with the original complete-release/work-budget owner.

use super::*;
use crate::cell::bep52_storage::CellBep52StoragePartialSeedV1;

pub const CELL_BEP52_RELEASE_PARTIAL_SOURCE_PROFILE_V1: &str =
    "cell-bep52-release-partial-source-work-budget-v1";

/// Local serving selection, never content authority. Indices must be nonempty,
/// strictly increasing and refer to complete original storage pieces of this
/// member. Each selected piece must actually exist and verify before bitfield
/// advertisement; an omitted piece is never advertised or served as payload.
#[derive(Clone, Copy, Debug)]
pub struct CellBep52PartialMemberV1<'a> {
    pub member_index: usize,
    pub storage_pieces: &'a [u32],
}

/// Consumes an existing source owner without replacing its network/work
/// reservations, absolute deadline, cancellation state or retained charges.
/// This profile observes selected pieces per accepted connection. It provides
/// neither a full-source readback nor a persistent custody/availability lease.
/// External concurrent cache changes may cause service failure; each newly
/// served piece is re-read and verified before any of its payload is sent.
pub struct CellBep52ReleasePartialSourceSessionV1<'a> {
    source: CellBep52ReleaseSourceSessionV1<'a>,
}

impl<'a> CellBep52ReleasePartialSourceSessionV1<'a> {
    pub fn new(source: CellBep52ReleaseSourceSessionV1<'a>) -> Self {
        Self { source }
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

    /// Rechecks the independently pinned complete plan/context, reserves the
    /// accepted connection, and reads only the selected complete local pieces
    /// under the inherited work owner. A later call does not reset any budget.
    /// No listener, discovery advertisement, mutable currentness or execution
    /// authority is created. Consumer complete readback remains mandatory.
    pub fn serve_member(
        &mut self,
        store: &CellStoreV1,
        member: CellBep52PartialMemberV1<'_>,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
        stream: TcpStream,
        local_peer_id: [u8; 20],
    ) -> CellResultV1<()> {
        self.source.work.begin_cpu_scope()?;
        let result = self.serve_inner(
            store,
            member,
            expected_plan,
            expected,
            stream,
            local_peer_id,
        );
        let final_cpu = self.source.work.finish_cpu_scope();
        match result {
            Ok(()) => final_cpu,
            Err(error) => Err(error),
        }
    }

    fn serve_inner(
        &mut self,
        store: &CellStoreV1,
        member: CellBep52PartialMemberV1<'_>,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
        stream: TcpStream,
        local_peer_id: [u8; 20],
    ) -> CellResultV1<()> {
        self.source.release.current(expected_plan, expected)?;
        self.source.work.checkpoint()?;
        let binding = self
            .source
            .release
            .plan
            .bindings
            .get(member.member_index)
            .ok_or(CellErrorV1::Invalid("BEP52 release member index"))?;
        self.source.release.session.connection()?;
        let seed = match CellBep52StoragePartialSeedV1::prepare_metered(
            store,
            binding,
            member.storage_pieces,
            CellReleaseLimitsV1 {
                max_payload_bytes: binding.manifest().size(),
                max_chunks: binding.manifest().chunks().len() as u64,
                deadline: self.source.release.limits.deadline,
            },
            &mut self.source.release.session,
            &mut self.source.work,
        ) {
            Ok(seed) => seed,
            Err(error) => {
                self.source
                    .release
                    .session
                    .record_connection_refusal(stream.peer_addr().ok(), &error);
                return Err(error);
            }
        };
        seed.serve_admitted_connection(
            stream,
            local_peer_id,
            &mut self.source.release.session,
            &mut self.source.work,
        )
    }
}
