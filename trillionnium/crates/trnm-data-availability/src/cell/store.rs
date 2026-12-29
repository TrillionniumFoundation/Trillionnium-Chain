use std::{
    fs::{self, File, OpenOptions},
    io::{Read, Write},
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
    time::Instant,
};

use rusqlite::{params, Connection, OpenFlags, OptionalExtension};
use sha2::{Digest, Sha256};

use super::{
    manifest::MAX_MANIFEST_BYTES, require, CellChunkV1, CellContextV1, CellDigestV1, CellErrorV1,
    CellManifestV1, CellReleaseManifestV1, CellResultV1, MAX_CELL_BYTES, MAX_CHUNK_BYTES,
};

// Bounds on queued CRS1 wires plus their manifest bytes, independent of
// the original source chunk limit. A larger individual word stays on the
// existing one-word path.
use super::erasure::CELL_RS46_TOTAL_SHARDS_V1;
pub(super) const MAX_CODEWORD_CELLS: usize = 8 * CELL_RS46_TOTAL_SHARDS_V1;
// The larger cold-only window shares the one MiB header + payload
// limit. Retain the original eight-word subwindows as the fallback.
pub(super) const MAX_COLD_CELLS: usize = 4 * MAX_CODEWORD_CELLS;
pub(super) const MAX_CODEWORD_BYTES: usize = 1 << 20;

static OUTPUT_SEQUENCE: AtomicU64 = AtomicU64::new(0);

mod discard;

#[cfg(test)]
#[path = "cache_manifest_chunk_batch_tests.rs"]
mod manifest_chunk_batch_tests;
#[cfg(test)]
#[path = "cache_wal_tests.rs"]
mod wal_tests;
// One short FULL transaction retains at most 32 MiB of already received bytes.
// The caller must collect the batch before taking the SQLite writer lock.
pub(super) const MAX_CHUNK_COMMIT_BATCH: usize = 8;

/// One release owner's finite verification reservation. Shared chunks count
/// once per member reference because full payload verification reads them again.
/// Filesystem calls are cooperative and cannot be interrupted by the deadline.
#[derive(Clone, Copy, Debug)]
pub struct CellReleaseLimitsV1 {
    pub max_payload_bytes: u64,
    pub max_chunks: u64,
    pub deadline: Instant,
}

/// A separate, disposable byte cache; never a ledger or release authority.
pub struct CellStoreV1 {
    connection: Connection,
    read_only: bool,
    pub(super) config: super::CellCacheConfigV4,
    pub(super) path: PathBuf,
    writer_identity: Option<File>,
}

impl CellStoreV1 {
    pub fn open(path: &Path, config: super::CellCacheConfigV4) -> CellResultV1<Self> {
        config.validate()?;
        let deadline = Instant::now() + super::cache_wal::WRITER_BUDGET;
        let (path, identity) = super::cache_wal::writer_identity(path)?;
        let permit = super::cache_wal::acquire(&identity, deadline)?;
        super::cache_wal::check_sidecars(&path, config)?;
        let connection = Connection::open_with_flags(
            &path,
            OpenFlags::SQLITE_OPEN_READ_WRITE
                | OpenFlags::SQLITE_OPEN_CREATE
                | OpenFlags::SQLITE_OPEN_NOFOLLOW,
        )?;
        // A PRAGMA setter may query and reject the cold schema. Prevent its
        // error-path connection drop from checkpointing unvalidated WAL pages.
        super::cache_wal::prevent_close_checkpoint(&connection)?;
        connection.busy_timeout(super::cache_wal::remaining(deadline)?)?;
        connection.pragma_update(None, "trusted_schema", false)?;
        super::cache_wal::configure(&connection)?;
        let application: i64 =
            connection.pragma_query_value(None, "application_id", |r| r.get(0))?;
        let version: i64 = connection.pragma_query_value(None, "user_version", |r| r.get(0))?;
        let fresh = application == 0 && version == 0;
        if !fresh {
            require(
                application == super::cache_budget::APPLICATION_ID && version == 4,
                "cache namespace",
            )?;
            // Reject changed schema/configuration/counters before a checkpoint
            // could copy externally corrupted WAL pages into the main image.
            super::cache_budget::open(&connection, Some(config), false)?;
            super::cache_wal::checkpoint_zero(&connection, &path)?;
            connection.busy_timeout(super::cache_wal::remaining(deadline)?)?;
        }
        super::cache_budget::open(&connection, Some(config), true)?;
        connection.pragma_update(None, "journal_mode", "WAL")?;
        super::cache_wal::checkpoint_zero(&connection, &path)?;
        super::cache_wal::check_sidecars(&path, config)?;
        drop(permit);
        Ok(Self {
            connection,
            read_only: false,
            config,
            path,
            writer_identity: Some(identity),
        })
    }

    /// Existing disposable cache only; serving never creates or repairs a DB.
    pub fn open_read_only(path: &Path) -> CellResultV1<Self> {
        super::cache_wal::check_path(path)?;
        let connection = Connection::open_with_flags(
            path,
            OpenFlags::SQLITE_OPEN_READ_ONLY | OpenFlags::SQLITE_OPEN_NOFOLLOW,
        )?;
        super::cache_wal::prevent_close_checkpoint(&connection)?;
        connection.busy_timeout(std::time::Duration::ZERO)?;
        connection.pragma_update(None, "trusted_schema", false)?;
        super::cache_budget::open(&connection, None, false)?;
        let config = super::cache_budget::config(&connection)?;
        super::cache_wal::check_sidecars(path, config)?;
        Ok(Self {
            connection,
            read_only: true,
            config,
            path: path.to_owned(),
            writer_identity: None,
        })
    }

    #[cfg(test)]
    fn write<T>(&self, operation: impl FnOnce(&Connection) -> CellResultV1<T>) -> CellResultV1<T> {
        self.write_with_deadline(None, operation)
    }

    /// Network callers keep their original absolute deadline through local
    /// contention and publication. Standalone cache APIs retain their original
    /// five-second writer allowance. Blocking filesystem/SQLite calls remain
    /// cooperative; an observed expiry before COMMIT rolls back this batch.
    fn write_with_deadline<T>(
        &self,
        caller_deadline: Option<Instant>,
        operation: impl FnOnce(&Connection) -> CellResultV1<T>,
    ) -> CellResultV1<T> {
        let identity = self
            .writer_identity
            .as_ref()
            .ok_or(CellErrorV1::Invalid("read-only cache"))?;
        let writer_deadline = Instant::now() + super::cache_wal::WRITER_BUDGET;
        let deadline = caller_deadline.map_or(writer_deadline, |end| end.min(writer_deadline));
        super::cache_wal::remaining(deadline)?;
        let _permit = super::cache_wal::acquire(identity, deadline)?;
        // A lock released at expiry must not admit a late local write.
        super::cache_wal::remaining(deadline)?;
        super::cache_wal::check_path(&self.path)?;
        super::cache_wal::check_sidecars(&self.path, self.config)?;
        if caller_deadline.is_some() {
            // Do not inherit a previous standalone write's five-second SQLite
            // busy handler while reasserting the pager/checkpoint policy.
            self.connection.busy_timeout(std::time::Duration::ZERO)?;
        }
        super::cache_wal::configure(&self.connection)?;
        super::cache_wal::checkpoint_zero(&self.connection, &self.path)?;
        self.connection
            .busy_timeout(super::cache_wal::remaining(deadline)?)?;
        let transaction = rusqlite::Transaction::new_unchecked(
            &self.connection,
            rusqlite::TransactionBehavior::Immediate,
        )?;
        let value = operation(&transaction)?;
        if caller_deadline.is_some() {
            super::cache_wal::remaining(deadline)?;
        }
        transaction.commit()?;
        super::cache_wal::check_sidecars(&self.path, self.config)?;
        Ok(value)
    }

    pub fn cache_usage(&self) -> CellResultV1<super::CellCacheUsageV2> {
        let transaction = rusqlite::Transaction::new_unchecked(
            &self.connection,
            rusqlite::TransactionBehavior::Deferred,
        )?;
        let usage = super::cache_budget::audit(&transaction, None)?;
        transaction.commit()?;
        Ok(usage)
    }

