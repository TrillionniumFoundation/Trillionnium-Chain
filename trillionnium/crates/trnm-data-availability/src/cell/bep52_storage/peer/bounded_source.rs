//! A source-work owner for caller-pinned storage members.
//!
//! This byte-transport scope does not admit a model version or environment.
//! The caller supplies the immutable binding roster and its existing authority
//! pins. Creating another owner is a separate reservation, never a retry.

use std::{
    collections::BTreeSet,
    net::{SocketAddr, TcpStream},
    sync::{atomic::AtomicBool, Arc},
    time::Instant,
};

use super::{CellBep52StorageBindingV2, CellBep52StorageSeedV2, SourceWorkBudget};
use crate::cell::{
    require, CellBep52PeerLimitsV1, CellBep52PeerSessionV1, CellBep52PeerUsageV1,
    CellBep52SourceWorkLimitsV1, CellBep52SourceWorkUsageV1, CellDigestV1, CellErrorV1,
    CellReleaseLimitsV1, CellResultV1, CellStoreV1,
};

pub const CELL_BEP52_STORAGE_ROSTER_SOURCE_PROFILE_V1: &str =
    "cell-bep52-pinned-storage-source-work-v1";

/// Owns one network reservation and one cumulative source-work reservation.
///
/// The roster remains borrowed and immutable for this owner's whole lifetime.
/// No mutable session, mutable work budget, reset or unmetered serving method
/// is exposed. A member change or repeated call retains all charges.
///
/// Preparation and serving use the existing complete source readback, chunk
/// validation and wire implementation. CPU checks remain cooperative and
/// Linux-only. Listener acceptance, waiting and caller work between calls are
/// outside the sampled thread-CPU scopes; the absolute network deadline stays
/// fixed. This owner provides neither a hard CPU/RSS limit nor FinalUse.
pub struct CellBep52StorageRosterSourceSessionV1<'a> {
    bindings: &'a [CellBep52StorageBindingV2],
    session: CellBep52PeerSessionV1,
    work: SourceWorkBudget,
}

impl<'a> CellBep52StorageRosterSourceSessionV1<'a> {
    pub fn new(
        operation_id: CellDigestV1,
        bindings: &'a [CellBep52StorageBindingV2],
        peer_limits: CellBep52PeerLimitsV1,
        work_limits: CellBep52SourceWorkLimitsV1,
    ) -> CellResultV1<Self> {
        // This owner uses the ordinary eight-connection session; it does not
        // borrow the complete-release profile's separate connection allowance.
        require(
            !bindings.is_empty() && bindings.len() <= 8,
            "BEP52 storage source member roster",
        )?;
        let mut members = BTreeSet::new();
        for binding in bindings {
            require(
                members.insert(binding.manifest_id()),
                "BEP52 storage source duplicate member",
            )?;
        }
        Ok(Self {
            bindings,
            session: CellBep52PeerSessionV1::new(operation_id, peer_limits)?,
            work: SourceWorkBudget::new(work_limits)?,
        })
    }

    pub fn operation_id(&self) -> CellDigestV1 {
        self.session.operation_id()
    }

    pub fn deadline(&self) -> Instant {
        self.session.deadline()
    }

    pub fn usage(&self) -> &CellBep52PeerUsageV1 {
        self.session.usage()
    }

    pub fn source_usage(&self) -> &CellBep52SourceWorkUsageV1 {
        self.work.usage()
    }

    pub fn cancellation_handle(&self) -> Arc<AtomicBool> {
        self.session.cancellation_handle()
    }

    /// Recorded network/source refusals. A final CPU-scope refusal is exposed
    /// through the returned error and source usage, not this network list.
    pub fn refusals(&self) -> &[(SocketAddr, String)] {
        self.session.refusals()
    }

    /// Serve one fixed member under both original cumulative reservations.
    ///
    /// `expected_manifest` comes from the caller's existing pinned authority;
    /// its match prevents a mistaken member index from silently selecting a
    /// different roster item. This is a consistency check, not new authority.
    /// An accepted socket is charged before reading source payloads. Errors
    /// retain work and wire charges; a source-work budget refusal stays latched.
    pub fn serve_member(
        &mut self,
        store: &CellStoreV1,
        index: usize,
        expected_manifest: CellDigestV1,
        stream: TcpStream,
        local_peer_id: [u8; 20],
    ) -> CellResultV1<()> {
        self.work.begin_cpu_scope()?;
        let result = self.serve_inner(store, index, expected_manifest, stream, local_peer_id);
        let final_cpu = self.work.finish_cpu_scope();
        match result {
            Ok(()) => final_cpu,
            Err(error) => Err(error),
        }
    }

    fn serve_inner(
        &mut self,
        store: &CellStoreV1,
        index: usize,
        expected_manifest: CellDigestV1,
        stream: TcpStream,
        local_peer_id: [u8; 20],
    ) -> CellResultV1<()> {
        self.session.check(self.session.deadline())?;
        self.work.checkpoint()?;
        let binding = self
            .bindings
            .get(index)
            .ok_or(CellErrorV1::Invalid("BEP52 storage source member index"))?;
        require(
            binding.manifest_id() == expected_manifest,
            "BEP52 storage source expected member",
        )?;
        self.session.connection()?;
        let seed = match CellBep52StorageSeedV2::prepare_metered(
            store,
            binding,
            CellReleaseLimitsV1 {
                max_payload_bytes: binding.manifest().size(),
                max_chunks: binding.manifest().chunks().len() as u64,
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
