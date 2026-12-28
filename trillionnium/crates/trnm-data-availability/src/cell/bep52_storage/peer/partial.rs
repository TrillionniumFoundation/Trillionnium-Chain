//! Explicit partial custody at whole original storage-piece boundaries.
//!
//! This is not a complete-seed constructor. The complete manifest, context and
//! CBM2 mapping are independently pinned by the release owner. Only the selected
//! actual local pieces are read back; their presence makes no full-payload or
//! durable-availability claim. Every later source-piece load is checked again.

use super::*;
use crate::cell::bep52_storage::{check_pins, check_read_limits};

/// Only the metered complete-release partial-source owner can construct this
/// short-lived observation. It is never exposed as a complete seed or receipt.
pub(in crate::cell) struct CellBep52StoragePartialSeedV1<'a> {
    store: &'a CellStoreV1,
    binding: &'a CellBep52StorageBindingV2,
    pieces: Vec<u32>,
}

#[cfg(all(test, target_os = "linux"))]
mod tests;

impl<'a> CellBep52StoragePartialSeedV1<'a> {
    pub(in crate::cell) fn prepare_metered(
        store: &'a CellStoreV1,
        binding: &'a CellBep52StorageBindingV2,
        pieces: &[u32],
        limits: CellReleaseLimitsV1,
        session: &mut CellBep52PeerSessionV1,
        work: &mut SourceWorkBudget,
    ) -> CellResultV1<Self> {
        session.check(session.deadline())?;
        work.checkpoint()?;
        let manifest = binding.manifest();
        check_pins(manifest, binding.manifest_id(), manifest.context())?;
        check_read_limits(manifest, limits)?;
        require(
            !pieces.is_empty()
                && pieces.len() <= manifest.chunks().len()
                && pieces.windows(2).all(|pair| pair[0] < pair[1])
                && pieces
                    .last()
                    .is_some_and(|index| (*index as usize) < manifest.chunks().len()),
            "BEP52 partial source canonical piece selection",
        )?;
        let width = subtree_width(manifest);
        for &index in pieces {
            session.check(session.deadline())?;
            let expected = &manifest.chunks()[index as usize];
            // Reserve before touching the CAS, including on a missing load.
            // No complete-payload hash is represented by this partial check.
            work.chunk(expected.size, width, false)?;
            let bytes = store
                .chunk_with_deadline(expected.sha256, Some(limits.deadline))?
                .ok_or(CellErrorV1::Unavailable)?;
            binding.verify_storage_chunk_until(index, &bytes, Some(limits.deadline))?;
            work.checkpoint()?;
            session.check(session.deadline())?;
        }
        check_deadline(limits.deadline)?;
        Ok(Self {
            store,
            binding,
            pieces: pieces.to_vec(),
        })
    }

    pub(in crate::cell) fn serve_admitted_connection(
        &self,
        stream: TcpStream,
        local_peer_id: [u8; 20],
        session: &mut CellBep52PeerSessionV1,
        work: &mut SourceWorkBudget,
    ) -> CellResultV1<()> {
        StorageSourceView {
            store: self.store,
            binding: self.binding,
            pieces: Some(&self.pieces),
        }
        .serve_admitted_connection_with_work(stream, local_peer_id, session, Some(work))
    }
}