    pub fn put_manifest(&self, pinned: CellDigestV1, wire: &[u8]) -> CellResultV1<CellManifestV1> {
        self.put_manifest_with_deadline(pinned, wire, None)
    }

    pub(super) fn put_manifest_with_deadline(
        &self,
        pinned: CellDigestV1,
        wire: &[u8],
        deadline: Option<Instant>,
    ) -> CellResultV1<CellManifestV1> {
        check_data_deadline(deadline)?;
        let manifest = CellManifestV1::decode(wire)?;
        require(manifest.id() == pinned, "manifest digest")?;
        check_data_deadline(deadline)?;
        self.write_with_deadline(deadline, |connection| {
            connection.execute(
                "INSERT INTO cell_manifests_v1(id, wire) VALUES (?1, ?2)
             ON CONFLICT(id) DO UPDATE SET wire = excluded.wire",
                params![pinned.as_slice(), wire],
            )?;
            Ok(())
        })?;
        Ok(manifest)
    }

    pub fn manifest(&self, pinned: CellDigestV1) -> CellResultV1<Option<CellManifestV1>> {
        self.manifest_with_deadline(pinned, None)
    }

    pub(super) fn manifest_with_deadline(
        &self,
        pinned: CellDigestV1,
        deadline: Option<Instant>,
    ) -> CellResultV1<Option<CellManifestV1>> {
        check_data_deadline(deadline)?;
        let wire: Option<Option<Vec<u8>>> = self
            .connection
            .query_row(
                "SELECT CASE WHEN length(wire) <= ?2 THEN wire ELSE NULL END
             FROM cell_manifests_v1 WHERE id = ?1",
                params![pinned.as_slice(), MAX_MANIFEST_BYTES as i64],
                |r| r.get(0),
            )
            .optional()?;
        check_data_deadline(deadline)?;
        match wire {
            None => Ok(None),
            Some(None) => Err(CellErrorV1::Invalid("cached manifest length")),
            Some(Some(bytes)) => {
                let manifest = CellManifestV1::decode(&bytes)?;
                require(manifest.id() == pinned, "cached manifest digest")?;
                check_data_deadline(deadline)?;
                Ok(Some(manifest))
            }
        }
    }

    pub fn put_chunk(&self, expected: &CellChunkV1, bytes: &[u8]) -> CellResultV1<()> {
        self.put_chunk_with_deadline(expected, bytes, None)
    }

    pub(super) fn put_chunk_with_deadline(
        &self,
        expected: &CellChunkV1,
        bytes: &[u8],
        deadline: Option<Instant>,
    ) -> CellResultV1<()> {
        verify_chunk_with_deadline(expected, bytes, deadline)?;
        self.write_with_deadline(deadline, |connection| {
            connection.execute(
                "INSERT INTO cell_chunks_v1(hash, bytes) VALUES (?1, ?2)
             ON CONFLICT(hash) DO UPDATE SET bytes = excluded.bytes",
                params![expected.sha256.as_slice(), bytes],
            )?;
            Ok(())
        })
    }

    /// Availability is only a scheduling hint. Matching lengths never replace
    /// the full hash checks on actual reads or final payload verification.
    pub(super) fn chunk_present(&self, expected: &CellChunkV1) -> CellResultV1<bool> {
        Ok(self
            .connection
            .query_row(
                "SELECT length(bytes) = ?2 FROM cell_chunks_v1 WHERE hash = ?1",
                params![expected.sha256.as_slice(), expected.size],
                |row| row.get(0),
            )
            .optional()?
            .unwrap_or(false))
    }

    #[cfg(test)]
    pub(super) fn put_chunk_batch(&self, chunks: &[(&CellChunkV1, &[u8])]) -> CellResultV1<()> {
        self.put_chunk_batch_with_deadline(chunks, None)
    }

    pub(super) fn put_chunk_batch_with_deadline(
        &self,
        chunks: &[(&CellChunkV1, &[u8])],
        deadline: Option<Instant>,
    ) -> CellResultV1<()> {
        self.write_chunk_batch(chunks, None, deadline)
    }

    /// Install the verified manifest and its first contiguous payload batch
    /// together. The ordinary cache writer still owns admission and COMMIT.
    pub(super) fn put_retained_prefix_with_deadline(
        &self,
        manifest: &CellManifestV1,
        chunks: &[(&CellChunkV1, &[u8])],
        deadline: Instant,
    ) -> CellResultV1<()> {
        self.write_chunk_batch(chunks, Some(manifest), Some(deadline))
    }

    fn write_chunk_batch(
        &self,
        chunks: &[(&CellChunkV1, &[u8])],
        prefix: Option<&CellManifestV1>,
        deadline: Option<Instant>,
    ) -> CellResultV1<()> {
        require(
            !chunks.is_empty() && chunks.len() <= MAX_CHUNK_COMMIT_BATCH,
            "chunk commit batch bound",
        )?;
        self.commit_received_chunks(chunks, prefix, deadline)
    }

    // Only the retained-plan owner may opt into this scheduling hint.
    // The writer's existing pager limit and quota triggers decide admission.
    pub(super) fn fits_plan_source(
        &self,
        manifest: &CellManifestV1,
        deadline: Instant,
    ) -> CellResultV1<bool> {
        check_data_deadline(Some(deadline))?;
        let n = manifest.chunks().len();
        if !(MAX_CHUNK_COMMIT_BATCH + 1..=128).contains(&n)
            || manifest.size() > 2 << 20
            || self.config.max_database_bytes < 8 << 20
        {
            return Ok(false);
        }
        let need = manifest.size() + manifest.encode().len() as u64 + 32 * (1 + n as u64);
        let fits = self.connection.query_row(
            "SELECT max_chunks - chunk_rows >= ?1 AND max_manifests > manifest_rows
                AND max_bytes - used_bytes >= ?2 FROM cell_cache_quota_v4 WHERE singleton = 1",
            params![n as u64, need],
            |row| row.get(0),
        )?;
        check_data_deadline(Some(deadline))?;
        Ok(fits)
    }

    // One complete, verified original of at most 2 MiB. No external reads
    // occur in the transaction. Never retry a failed commit inside this call.
    pub(super) fn put_plan_source(
        &self,
        manifest: &CellManifestV1,
        chunks: &[(&CellChunkV1, &[u8])],
        deadline: Instant,
    ) -> CellResultV1<()> {
        check_data_deadline(Some(deadline))?;
        require(
            (MAX_CHUNK_COMMIT_BATCH + 1..=128).contains(&chunks.len())
                && chunks.len() == manifest.chunks().len()
                && manifest.size() <= 2 << 20,
            "complete retained plan source bounds",
        )?;
        let mut digest = Sha256::new();
        let mut total = 0_u64;
        for ((member, bytes), expected) in chunks.iter().zip(manifest.chunks()) {
            check_data_deadline(Some(deadline))?;
            require(
                *member == expected && bytes.len() == expected.size as usize,
                "complete retained plan source member",
            )?;
            total += bytes.len() as u64;
            require(
                total <= manifest.size(),
                "complete retained plan source length",
            )?;
            digest.update(bytes);
        }
        require(
            total == manifest.size()
                && CellDigestV1::from(digest.finalize()) == manifest.payload_sha256(),
            "complete retained plan source digest",
        )?;
        self.commit_received_chunks(chunks, Some(manifest), Some(deadline))
    }

