//! Explicit normal full-seed service for an independently pinned TCM1 binding.

use super::*;
use crate::cell::CellBep52PeerUsageV1;
use std::sync::{atomic::AtomicBool, Arc};

pub const CELL_BEP52_STORAGE_SOURCE_PROFILE_V1: &str = "cell-bep52-storage-source-work-budget-v1";

/// One existing transport owner plus one declared, cumulative source-work owner.
///
/// The immutable binding must come from the caller's independent content pins.
/// This wrapper needs no model/environment release and grants no currentness,
/// custody lease or execution authority. It consumes the transport owner without
/// replacing its charges, deadline, cancellation handle or refusal history.
/// The existing thread-CPU profile fails closed on unsupported platforms.
pub struct CellBep52StorageSourceSessionV1<'a> {
    binding: &'a CellBep52StorageBindingV2,
    session: CellBep52PeerSessionV1,
    work: SourceWorkBudget,
}

impl<'a> CellBep52StorageSourceSessionV1<'a> {
    pub fn new(
        binding: &'a CellBep52StorageBindingV2,
        session: CellBep52PeerSessionV1,
        limits: CellBep52SourceWorkLimitsV1,
    ) -> CellResultV1<Self> {
        Ok(Self {
            binding,
            session,
            work: SourceWorkBudget::new(limits)?,
        })
    }

    pub fn usage(&self) -> &CellBep52PeerUsageV1 {
        self.session.usage()
    }

    pub fn source_usage(&self) -> &CellBep52SourceWorkUsageV1 {
        self.work.usage()
    }

    pub fn operation_id(&self) -> CellDigestV1 {
        self.session.operation_id()
    }

    pub fn deadline(&self) -> Instant {
        self.session.deadline()
    }

    pub fn cancellation_handle(&self) -> Arc<AtomicBool> {
        self.session.cancellation_handle()
    }

    pub fn refusals(&self) -> &[(SocketAddr, String)] {
        self.session.refusals()
    }

    /// Reserve the accepted connection before reading any source bytes, then
    /// reuse the original metered preparation and serving core. Every call
    /// checks the complete source and retains all network/work charges.
    /// The caller owns listener/accept/wait; no retry receives a new allowance.
    pub fn serve_connection(
        &mut self,
        store: &CellStoreV1,
        stream: TcpStream,
        local_peer_id: [u8; 20],
    ) -> CellResultV1<()> {
        self.work.begin_cpu_scope()?;
        let result = self.serve_inner(store, stream, local_peer_id);
        let final_cpu = self.work.finish_cpu_scope();
        match result {
            Ok(()) => final_cpu,
            Err(error) => Err(error),
        }
    }

    fn serve_inner(
        &mut self,
        store: &CellStoreV1,
        stream: TcpStream,
        local_peer_id: [u8; 20],
    ) -> CellResultV1<()> {
        self.session.check(self.session.deadline())?;
        self.work.checkpoint()?;
        self.session.connection()?;
        let seed = match CellBep52StorageSeedV2::prepare_metered(
            store,
            self.binding,
            CellReleaseLimitsV1 {
                max_payload_bytes: self.binding.manifest().size(),
                max_chunks: self.binding.manifest().chunks().len() as u64,
                deadline: self.session.deadline(),
            },
            &mut self.session,
            &mut self.work,
        ) {
            Ok(seed) => seed,
            Err(error) => {
                self.session
                    .record_connection_refusal(stream.peer_addr().ok(), &error);
                return Err(error);
            }
        };
        seed.serve_admitted_connection_with_work(
            stream,
            local_peer_id,
            &mut self.session,
            Some(&mut self.work),
        )
    }
}
