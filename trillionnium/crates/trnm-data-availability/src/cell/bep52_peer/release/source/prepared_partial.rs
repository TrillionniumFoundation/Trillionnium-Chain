//! Opt-in partial preparation before caller-owned endpoint advertisement.

use super::*;
use crate::cell::bep52_storage::CellBep52StoragePartialSeedV1;

pub const CELL_BEP52_RELEASE_PREPARED_PARTIAL_SOURCE_PROFILE_V1: &str =
    "cell-bep52-release-prepared-partial-source-work-budget-v1";

/// Consumes one existing source owner and retains its original transport/work
/// reservations, operation, absolute deadline, cancellation and refusals.
/// Each private prepared token borrows its exact store and pinned binding.
///
/// The caller completes preparation before publishing endpoint readiness.
/// Preparation opens no socket and reserves no connection. It verifies only
/// the selected original pieces, not a complete payload or durable custody.
/// Newly served pieces are still re-read and verified under this same owner.
/// The borrowed-store adapter makes no additional Send promise; the original
/// source and unprepared partial-source types retain their existing properties.
pub struct CellBep52ReleasePreparedPartialSourceSessionV1<'a> {
    source: CellBep52ReleaseSourceSessionV1<'a>,
    prepared: BTreeMap<usize, CellBep52StoragePartialSeedV1<'a>>,
}

impl<'a> CellBep52ReleasePreparedPartialSourceSessionV1<'a> {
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

    /// Check a nonempty, increasing piece selection before endpoint readiness.
    /// The original owner pays preparation and final CPU accounting, including
    /// failed loads. No token is retained if either observation fails. A second
    /// pending preparation for this member cannot replace its store or pieces.
    pub fn prepare_member(
        &mut self,
        store: &'a CellStoreV1,
        selection: CellBep52PartialMemberV1<'_>,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
    ) -> CellResultV1<()> {
        self.source.work.begin_cpu_scope()?;
        let result = self.prepare_inner(store, selection, expected_plan, expected);
        let final_cpu = self.source.work.finish_cpu_scope();
        let seed = result?;
        final_cpu?;
        self.prepared.insert(selection.member_index, seed);
        Ok(())
    }

    fn prepare_inner(
        &mut self,
        store: &'a CellStoreV1,
        selection: CellBep52PartialMemberV1<'_>,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
    ) -> CellResultV1<CellBep52StoragePartialSeedV1<'a>> {
        self.source.release.current(expected_plan, expected)?;
        self.source.work.checkpoint()?;
        require(
            !self.prepared.contains_key(&selection.member_index),
            "BEP52 release partial member already prepared",
        )?;
        let binding = self
            .source
            .release
            .plan
            .bindings
            .get(selection.member_index)
            .ok_or(CellErrorV1::Invalid("BEP52 release member index"))?;
        CellBep52StoragePartialSeedV1::prepare_metered(
            store,
            binding,
            selection.storage_pieces,
            CellReleaseLimitsV1 {
                max_payload_bytes: binding.manifest().size(),
                max_chunks: binding.manifest().chunks().len() as u64,
                deadline: self.source.release.limits.deadline,
            },
            &mut self.source.release.session,
            &mut self.source.work,
        )
    }

    /// Serve one retained selection without repeating preparation before the
    /// handshake. No alternate store or piece list can be supplied here.
    /// Context/work/connection admission uses this same original owner. Once
    /// admitted, the token is consumed even if wire serving subsequently fails.
    /// A later explicit preparation remains charged to the original budgets.
    pub fn serve_prepared_member(
        &mut self,
        member_index: usize,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
        stream: TcpStream,
        local_peer_id: [u8; 20],
    ) -> CellResultV1<()> {
        self.source.work.begin_cpu_scope()?;
        let result =
            self.serve_prepared_inner(member_index, expected_plan, expected, stream, local_peer_id);
        let final_cpu = self.source.work.finish_cpu_scope();
        match result {
            Ok(()) => final_cpu,
            Err(error) => Err(error),
        }
    }

    fn serve_prepared_inner(
        &mut self,
        member_index: usize,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
        stream: TcpStream,
        local_peer_id: [u8; 20],
    ) -> CellResultV1<()> {
        self.source.release.current(expected_plan, expected)?;
        self.source.work.checkpoint()?;
        require(
            self.prepared.contains_key(&member_index),
            "BEP52 release partial member not prepared or already consumed",
        )?;
        self.source.release.session.connection()?;
        let seed = self
            .prepared
            .remove(&member_index)
            .ok_or(CellErrorV1::Invalid(
                "BEP52 release prepared partial member absent",
            ))?;
        seed.serve_admitted_connection(
            stream,
            local_peer_id,
            &mut self.source.release.session,
            &mut self.source.work,
        )
    }
}