    fn commit_received_chunks(
        &self,
        chunks: &[(&CellChunkV1, &[u8])],
        prefix: Option<&CellManifestV1>,
        deadline: Option<Instant>,
    ) -> CellResultV1<()> {
        // Reject a malformed member before changing even the first cache row.
        for (expected, bytes) in chunks {
            verify_chunk_with_deadline(expected, bytes, deadline)?;
        }
        let staged = if let Some(manifest) = prefix {
            check_data_deadline(deadline)?;
            let pin = manifest.id();
            let wire = manifest.encode();
            let decoded = CellManifestV1::decode(&wire)?;
            require(decoded.id() == pin, "manifest digest")?;
            let ordered = chunks.iter().map(|(expected, _)| *expected);
            require(
                ordered.eq(decoded.chunks().iter().take(chunks.len())),
                "retained manifest chunk prefix",
            )?;
            // Both paths count the manifest against the original byte ceiling.
            let payload: usize = chunks.iter().map(|(_, bytes)| bytes.len()).sum();
            require(
                wire.len() + payload <= MAX_CHUNK_COMMIT_BATCH * MAX_CHUNK_BYTES as usize,
                "retained cache batch bytes",
            )?;
            check_data_deadline(deadline)?;
            Some((pin, wire))
        } else {
            None
        };
        self.write_with_deadline(deadline, |transaction| {
            if let Some((pin, wire)) = &staged {
                require(
                    transaction.execute(
                        "INSERT INTO cell_manifests_v1(id, wire) VALUES (?1, ?2)
                         ON CONFLICT(id) DO UPDATE SET wire = excluded.wire",
                        params![pin.as_slice(), wire.as_slice()],
                    )? == 1,
                    "cache manifest write",
                )?;
            }
            {
                let mut statement = transaction.prepare_cached(
                    "INSERT INTO cell_chunks_v1(hash, bytes) VALUES (?1, ?2)
                 ON CONFLICT(hash) DO UPDATE SET bytes = excluded.bytes",
                )?;
                for (expected, bytes) in chunks {
                    check_data_deadline(deadline)?;
                    require(
                        statement.execute(params![expected.sha256.as_slice(), bytes])? == 1,
                        "cache chunk write",
                    )?;
                }
            }
            // synchronous=FULL is unchanged. No network operation or wait occurs
            // inside this transaction; a failure rolls back this batch only.
            Ok(())
        })
    }

    /// Stage complete one-chunk manifests under the caller's absolute deadline.
    /// Both internal batch entry points share the same prevalidation and FULL
    /// transaction, including the combined wire/payload and quota bounds.
    pub(super) fn put_single_chunk_manifests_with_deadline(
        &self,
        entries: &[(CellDigestV1, &[u8], &[u8])],
        deadline: Instant,
    ) -> CellResultV1<()> {
        self.put_manifest_chunk_batch_with_deadline(entries, Some(deadline))
    }

    fn checked_single_chunk_cells(
        cells: &[(CellDigestV1, &[u8], &[u8])],
        deadline: Option<Instant>,
    ) -> CellResultV1<Vec<CellManifestV1>> {
        check_data_deadline(deadline)?;
        require(
            !cells.is_empty() && cells.len() <= MAX_CHUNK_COMMIT_BATCH,
            "manifest chunk commit batch bound",
        )?;
        let bytes = cells
            .iter()
            .try_fold(0_usize, |total, (_, wire, payload)| {
                total
                    .checked_add(wire.len())
                    .and_then(|total| total.checked_add(payload.len()))
                    .ok_or(CellErrorV1::Invalid("manifest chunk commit batch bytes"))
            })?;
        require(
            bytes <= MAX_CHUNK_COMMIT_BATCH * MAX_CHUNK_BYTES as usize,
            "manifest chunk commit batch bytes",
        )?;
        let mut manifests = Vec::with_capacity(cells.len());
        for (pinned, wire, payload) in cells {
            check_data_deadline(deadline)?;
            let manifest = CellManifestV1::decode(wire)?;
            require(manifest.id() == *pinned, "manifest digest")?;
            require(
                manifest.chunks().len() == 1
                    && manifest.payload_sha256() == manifest.chunks()[0].sha256,
                "single-chunk manifest payload",
            )?;
            verify_chunk_with_deadline(&manifest.chunks()[0], payload, deadline)?;
            manifests.push(manifest);
        }
        Ok(manifests)
    }

