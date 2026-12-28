//! A bounded local-file pack path using the existing FULL batch transaction.

use std::{fs::File, io::Read, path::Path, time::Instant};

use sha2::{Digest, Sha256};

use super::{
    check_data_deadline, require, CellChunkV1, CellContextV1, CellManifestV1, CellResultV1,
    CellStoreV1, MAX_CELL_BYTES, MAX_CHUNK_BYTES, MAX_CHUNK_COMMIT_BATCH,
};

impl CellStoreV1 {
    /// Pack a regular local file in groups of at most eight complete chunks.
    ///
    /// The original `pack_file` entry is unchanged. Successful manifest bytes,
    /// chunk identities and ordered payload verification use the same format.
    /// File reads and construction of each bounded group happen before the
    /// existing batch entry verifies every member and takes its writer permit.
    /// At most `8 * MAX_CHUNK_BYTES` payload bytes are retained for a group;
    /// manifest metadata and SQLite/pager memory are additional allocations.
    ///
    /// Caller deadline is at most 60 seconds away, as in the current 16-KiB
    /// bounded pack owner. Every group and manifest use that same deadline.
    /// The existing writer may shorten it to its five-second allowance; it
    /// never extends this caller interval. Blocking filesystem/SQLite calls
    /// remain cooperative and require the caller's existing outer time bound.
    ///
    /// A failed group rolls back as a group. Previously committed groups can
    /// remain without a manifest, and final-manifest failure can leave all
    /// chunks. This is not whole-file atomicity or the old per-chunk failure
    /// prefix. No partially packed file is reported as a successful manifest.
    pub fn pack_file_batched_with_deadline(
        &self,
        path: &Path,
        context: CellContextV1,
        chunk_bytes: u32,
        deadline: Instant,
    ) -> CellResultV1<CellManifestV1> {
        check_data_deadline(Some(deadline))?;
        // Match the currently qualified bounded pack owner's maximum interval.
        // Original group/deadline and transaction semantics remain unchanged.
        require(
            deadline.saturating_duration_since(Instant::now())
                <= std::time::Duration::from_secs(60),
            "batch pack remaining deadline",
        )?;
        context.validate()?;
        require(
            (16_384..=MAX_CHUNK_BYTES).contains(&chunk_bytes) && chunk_bytes.is_power_of_two(),
            "chunk size",
        )?;
        let mut file = File::open(path)?;
        let metadata = file.metadata()?;
        require(
            metadata.is_file() && (1..=MAX_CELL_BYTES).contains(&metadata.len()),
            "input file size/type",
        )?;
        require(
            metadata.len().div_ceil(u64::from(chunk_bytes)) <= 16_384,
            "chunk count",
        )?;
        check_data_deadline(Some(deadline))?;
        let mut total = 0_u64;
        let mut full = Sha256::new();
        let mut chunks = Vec::new();
        while total < metadata.len() {
            let mut batch = Vec::with_capacity(MAX_CHUNK_COMMIT_BATCH);
            while batch.len() < MAX_CHUNK_COMMIT_BATCH && total < metadata.len() {
                check_data_deadline(Some(deadline))?;
                let count = (metadata.len() - total).min(u64::from(chunk_bytes)) as usize;
                let mut bytes = vec![0; count];
                file.read_exact(&mut bytes)?;
                check_data_deadline(Some(deadline))?;
                let chunk = CellChunkV1 {
                    size: count as u32,
                    sha256: Sha256::digest(&bytes).into(),
                };
                full.update(&bytes);
                check_data_deadline(Some(deadline))?;
                total += count as u64;
                batch.push((chunk, bytes));
            }
            let received: Vec<_> = batch
                .iter()
                .map(|(chunk, bytes)| (chunk, bytes.as_slice()))
                .collect();
            self.put_chunk_batch_with_deadline(&received, Some(deadline))?;
            drop(received);
            chunks.extend(batch.into_iter().map(|(chunk, _)| chunk));
        }
        check_data_deadline(Some(deadline))?;
        require(file.read(&mut [0; 1])? == 0, "input grew during pack")?;
        check_data_deadline(Some(deadline))?;
        let manifest =
            CellManifestV1::new(context, total, full.finalize().into(), chunk_bytes, chunks)?;
        let stored =
            self.put_manifest_with_deadline(manifest.id(), &manifest.encode(), Some(deadline))?;
        check_data_deadline(Some(deadline))?;
        Ok(stored)
    }
}
