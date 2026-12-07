//! Explicit parallel member acquisition under the original complete-release owner.

use super::*;
use crate::cell::bep52_storage::{
    fetch_cell_bep52_storage_parallel_v1, CellBep52StorageParallelFetchReportV1,
    CellBep52StorageParallelismV1,
};

pub const CELL_BEP52_RELEASE_PARALLEL_PROFILE_V1: &str = "cell-bep52-release-parallel-data-v1";

/// Caller-selected locations and local scheduling policy; no content authority.
#[derive(Clone, Copy, Debug)]
pub struct CellBep52ReleaseParallelPeersV1<'a> {
    pub endpoints: &'a [SocketAddr],
    pub local_peer_id: [u8; 20],
    pub policy: CellBep52StorageParallelismV1,
}

impl CellBep52ReleaseSessionV2<'_> {
    /// Retains the same operation, original deadline, network allowance and
    /// refusal/cancellation state across members and retries. The independent
    /// current release pin and loader context are checked before any connection.
    pub fn fetch_member_parallel(
        &mut self,
        store: &CellStoreV1,
        index: usize,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
        peers: CellBep52ReleaseParallelPeersV1<'_>,
    ) -> CellResultV1<CellBep52StorageParallelFetchReportV1> {
        self.current(expected_plan, expected)?;
        let binding = self
            .plan
            .bindings
            .get(index)
            .ok_or(CellErrorV1::Invalid("BEP52 release member index"))?;
        fetch_cell_bep52_storage_parallel_v1(
            store,
            binding,
            peers.endpoints,
            peers.local_peer_id,
            peers.policy,
            &mut self.session,
        )
    }
}