    /// Keep all CRP1 prefix checks on one read-only cache generation.
    /// The caller finishes the arena reads first and drops the view before
    /// rechecking the catalog. No write-capable connection is admitted here.
    pub(super) fn codeword_snapshot(
        &self,
        deadline: Instant,
    ) -> CellResultV1<rusqlite::Transaction<'_>> {
        check_data_deadline(Some(deadline))?;
        require(
            self.read_only,
            "codeword observation requires read-only cache",
        )?;
        Ok(rusqlite::Transaction::new_unchecked(
            &self.connection,
            rusqlite::TransactionBehavior::Deferred,
        )?)
    }

    pub(super) fn cached_codeword_matches(
        &self,
        entries: &[(CellDigestV1, &[u8], &[u8])],
        deadline: Instant,
    ) -> CellResultV1<bool> {
        check_data_deadline(Some(deadline))?;
        require(
            self.read_only && !self.connection.is_autocommit(),
            "codeword observation needs active read-only snapshot",
        )?;
        let manifests = Self::checked_single_chunk_cells(entries, Some(deadline))?;
        for ((pinned, wire, payload), manifest) in entries.iter().zip(manifests) {
            check_data_deadline(Some(deadline))?;
            let Some(current) = self.manifest_with_deadline(*pinned, Some(deadline))? else {
                return Ok(false);
            };
            require(
                current == manifest && current.encode().as_slice() == *wire,
                "codeword cache manifest changed",
            )?;
            let hash = manifest.chunks()[0].sha256;
            let Some(bytes) = self.chunk_with_deadline(hash, Some(deadline))? else {
                return Ok(false);
            };
            require(
                bytes.as_slice() == *payload,
                "codeword cache payload changed",
            )?;
        }
        check_data_deadline(Some(deadline))?;
        Ok(true)
    }

    /// Verify the supplied complete originals or the final CRP1 union in a
    /// single admitted IMMEDIATE transaction. No payload staging, cache repair,
    /// catalog access or RS encoding is performed while holding the writer.
    /// A slow full scan can still fail under the original local writer cap.
    pub(super) fn verify_resume_cache<'a>(
        &self,
        manifests: impl Iterator<Item = &'a CellManifestV1>,
        deadline: Instant,
    ) -> CellResultV1<()> {
        let until = deadline.min(Instant::now() + super::cache_wal::WRITER_BUDGET);
        self.write_with_deadline(Some(until), |transaction| {
            let mut manifest_present = transaction.prepare_cached(
                "SELECT EXISTS(SELECT 1 FROM cell_manifests_v1 WHERE id = ?1 AND wire = ?2)",
            )?;
            let mut read = transaction.prepare_cached(
                "SELECT CASE WHEN length(bytes) = ?2 THEN bytes END
                 FROM cell_chunks_v1 WHERE hash = ?1",
            )?;
            for manifest in manifests {
                super::cache_wal::remaining(until)?;
                manifest.validate()?;
                let present: bool = manifest_present.query_row(
                    params![manifest.id().as_slice(), manifest.encode()],
                    |row| row.get(0),
                )?;
                if !present {
                    return Err(CellErrorV1::Unavailable);
                }
                let mut full = PayloadDigest::new(manifest);
                let mut total = 0_u64;
                for expected in manifest.chunks() {
                    super::cache_wal::remaining(until)?;
                    let bytes: Vec<u8> = read
                        .query_row(
                            params![expected.sha256.as_slice(), i64::from(expected.size)],
                            |row| row.get::<_, Option<Vec<u8>>>(0),
                        )
                        .optional()?
                        .flatten()
                        .ok_or(CellErrorV1::Unavailable)?;
                    verify_chunk_with_deadline(expected, &bytes, Some(until))?;
                    full.add_verified(expected, &bytes);
                    total += bytes.len() as u64;
                }
                require(
                    total == manifest.size() && full.matches(manifest.payload_sha256()),
                    "complete payload digest",
                )?;
            }
            super::cache_wal::remaining(until)?;
            Ok(())
        })
    }

    #[cfg(test)]
    pub(super) fn resume_test_changes(&self) -> CellResultV1<i64> {
        Ok(self
            .connection
            .query_row("SELECT total_changes()", [], |row| row.get(0))?)
    }

    pub(super) fn resume_codeword(
        &self,
        cells: &[(CellDigestV1, &[u8], &[u8])],
        deadline: Instant,
    ) -> CellResultV1<bool> {
        require(cells.len() == 6, "resume requires one complete codeword")?;
        self.stage_single_chunk_cells::<true>(cells, Some(deadline))
    }

    /// Atomically cache a bounded set of complete single-chunk cells. All
    /// manifest pins and full payloads are checked before taking the writer
    /// permit; a later member or quota failure cannot publish a prefix.
    pub(super) fn put_manifest_chunk_batch_with_deadline(
        &self,
        cells: &[(CellDigestV1, &[u8], &[u8])],
        deadline: Option<Instant>,
    ) -> CellResultV1<()> {
        self.stage_single_chunk_cells::<false>(cells, deadline)
            .map(|_| ())
    }

    fn stage_single_chunk_cells<const REUSE: bool>(
        &self,
        cells: &[(CellDigestV1, &[u8], &[u8])],
        deadline: Option<Instant>,
    ) -> CellResultV1<bool> {
        let manifests = Self::checked_single_chunk_cells(cells, deadline)?;
        self.write_checked_cells::<REUSE>(cells, &manifests, deadline)
    }

    // Scheduling hint only. Quota triggers remain authoritative on each
    // write. Charge two 32-byte keys per cell, assuming no cache hits.
    pub(super) fn has_codeword_headroom(
        &self,
        rows: usize,
        bytes: usize,
        deadline: Instant,
    ) -> CellResultV1<bool> {
        check_data_deadline(Some(deadline))?;
        require(
            rows <= MAX_COLD_CELLS && bytes <= MAX_CODEWORD_BYTES,
            "codeword headroom bounds",
        )?;
        let fits = self.connection.query_row(
            "SELECT max_chunks - chunk_rows >= ?1 AND max_manifests - manifest_rows >= ?1
                AND max_bytes - used_bytes >= ?2 FROM cell_cache_quota_v4 WHERE singleton = 1",
            params![rows as u64, (bytes + rows * 64) as u64],
            |row| row.get(0),
        )?;
        check_data_deadline(Some(deadline))?;
        Ok(fits)
    }

    // Independent of the existing maximum of eight source chunks. Only
    // already received, complete six-shard groups enter this local CAS path.
    pub(super) fn put_small_codewords(
        &self,
        cells: &[(CellDigestV1, &[u8], &[u8])],
        deadline: Instant,
    ) -> CellResultV1<()> {
        check_data_deadline(Some(deadline))?;
        require(cells.len() <= MAX_CODEWORD_CELLS, "codeword window groups")?;
        self.put_cold_codewords(cells, deadline)
    }

    pub(super) fn put_cold_codewords(
        &self,
        cells: &[(CellDigestV1, &[u8], &[u8])],
        deadline: Instant,
    ) -> CellResultV1<()> {
        check_data_deadline(Some(deadline))?;
        require(
            !cells.is_empty()
                && cells.len() <= MAX_COLD_CELLS
                && cells.len().is_multiple_of(CELL_RS46_TOTAL_SHARDS_V1),
            "codeword window groups",
        )?;
        let bytes = cells
            .iter()
            .try_fold(0_usize, |n, (_, manifest, payload)| {
                n.checked_add(manifest.len())
                    .and_then(|v| v.checked_add(payload.len()))
                    .ok_or(CellErrorV1::Invalid("codeword window overflow"))
            })?;
        require(bytes <= MAX_CODEWORD_BYTES, "codeword window bytes")?;
        let mut manifests = Vec::with_capacity(cells.len());
        for word in cells.chunks_exact(CELL_RS46_TOTAL_SHARDS_V1) {
            manifests.extend(Self::checked_single_chunk_cells(word, Some(deadline))?);
        }
        self.write_checked_cells::<false>(cells, &manifests, Some(deadline))
            .map(|_| ())
    }

    fn write_checked_cells<const REUSE: bool>(
        &self,
        cells: &[(CellDigestV1, &[u8], &[u8])],
        manifests: &[CellManifestV1],
        deadline: Option<Instant>,
    ) -> CellResultV1<bool> {
        require(cells.len() == manifests.len(), "checked cache cell count")?;
        self.write_with_deadline(deadline, |transaction| {
            if REUSE {
                let mut equal = transaction.prepare_cached(
                    "SELECT EXISTS(SELECT 1 FROM cell_manifests_v1 AS m, cell_chunks_v1 AS c
                     WHERE m.id = ?1 AND c.hash = ?2 AND m.wire = ?3 AND c.bytes = ?4)",
                )?;
                let mut all = true;
                for ((pinned, wire, payload), manifest) in cells.iter().zip(manifests) {
                    check_data_deadline(deadline)?;
                    let same: bool = equal.query_row(
                        params![
                            pinned.as_slice(),
                            manifest.chunks()[0].sha256.as_slice(),
                            wire,
                            payload,
                        ],
                        |row| row.get(0),
                    )?;
                    all &= same;
                    check_data_deadline(deadline)?;
                }
                if all {
                    return Ok(true);
                }
                // Drop the reader, retain the same transaction and replace
                // the whole six-slot group through the ordinary batch body.
            }
            let mut write_manifest = transaction.prepare_cached(
                "INSERT INTO cell_manifests_v1(id, wire) VALUES (?1, ?2)
                 ON CONFLICT(id) DO UPDATE SET wire = excluded.wire",
            )?;
            let mut write_chunk = transaction.prepare_cached(
                "INSERT INTO cell_chunks_v1(hash, bytes) VALUES (?1, ?2)
                 ON CONFLICT(hash) DO UPDATE SET bytes = excluded.bytes",
            )?;
            for ((pinned, wire, payload), manifest) in cells.iter().zip(manifests) {
                check_data_deadline(deadline)?;
                require(
                    write_manifest.execute(params![pinned.as_slice(), wire])? == 1,
                    "cache manifest write",
                )?;
                require(
                    write_chunk
                        .execute(params![manifest.chunks()[0].sha256.as_slice(), payload])?
                        == 1,
                    "cache chunk write",
                )?;
            }
            // The existing two-table quota triggers and FULL pager are retained.
            // The shared writer retains the original five-second cap, checks
            // the caller's absolute deadline before COMMIT and does not wait
            // for network or payload construction while holding the writer.
            Ok(false)
        })
    }

    /// Every read hashes the actual bytes. A corrupt disposable chunk is removed
    /// and becomes missing, so the ordinary fetch path can repair it.
    pub fn chunk(&self, hash: CellDigestV1) -> CellResultV1<Option<Vec<u8>>> {
        self.chunk_with_deadline(hash, None)
    }

    pub(super) fn chunk_with_deadline(
        &self,
        hash: CellDigestV1,
        deadline: Option<Instant>,
    ) -> CellResultV1<Option<Vec<u8>>> {
        check_data_deadline(deadline)?;
        let row: Option<Option<Vec<u8>>> = self
            .connection
            .query_row(
                "SELECT CASE WHEN length(bytes) BETWEEN 1 AND ?2 THEN bytes ELSE NULL END
             FROM cell_chunks_v1 WHERE hash = ?1",
                params![hash.as_slice(), i64::from(MAX_CHUNK_BYTES)],
                |r| r.get(0),
            )
            .optional()?;
        check_data_deadline(deadline)?;
        let Some(row) = row else {
            return Ok(None);
        };
        if let Some(bytes) = row {
            let actual = <[u8; 32]>::from(Sha256::digest(&bytes));
            check_data_deadline(deadline)?;
            if actual == hash {
                return Ok(Some(bytes));
            }
        }
        if !self.read_only {
            return self.write_with_deadline(deadline, |connection| {
                let current: Option<Vec<u8>> = connection.query_row(
                    "SELECT CASE WHEN length(bytes) BETWEEN 1 AND ?2 THEN bytes ELSE NULL END FROM cell_chunks_v1 WHERE hash=?1",
                    params![hash.as_slice(), i64::from(MAX_CHUNK_BYTES)], |r| r.get::<_, Option<Vec<u8>>>(0),
                ).optional()?.flatten();
                check_data_deadline(deadline)?;
                if let Some(bytes) = current {
                    let actual = <[u8; 32]>::from(Sha256::digest(&bytes));
                    check_data_deadline(deadline)?;
                    if actual == hash { return Ok(Some(bytes)); }
                }
                connection.execute("DELETE FROM cell_chunks_v1 WHERE hash = ?1", [hash.as_slice()])?;
                Ok(None)
            });
        }
        Ok(None)
    }

    /// Private runtime consumer only. This deletes disposable cache rows after
    /// their exact bytes were fsynced to the admitted destination. It does not
    /// retire a provider lease, retention row, release authority or disk charge.
    #[cfg(unix)]
    pub(super) fn retire_consumed_runtime_segment(
        &self,
        manifest: &CellManifestV1,
        deadline: Instant,
    ) -> CellResultV1<()> {
        self.write_with_deadline(Some(deadline), |connection| {
            for chunk in manifest.chunks() {
                connection.execute(
                    "DELETE FROM cell_chunks_v1 WHERE hash=?1",
                    [chunk.sha256.as_slice()],
                )?;
            }
            connection.execute(
                "DELETE FROM cell_manifests_v1 WHERE id=?1",
                [manifest.id().as_slice()],
            )?;
            Ok(())
        })
    }

    fn open_pack_input(
        path: &Path,
        context: &CellContextV1,
        chunk_bytes: u32,
    ) -> CellResultV1<(File, fs::Metadata)> {
        context.validate()?;
        require(
            (16_384..=MAX_CHUNK_BYTES).contains(&chunk_bytes) && chunk_bytes.is_power_of_two(),
            "chunk size",
        )?;
        let file = File::open(path)?;
        let metadata = file.metadata()?;
        require(
            metadata.is_file() && (1..=MAX_CELL_BYTES).contains(&metadata.len()),
            "input file size/type",
        )?;
        require(
            metadata.len().div_ceil(u64::from(chunk_bytes)) <= 16_384,
            "chunk count",
        )?;
        Ok((file, metadata))
    }

    /// Pack the same canonical bytes with bounded group commits. Each read
    /// holds at most one maximum-sized payload and eight chunks, before writer
    /// admission. Completed batches can remain after a later refusal. A single
    /// chunk and its manifest share one commit. Call pack_file for the original
    /// per-chunk publication order and partial-progress behavior.
    pub fn pack_file_batched(
        &self,
        path: &Path,
        context: CellContextV1,
        chunk_bytes: u32,
    ) -> CellResultV1<CellManifestV1> {
        let (mut file, metadata) = Self::open_pack_input(path, &context, chunk_bytes)?;
        let length = metadata.len();
        let width = chunk_bytes as usize;
        let window = (width * MAX_CHUNK_COMMIT_BATCH).min(MAX_CHUNK_BYTES as usize);
        let mut bytes = vec![0; length.min(window as u64) as usize];
        let single = length <= u64::from(chunk_bytes);
        let mut total = 0_u64;
        let mut full = Sha256::new();
        let mut chunks = Vec::new();
        while total < length {
            // Both limits and width are powers of two. Only the final group
            // can have a short member. No file I/O occurs under the writer.
            let count = (length - total).min(window as u64) as usize;
            let group = &mut bytes[..count];
            file.read_exact(group)?;
            full.update(&*group);
            let first = chunks.len();
            for data in group.chunks(width) {
                chunks.push(CellChunkV1 {
                    size: data.len() as u32,
                    sha256: Sha256::digest(data).into(),
                });
            }
            total += count as u64;
            if !single {
                let entries: Vec<_> = chunks[first..].iter().zip(group.chunks(width)).collect();
                self.put_chunk_batch_with_deadline(&entries, None)?;
            }
        }
        require(file.read(&mut [0; 1])? == 0, "input grew during pack")?;
        let manifest =
            CellManifestV1::new(context, total, full.finalize().into(), chunk_bytes, chunks)?;
        let wire = manifest.encode();
        if single {
            self.put_manifest_chunk_batch_with_deadline(
                &[(manifest.id(), wire.as_slice(), bytes.as_slice())],
                None,
            )?;
            Ok(manifest)
        } else {
            self.put_manifest(manifest.id(), &wire)
        }
    }

    pub fn pack_file(
        &self,
        path: &Path,
        context: CellContextV1,
        chunk_bytes: u32,
    ) -> CellResultV1<CellManifestV1> {
        let (mut file, metadata) = Self::open_pack_input(path, &context, chunk_bytes)?;
        let mut total = 0_u64;
        let mut full = Sha256::new();
        let mut chunks = Vec::new();
        let mut bytes = vec![0; chunk_bytes as usize];
        while total < metadata.len() {
            let count = (metadata.len() - total).min(u64::from(chunk_bytes)) as usize;
            file.read_exact(&mut bytes[..count])?;
            let chunk = CellChunkV1 {
                size: count as u32,
                sha256: Sha256::digest(&bytes[..count]).into(),
            };
            self.put_chunk(&chunk, &bytes[..count])?;
            full.update(&bytes[..count]);
            total += count as u64;
            chunks.push(chunk);
        }
        require(file.read(&mut [0; 1])? == 0, "input grew during pack")?;
        let manifest =
            CellManifestV1::new(context, total, full.finalize().into(), chunk_bytes, chunks)?;
        self.put_manifest(manifest.id(), &manifest.encode())
    }

    /// Check a repeated, explicitly pinned local input without re-packing it.
    /// Use a read-only cache. Charge both passes to the caller's byte and
    /// chunk limits. Validate the file before opening a bounded read snapshot
    /// so a slow source never holds a SQLite transaction. This is evidence
    /// of matching bytes at read time, not a lease or permission to activate.
    pub fn verify_packed_file_until(
        &self,
        path: &Path,
        pinned: CellDigestV1,
        limits: CellReleaseLimitsV1,
    ) -> CellResultV1<CellManifestV1> {
        let deadline = Some(limits.deadline);
        check_data_deadline(deadline)?;
        require(
            self.read_only,
            "packed file verification requires read-only cache",
        )?;
        let expected = self
            .manifest_with_deadline(pinned, deadline)?
            .ok_or(CellErrorV1::Unavailable)?;
        require(
            expected.size() <= limits.max_payload_bytes / 2,
            "packed file payload budget",
        )?;
        require(
            expected.chunks().len() as u64 <= limits.max_chunks / 2,
            "packed file chunk budget",
        )?;
        {
            let (mut input, meta) =
                Self::open_pack_input(path, expected.context(), expected.chunk_bytes())?;
            check_data_deadline(deadline)?;
            require(meta.len() == expected.size(), "packed file size")?;
            let mut buffer = vec![0_u8; expected.chunks()[0].size as usize];
            for chunk in expected.chunks() {
                check_data_deadline(deadline)?;
                let block = &mut buffer[..chunk.size as usize];
                input.read_exact(block)?;
                verify_chunk_with_deadline(chunk, block, deadline)?;
            }
            require(input.read(&mut [0; 1])? == 0, "packed file grew")?;
        }
        check_data_deadline(deadline)?;
        // The descriptor can disappear during source I/O. Re-read it in the
        // same snapshot as the complete, ordered cache payload.
        let view = rusqlite::Transaction::new_unchecked(
            &self.connection,
            rusqlite::TransactionBehavior::Deferred,
        )?;
        let current = self
            .manifest_with_deadline(pinned, deadline)?
            .ok_or(CellErrorV1::Unavailable)?;
        require(current == expected, "packed file manifest changed")?;
        self.write_verified(&current, &mut std::io::sink(), deadline)?;
        view.commit()?;
        check_data_deadline(deadline)?;
        Ok(current)
    }

    pub fn verify_complete(&self, manifest: &CellManifestV1) -> CellResultV1<()> {
        self.write_verified(manifest, &mut std::io::sink(), None)
    }

    /// Verify every member of the release owner's declared required-cell set
    /// from the local cache. The caller must pin the release manifest and its
    /// completeness through its release owner; this cache cannot infer missing
    /// dependencies, select a release, or authorize loading it.
    pub fn verify_release_complete(
        &self,
        release: &CellReleaseManifestV1,
        limits: CellReleaseLimitsV1,
    ) -> CellResultV1<()> {
        release.validate()?;
        require(limits.max_payload_bytes > 0, "release payload budget")?;
        require(limits.max_chunks > 0, "release chunk budget")?;
        let check_deadline = || {
            require(
                Instant::now() <= limits.deadline,
                "release verification deadline",
            )
        };
        check_deadline()?;
        let mut payload_bytes = 0_u64;
        let mut chunks = 0_u64;
        // Inspect all pinned manifests before reading any payload. Do not retain
        // an unbounded collection of decoded manifests or read a large first
        // member before discovering an over-budget later member.
        for digest in release.cells() {
            check_deadline()?;
            let manifest = self.manifest(*digest)?.ok_or(CellErrorV1::Unavailable)?;
            require(
                manifest.context() == release.context(),
                "release cell context",
            )?;
            payload_bytes = payload_bytes
                .checked_add(manifest.size())
                .ok_or(CellErrorV1::Invalid("release payload budget"))?;
            require(
                payload_bytes <= limits.max_payload_bytes,
                "release payload budget",
            )?;
            chunks = chunks
                .checked_add(manifest.chunks().len() as u64)
                .ok_or(CellErrorV1::Invalid("release chunk budget"))?;
            require(chunks <= limits.max_chunks, "release chunk budget")?;
        }
        for digest in release.cells() {
            check_deadline()?;
            // Content addressing binds this re-read to the preflight manifest.
            let manifest = self.manifest(*digest)?.ok_or(CellErrorV1::Unavailable)?;
            self.verify_complete_until(&manifest, limits.deadline)?;
        }
        check_deadline()?;
        Ok(())
    }

    pub(super) fn verify_complete_until(
        &self,
        manifest: &CellManifestV1,
        deadline: Instant,
    ) -> CellResultV1<()> {
        self.write_verified(manifest, &mut std::io::sink(), Some(deadline))
    }

    /// Publish only after checking the complete ordered payload. The output must
    /// be absent; neither a partial download nor an existing path is published.
    pub fn materialize(&self, manifest: &CellManifestV1, output: &Path) -> CellResultV1<()> {
        self.materialize_with_deadline(manifest, output, None)
    }

    /// Recheck bytes and publish against the caller's original absolute deadline.
    /// Filesystem I/O is not preemptible. Expiry before the publication checkpoint
    /// leaves no output; once the no-replace link begins, durability and cleanup
    /// finish without treating a complete published file as a removable partial.
    pub fn materialize_until(
        &self,
        manifest: &CellManifestV1,
        output: &Path,
        deadline: Instant,
    ) -> CellResultV1<()> {
        self.materialize_with_deadline(manifest, output, Some(deadline))
    }

    fn materialize_with_deadline(
        &self,
        manifest: &CellManifestV1,
        output: &Path,
        deadline: Option<Instant>,
    ) -> CellResultV1<()> {
        let check_deadline = || {
            require(
                deadline.is_none_or(|end| Instant::now() <= end),
                "materialization deadline",
            )
        };
        check_deadline()?;
        let parent = output
            .parent()
            .filter(|p| !p.as_os_str().is_empty())
            .unwrap_or(Path::new("."));
        let sequence = OUTPUT_SEQUENCE.fetch_add(1, Ordering::Relaxed);
        let temporary = parent.join(format!(
            ".trnm-cell-{}-{sequence}.partial",
            std::process::id()
        ));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temporary)?;
        let result: CellResultV1<()> = (|| {
            self.write_verified(manifest, &mut file, deadline)?;
            check_deadline()?;
            file.sync_all()?;
            #[cfg(test)]
            super::tests::before_materialize_publication(deadline);
            check_deadline()?;
            fs::hard_link(&temporary, output)?;
            File::open(parent)?.sync_all()?;
            Ok(())
        })();
        drop(file);
        let cleanup = fs::remove_file(&temporary);
        result?;
        cleanup?;
        Ok(())
    }

    fn write_verified(
        &self,
        manifest: &CellManifestV1,
        writer: &mut impl Write,
        deadline: Option<Instant>,
    ) -> CellResultV1<()> {
        manifest.validate()?;
        let mut full = PayloadDigest::new(manifest);
        let mut total = 0_u64;
        for expected in manifest.chunks() {
            require(
                deadline.is_none_or(|end| Instant::now() <= end),
                "verification deadline",
            )?;
            let bytes = self
                .chunk_with_deadline(expected.sha256, deadline)?
                .ok_or(CellErrorV1::Unavailable)?;
            // chunk() just hashed these actual bytes against expected.sha256.
            // Reuse only that verified digest for a one-chunk payload.
            // For multiple chunks, also check the entire ordered byte stream.
            verify_chunk_length(expected, &bytes)?;
            full.add_verified(expected, &bytes);
            check_data_deadline(deadline)?;
            total += bytes.len() as u64;
            writer.write_all(&bytes)?;
            check_data_deadline(deadline)?;
        }
        require(
            total == manifest.size() && full.matches(manifest.payload_sha256()),
            "complete payload digest",
        )
    }
}

// Shared only within one ordered read. A single chunk is the entire payload.
// Its actual bytes must still be checked against the chunk digest first, then
// the same digest must match the independent whole-payload field. For two or
// more chunks, hash all bytes in order, including every repeated reference.
enum PayloadDigest {
    Single(Option<CellDigestV1>),
    Ordered(Sha256),
}

impl PayloadDigest {
    fn new(manifest: &CellManifestV1) -> Self {
        if manifest.chunks().len() == 1 {
            Self::Single(None)
        } else {
            Self::Ordered(Sha256::new())
        }
    }

    // Call only after checking these exact bytes and the chunk's length.
    fn add_verified(&mut self, chunk: &CellChunkV1, bytes: &[u8]) {
        match self {
            Self::Single(checked) => *checked = Some(chunk.sha256),
            Self::Ordered(hash) => hash.update(bytes),
        }
    }

    fn matches(self, payload: CellDigestV1) -> bool {
        match self {
            Self::Single(checked) => checked == Some(payload),
            Self::Ordered(hash) => <[u8; 32]>::from(hash.finalize()) == payload,
        }
    }
}

pub(super) fn verify_chunk(expected: &CellChunkV1, bytes: &[u8]) -> CellResultV1<()> {
    verify_chunk_with_deadline(expected, bytes, None)
}

// Cache content is immutable by identity, but CPU time is an invocation-local
// resource. Never let a valid cache hit renew the caller's expired work budget.
// A digest covers at most MAX_CHUNK_BYTES; SQLite and hashing are cooperative.
pub(super) fn verify_chunk_with_deadline(
    expected: &CellChunkV1,
    bytes: &[u8],
    deadline: Option<Instant>,
) -> CellResultV1<()> {
    check_data_deadline(deadline)?;
    verify_chunk_length(expected, bytes)?;
    let actual = <[u8; 32]>::from(Sha256::digest(bytes));
    check_data_deadline(deadline)?;
    require(actual == expected.sha256, "chunk digest")
}

fn check_data_deadline(deadline: Option<Instant>) -> CellResultV1<()> {
    if let Some(deadline) = deadline {
        super::network::remaining(deadline)?;
    }
    Ok(())
}

pub(super) fn verify_chunk_length(expected: &CellChunkV1, bytes: &[u8]) -> CellResultV1<()> {
    require(
        expected.size > 0
            && expected.size <= MAX_CHUNK_BYTES
            && bytes.len() == expected.size as usize,
        "chunk length",
    )
}

// Isolated V5 experiment. One fresh import has different row atomicity
// from the ordinary V4 incremental writer. No production entry calls it.
#[cfg(all(test, target_os = "linux"))]
pub(super) struct Import28 {
    pub start: Instant,
    pub end: Instant,
    pub marks: Vec<u128>,
    pub counts: [u64; 18],
}

#[cfg(all(test, target_os = "linux"))]
impl Import28 {
    pub fn stamp(&mut self) {
        self.marks.push(self.start.elapsed().as_nanos());
    }

    pub fn files(&mut self, path: &Path, first: usize) -> CellResultV1<()> {
        use std::os::unix::fs::MetadataExt;
        self.counts[first] = fs::metadata(path)?.dev();
        for (i, suffix) in ["", "-wal", "-shm"].into_iter().enumerate() {
            self.counts[first + i + 1] =
                fs::metadata(super::cache_wal::sidecar(path, suffix))?.len();
        }
        Ok(())
    }
}

#[cfg(all(test, target_os = "linux"))]
impl CellStoreV1 {
    // The plan owns both the complete originals and the exact six-slot
    // descriptions. The staging DB does not select entries or supply pins.
    pub(super) fn import_cold28(
        &self,
        staged: &Self,
        manifests: &[&CellManifestV1],
        log: &mut Import28,
    ) -> CellResultV1<()> {
        const RECORDS: usize = 128 * 7;
        const TRANSFER_BYTES: u64 = 32 << 20;
        let end = log.end;
        check_data_deadline(Some(end))?;
        require(
            staged.read_only && !self.read_only && staged.path != self.path,
            "cold28 caches",
        )?;
        require(
            !manifests.is_empty() && manifests.len() <= RECORDS,
            "cold28 manifest count",
        )?;
        let mut count = 0usize;
        let mut budget = 0u64;
        // Limit referenced bytes even for repeated identities. Admit the
        // complete window before copying payloads out of the read snapshot.
        for &m in manifests {
            check_data_deadline(Some(end))?;
            m.validate()?;
            count += m.chunks().len();
            require(count <= RECORDS, "cold28 chunk count")?;
            let keys = 32 * (1 + m.chunks().len() as u64);
            let bytes = m.size() + m.encode().len() as u64 + keys;
            budget = budget
                .checked_add(bytes)
                .ok_or(CellErrorV1::Invalid("cold28 budget"))?;
            require(budget <= TRANSFER_BYTES, "cold28 budget")?;
        }
        log.counts[8] = manifests.len() as u64;
        log.counts[9] = count as u64;
        log.counts[10] = budget;
        log.stamp();
        let mut descriptors = Vec::with_capacity(manifests.len());
        let mut chunks = Vec::with_capacity(count);
        let snapshot = staged.codeword_snapshot(end)?;
        {
            let mut exact = snapshot.prepare(
                "SELECT EXISTS(SELECT 1 FROM cell_manifests_v1 WHERE id=?1 AND wire=?2)",
            )?;
            let mut query = snapshot.prepare(
                "SELECT CASE WHEN length(bytes)=?2 THEN bytes END FROM cell_chunks_v1 WHERE hash=?1",
            )?;
            for &m in manifests {
                check_data_deadline(Some(end))?;
                let id = m.id();
                let wire = m.encode();
                let present: bool = exact.query_row(params![id.as_slice(), &wire], |r| r.get(0))?;
                require(present, "cold28 descriptor absent")?;
                descriptors.push((id, wire));
                let mut full = PayloadDigest::new(m);
                let mut total = 0u64;
                for expected in m.chunks() {
                    check_data_deadline(Some(end))?;
                    let bytes = query
                        .query_row(
                            params![expected.sha256.as_slice(), i64::from(expected.size)],
                            |r| r.get::<_, Option<Vec<u8>>>(0),
                        )
                        .optional()?
                        .flatten()
                        .ok_or(CellErrorV1::Unavailable)?;
                    verify_chunk_with_deadline(expected, &bytes, Some(end))?;
                    full.add_verified(expected, &bytes);
                    total += bytes.len() as u64;
                    chunks.push((expected.sha256, bytes));
                }
                require(
                    total == m.size() && full.matches(m.payload_sha256()),
                    "cold28 aggregate digest",
                )?;
            }
        }
        snapshot.commit()?;
        let payloads: u64 = descriptors
            .iter()
            .chain(&chunks)
            .map(|(_, value)| value.len() as u64)
            .sum();
        require(
            payloads + 32 * ((descriptors.len() + chunks.len()) as u64) == budget,
            "cold28 transfer accounting",
        )?;
        let capacities: usize = descriptors
            .iter()
            .chain(&chunks)
            .map(|(_, value)| value.capacity())
            .sum();
        let vectors = (descriptors.capacity() + chunks.capacity())
            * std::mem::size_of::<(CellDigestV1, Vec<u8>)>();
        log.counts[11] = payloads;
        log.counts[12] = (capacities + vectors) as u64;
        require(log.counts[12] <= TRANSFER_BYTES, "cold28 vector capacity")?;
        log.stamp();

        // No cursors on the staging DB and no open staging transaction.
        // Reuse the actual V4 pager, writer budget, gate, schema and triggers.
        let until = end.min(Instant::now() + super::cache_wal::WRITER_BUDGET);
        self.write_with_deadline(Some(until), |tx| {
            log.stamp();
            let usage = super::cache_budget::audit(tx, Some(self.config))?;
            require(
                usage.manifest_rows == 0 && usage.chunk_rows == 0 && usage.logical_bytes == 0,
                "cold28 target not empty",
            )?;
            let mut descriptor = tx.prepare(
                "INSERT INTO cell_manifests_v1(id,wire) VALUES (?1,?2)
                 ON CONFLICT(id) DO UPDATE SET wire=excluded.wire",
            )?;
            let mut block = tx.prepare(
                "INSERT INTO cell_chunks_v1(hash,bytes) VALUES (?1,?2)
                 ON CONFLICT(hash) DO UPDATE SET bytes=excluded.bytes",
            )?;
            for (key, wire) in &descriptors {
                super::cache_wal::remaining(until)?;
                require(
                    descriptor.execute(params![key.as_slice(), wire])? == 1,
                    "cold28 descriptor write",
                )?;
            }
            for (key, bytes) in &chunks {
                super::cache_wal::remaining(until)?;
                require(
                    block.execute(params![key.as_slice(), bytes])? == 1,
                    "cold28 payload write",
                )?;
            }
            log.stamp();
            Ok(())
        })?;
        log.stamp();
        Ok(())
    }
}

// No filename constructor or shared connection. This owner is consumed by import.
#[cfg(all(test, target_os = "linux"))]
pub(super) struct Scratch30 {
    initial_changes: u64,
    connection: Connection,
    config: super::CellCacheConfigV4,
}

#[cfg(all(test, target_os = "linux"))]
impl Scratch30 {
    pub(super) fn new(target: &CellStoreV1) -> CellResultV1<Self> {
        let config = super::CellCacheConfigV4 {
            max_database_bytes: target.config.max_database_bytes.min(8 << 20),
            max_logical_bytes: target.config.max_logical_bytes.min(8 << 20),
            max_chunk_rows: target.config.max_chunk_rows.min(896),
            max_manifest_rows: target.config.max_manifest_rows.min(896),
        };
        let connection = super::cache_budget::scratch30(config)?;
        // The private connection has already inserted the quota singleton.
        // Match the durable fixture's baseline immediately after initialization.
        let (initial_changes, quota, logical, chunks, manifests): (u64, u64, u64, u64, u64) =
            connection.query_row(
                "SELECT total_changes(),singleton,used_bytes,chunk_rows,manifest_rows
                 FROM cell_cache_quota_v4 WHERE singleton=1",
                [],
                |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?, r.get(4)?)),
            )?;
        assert_eq!(
            (initial_changes, quota, logical, chunks, manifests),
            (1, 1, 0, 0, 0)
        );
        Ok(Self {
            initial_changes,
            connection,
            config,
        })
    }

    fn write_with_deadline<T>(
        &self,
        deadline: Option<Instant>,
        work: impl FnOnce(&Connection) -> CellResultV1<T>,
    ) -> CellResultV1<T> {
        let end = deadline
            .ok_or(CellErrorV1::Invalid("scratch30 deadline"))?
            .min(Instant::now() + super::cache_wal::WRITER_BUDGET);
        super::cache_wal::remaining(end)?;
        let tx = rusqlite::Transaction::new_unchecked(
            &self.connection,
            rusqlite::TransactionBehavior::Immediate,
        )?;
        let value = work(&tx)?;
        super::cache_wal::remaining(end)?;
        tx.commit()?;
        super::cache_wal::remaining(end)?;
        Ok(value)
    }

    pub(super) fn transfer(
        self,
        target: &CellStoreV1,
        all: &[&CellManifestV1],
        log: &mut Import28,
    ) -> CellResultV1<()> {
        check_data_deadline(Some(log.end))?;
        require(!all.is_empty() && all.len() <= 896, "scratch30 references")?;
        let mut total = 0u64;
        let mut chunks = 0;
        for &m in all {
            check_data_deadline(Some(log.end))?;
            m.validate()?;
            chunks += m.chunks().len();
            require(chunks <= 896, "scratch30 chunk references")?;
            let tuples = (1 + m.chunks().len()) * std::mem::size_of::<(CellDigestV1, Vec<u8>)>();
            total = total
                .checked_add(m.size())
                .and_then(|v| v.checked_add((m.encode().capacity() + tuples) as u64))
                .ok_or(CellErrorV1::Invalid("scratch30 transfer overflow"))?;
            require(total <= 8 << 20, "scratch30 admitted transfer")?;
        }
        self.connection.pragma_update(None, "query_only", true)?;
        let frozen: bool = self
            .connection
            .pragma_query_value(None, "query_only", |r| r.get(0))?;
        require(
            frozen && self.connection.is_autocommit(),
            "scratch30 freeze",
        )?;
        let usage = super::cache_budget::audit_scratch30(&self.connection, Some(self.config))?;
        log.counts[0] =
            super::cache_budget::scratch_pages30(&self.connection, self.config.max_database_bytes)?;
        log.counts[1] = self.config.max_database_bytes / 4096;
        log.counts[2] = total;
        let cumulative: u64 = self
            .connection
            .query_row("SELECT total_changes()", [], |r| r.get(0))?;
        let incremental = cumulative
            .checked_sub(self.initial_changes)
            .ok_or(CellErrorV1::Invalid("scratch30 change count"))?;
        let expected = 2 * (usage.manifest_rows + usage.chunk_rows);
        eprintln!("PRIVATE30_COUNTER initial={} quota=1 empty=0,0,0 cumulative={cumulative} increment={incremental} expected={expected}", self.initial_changes);
        assert_eq!(incremental, expected);
        assert_eq!(cumulative, 1 + expected);
        log.counts[3] = incremental;
        log.counts[13] = usage.manifest_rows;
        log.counts[14] = usage.chunk_rows;
        log.counts[15] = usage.logical_bytes;
        // The connection has already been frozen. Only the existing read-only
        // snapshot and payload checks are used on this private view. It cannot
        // escape, issue a write, reopen a file or act as a durable cache.
        let view = CellStoreV1 {
            connection: self.connection,
            read_only: true,
            writer_identity: None,
            config: self.config,
            path: PathBuf::new(),
        };
        log.stamp();
        target.import_cold28(&view, all, log)?;
        drop(view);
        check_data_deadline(Some(log.end))
    }

    pub(super) fn chunk_with_deadline(
        &self,
        key: CellDigestV1,
        deadline: Option<Instant>,
    ) -> CellResultV1<Option<Vec<u8>>> {
        check_data_deadline(deadline)?;
        let value: Option<Vec<u8>> = self
            .connection
            .query_row(
                "SELECT bytes FROM cell_chunks_v1 WHERE hash=?1 AND length(bytes) BETWEEN 1 AND ?2",
                params![key.as_slice(), MAX_CHUNK_BYTES],
                |r| r.get(0),
            )
            .optional()?;
        if let Some(bytes) = &value {
            require(
                <[u8; 32]>::from(Sha256::digest(bytes)) == key,
                "scratch30 chunk digest",
            )?;
        }
        check_data_deadline(deadline)?;
        Ok(value)
    }

    pub(super) fn put_chunk_batch_with_deadline(
        &self,
        chunks: &[(&CellChunkV1, &[u8])],
        deadline: Option<Instant>,
    ) -> CellResultV1<()> {
        self.write_chunk_batch(chunks, None, deadline)
    }

    pub(super) fn put_retained_prefix_with_deadline(
        &self,
        manifest: &CellManifestV1,
        chunks: &[(&CellChunkV1, &[u8])],
        deadline: Instant,
    ) -> CellResultV1<()> {
        self.write_chunk_batch(chunks, Some(manifest), Some(deadline))
    }

    fn write_chunk_batch(
        &self,
        chunks: &[(&CellChunkV1, &[u8])],
        prefix: Option<&CellManifestV1>,
        deadline: Option<Instant>,
    ) -> CellResultV1<()> {
        require(
            !chunks.is_empty() && chunks.len() <= MAX_CHUNK_COMMIT_BATCH,
            "chunk commit batch bound",
        )?;
        // Reject a malformed member before changing even the first cache row.
        // Per-chunk lengths also bound this batch by 8 * MAX_CHUNK_BYTES.
        for (expected, bytes) in chunks {
            verify_chunk_with_deadline(expected, bytes, deadline)?;
        }
        let staged = if let Some(manifest) = prefix {
            check_data_deadline(deadline)?;
            let pin = manifest.id();
            let wire = manifest.encode();
            let decoded = CellManifestV1::decode(&wire)?;
            require(decoded.id() == pin, "manifest digest")?;
            let ordered = chunks.iter().map(|(expected, _)| *expected);
            require(
                ordered.eq(decoded.chunks().iter().take(chunks.len())),
                "retained manifest chunk prefix",
            )?;
            // Each verified member is at most 4 MiB and the count is at most
            // eight. Include the manifest wire in the original byte ceiling.
            let payload: usize = chunks.iter().map(|(_, bytes)| bytes.len()).sum();
            require(
                wire.len() + payload <= MAX_CHUNK_COMMIT_BATCH * MAX_CHUNK_BYTES as usize,
                "retained cache batch bytes",
            )?;
            check_data_deadline(deadline)?;
            Some((pin, wire))
        } else {
            None
        };
        self.write_with_deadline(deadline, |transaction| {
            if let Some((pin, wire)) = &staged {
                require(
                    transaction.execute(
                        "INSERT INTO cell_manifests_v1(id, wire) VALUES (?1, ?2)
                         ON CONFLICT(id) DO UPDATE SET wire = excluded.wire",
                        params![pin.as_slice(), wire.as_slice()],
                    )? == 1,
                    "cache manifest write",
                )?;
            }
            {
                let mut statement = transaction.prepare_cached(
                    "INSERT INTO cell_chunks_v1(hash, bytes) VALUES (?1, ?2)
                 ON CONFLICT(hash) DO UPDATE SET bytes = excluded.bytes",
                )?;
                for (expected, bytes) in chunks {
                    require(
                        statement.execute(params![expected.sha256.as_slice(), bytes])? == 1,
                        "cache chunk write",
                    )?;
                }
            }
            // synchronous=FULL is unchanged. No network operation or wait occurs
            // inside this transaction; a failure rolls back this batch only.
            Ok(())
        })
    }

    pub(super) fn verify_complete_until(
        &self,
        manifest: &CellManifestV1,
        deadline: Instant,
    ) -> CellResultV1<()> {
        self.write_verified(manifest, &mut std::io::sink(), Some(deadline))
    }

    fn write_verified(
        &self,
        manifest: &CellManifestV1,
        writer: &mut impl Write,
        deadline: Option<Instant>,
    ) -> CellResultV1<()> {
        manifest.validate()?;
        let mut full = PayloadDigest::new(manifest);
        let mut total = 0_u64;
        for expected in manifest.chunks() {
            require(
                deadline.is_none_or(|end| Instant::now() <= end),
                "verification deadline",
            )?;
            let bytes = self
                .chunk_with_deadline(expected.sha256, deadline)?
                .ok_or(CellErrorV1::Unavailable)?;
            // chunk() just hashed these actual bytes against expected.sha256.
            // Reuse only that verified digest for a one-chunk payload.
            // For multiple chunks, also check the entire ordered byte stream.
            verify_chunk_length(expected, &bytes)?;
            full.add_verified(expected, &bytes);
            check_data_deadline(deadline)?;
            total += bytes.len() as u64;
            writer.write_all(&bytes)?;
            check_data_deadline(deadline)?;
        }
        require(
            total == manifest.size() && full.matches(manifest.payload_sha256()),
            "complete payload digest",
        )
    }

    pub(super) fn stage30(
        &self,
        cells: &[(CellDigestV1, &[u8], &[u8])],
        deadline: Option<Instant>,
    ) -> CellResultV1<()> {
        let manifests = CellStoreV1::checked_single_chunk_cells(cells, deadline)?;
        self.write_with_deadline(deadline, |transaction| {
            let mut write_manifest = transaction.prepare_cached(
                "INSERT INTO cell_manifests_v1(id, wire) VALUES (?1, ?2)
                 ON CONFLICT(id) DO UPDATE SET wire = excluded.wire",
            )?;
            let mut write_chunk = transaction.prepare_cached(
                "INSERT INTO cell_chunks_v1(hash, bytes) VALUES (?1, ?2)
                 ON CONFLICT(hash) DO UPDATE SET bytes = excluded.bytes",
            )?;
            for ((pinned, wire, payload), manifest) in cells.iter().zip(&manifests) {
                check_data_deadline(deadline)?;
                require(
                    write_manifest.execute(params![pinned.as_slice(), wire])? == 1,
                    "cache manifest write",
                )?;
                require(
                    write_chunk
                        .execute(params![manifest.chunks()[0].sha256.as_slice(), payload])?
                        == 1,
                    "cache chunk write",
                )?;
            }
            Ok(())
        })
    }
}
