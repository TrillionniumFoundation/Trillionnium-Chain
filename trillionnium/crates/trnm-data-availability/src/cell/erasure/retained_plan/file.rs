use std::{
    fs::{self, File, OpenOptions},
    io::{Read, Seek, SeekFrom, Write},
    path::{Path, PathBuf},
};

use super::*;

/// One bounded immutable file, with no second mutable progress or payment log.
/// Its independent commitment and catalog anchor must remain with the owner.
/// The same-privilege rollback of every owner and ledger is not prevented here.
pub struct CellRetainedShardPlanFileV1 {
    path: PathBuf,
    parent_path: PathBuf,
    file: File,
    parent: File,
    expected: CellDigestV1,
    plan: CellRetainedShardPlanV1,
}

// A read-local pair only. The first observation is always fully decoded.
// No bytes survive a read_current call or become part of the file owner.
pub(super) struct PlanRead {
    plan: CellRetainedShardPlanV1,
    wire: Vec<u8>,
}

impl PlanRead {
    pub(super) fn plan(&self) -> &CellRetainedShardPlanV1 {
        &self.plan
    }
}

impl CellRetainedShardPlanFileV1 {
    /// Prepare the complete actual source union, then create/fsync/read back
    /// CRP1 before any provider execution. A partial existing file is never
    /// overwritten. To recover an existing plan use open with its original pin.
    pub fn create(
        path: &Path,
        catalog: &mut CellVersionRetentionStoreV3,
        cache: &CellStoreV1,
        request: CellRetainedShardPlanRequestV1,
        deadline: Instant,
    ) -> CellResultV1<Self> {
        check(deadline)?;
        let plan = CellRetainedShardPlanV1::build(catalog, cache, request, deadline)?;
        Self::persist(path, catalog, plan, deadline)
    }

    /// Explicit, separately admitted creation attempt for an unpublished plan.
    /// The owner must retain the exact original request, including the catalog
    /// anchor and all funding identities. The disposable cache cannot attest to
    /// an earlier request, pay, renew a deadline, or authorize provider work.
    ///
    /// All original sources must be cached. Recheck their live TCA3 custody,
    /// prepare missing six-slot groups, then verify the complete local cache in
    /// one final transaction. An existing output still needs open and its pin.
    /// The returned count is the number of complete groups reused, not a cursor.
    pub fn resume_from_cached_sources(
        path: &Path,
        catalog: &mut CellVersionRetentionStoreV3,
        cache: &CellStoreV1,
        request: CellRetainedShardPlanRequestV1,
        deadline: Instant,
    ) -> CellResultV1<(Self, usize)> {
        check(deadline)?;
        parent_path(path)?;
        match fs::symlink_metadata(path) {
            Ok(_) => return Err(CellErrorV1::Invalid("retained shard plan already exists")),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(error.into()),
        }
        let (plan, reused) =
            CellRetainedShardPlanV1::derive::<false, true>(catalog, cache, request, deadline)?;
        check(deadline)?;
        let owner = Self::persist(path, catalog, plan, deadline)?;
        Ok((owner, reused))
    }

    fn persist(
        path: &Path,
        catalog: &CellVersionRetentionStoreV3,
        plan: CellRetainedShardPlanV1,
        deadline: Instant,
    ) -> CellResultV1<Self> {
        let wire = plan.encode();
        let expected = commitment(&wire);
        let parent_path = parent_path(path)?;
        let parent = open_parent(&parent_path)?;
        check_parent(&parent_path, &parent)?;
        let mut file = open_file(path, true)?;
        check_file(path, &file)?;
        file.write_all(&wire)?;
        drop(wire);
        check(deadline)?;
        file.sync_all()?;
        parent.sync_all()?;
        check(deadline)?;
        let owner = Self {
            path: path.to_path_buf(),
            parent_path,
            file,
            parent,
            expected,
            plan,
        };
        owner.read_current(catalog, owner.plan.from, deadline)?;
        Ok(owner)
    }

    /// Explicit read-only recovery for an existing CRP1 whose creation result
    /// was lost. Supply the exact authorized original request and catalog anchor
    /// from independent custody, never from the plan or its disposable cache.
    /// Use open directly when the original commitment is already available.
    ///
    /// This is a separately admitted observation at the current height. It
    /// cannot attest to a previous sync or deadline, publish a missing file,
    /// or authorize payment, repair or provider work. Keep the recovered pin.
    pub fn open_from_cached_request(
        path: &Path,
        catalog: &mut CellVersionRetentionStoreV3,
        cache: &CellStoreV1,
        original: CellRetainedShardPlanRequestV1,
        current_height: u64,
        deadline: Instant,
    ) -> CellResultV1<Self> {
        check(deadline)?;
        parent_path(path)?;
        require(
            original.current_height <= current_height
                && current_height < original.required_until_height,
            "retained shard plan current owner/window",
        )?;
        // Rebuild every descriptor from live custody and a single read-only
        // snapshot. Do not read the destination to derive its expected pin.
        let (expected, confirmed) =
            CellRetainedShardPlanV1::derive::<true, false>(catalog, cache, original, deadline)?;
        check(deadline)?;
        require(
            confirmed == expected.chunks().len(),
            "retained shard plan recovery incomplete codewords",
        )?;
        let owner = Self::open(path, expected.commitment(), deadline)?;
        require(
            owner.plan == expected,
            "retained shard plan recovery descriptor mismatch",
        )?;
        drop(expected);
        owner.read_current(catalog, current_height, deadline)?;
        check(deadline)?;
        Ok(owner)
    }

    pub fn open(path: &Path, expected: CellDigestV1, deadline: Instant) -> CellResultV1<Self> {
        check(deadline)?;
        let parent_path = parent_path(path)?;
        let parent = open_parent(&parent_path)?;
        check_parent(&parent_path, &parent)?;
        let file = open_file(path, false)?;
        let plan = read_file(path, &file, expected, deadline, None)?.plan;
        check_parent(&parent_path, &parent)?;
        let owner = Self {
            path: path.to_path_buf(),
            parent_path,
            file,
            parent,
            expected,
            plan,
        };
        owner.read(deadline)?;
        Ok(owner)
    }

    pub fn commitment(&self) -> CellDigestV1 {
        self.expected
    }

    /// This immutable cached descriptor is useful for preparing original native
    /// task claims. It is not a fresh on-disk or complete-catalog observation.
    pub fn plan(&self) -> &CellRetainedShardPlanV1 {
        &self.plan
    }

    pub fn read(&self, deadline: Instant) -> CellResultV1<CellRetainedShardPlanV1> {
        Ok(self.observe(deadline, None)?.plan)
    }

    fn observe(&self, deadline: Instant, previous: Option<PlanRead>) -> CellResultV1<PlanRead> {
        check_parent(&self.parent_path, &self.parent)?;
        let actual = read_file(&self.path, &self.file, self.expected, deadline, previous)?;
        require(actual.plan == self.plan, "retained shard plan file changed")?;
        check_parent(&self.parent_path, &self.parent)?;
        check(deadline)?;
        Ok(actual)
    }

    pub fn read_current(
        &self,
        catalog: &CellVersionRetentionStoreV3,
        current_height: u64,
        deadline: Instant,
    ) -> CellResultV1<CellRetainedShardPlanV1> {
        let first = self.observe(deadline, None)?;
        CellRetainedShardPlanV1::verify_observation(
            CatalogPlan::Decoded(&first),
            catalog,
            current_height,
            deadline,
        )?;
        Ok(self.observe(deadline, Some(first))?.plan)
    }
}

fn parent_path(path: &Path) -> CellResultV1<PathBuf> {
    require(
        path.is_absolute() && path.file_name().is_some(),
        "retained shard plan absolute path",
    )?;
    Ok(path
        .parent()
        .ok_or(CellErrorV1::Invalid("retained shard plan parent"))?
        .to_path_buf())
}

fn read_file(
    path: &Path,
    file: &File,
    expected: CellDigestV1,
    deadline: Instant,
    previous: Option<PlanRead>,
) -> CellResultV1<PlanRead> {
    check(deadline)?;
    check_file(path, file)?;
    let length = file.metadata()?.len();
    require(
        length <= MAX_CELL_RETAINED_SHARD_PLAN_BYTES_V1 as u64,
        "retained shard plan file size",
    )?;
    let mut bytes = Vec::with_capacity(length as usize);
    let mut input = file;
    input.seek(SeekFrom::Start(0))?;
    input
        .take(MAX_CELL_RETAINED_SHARD_PLAN_BYTES_V1 as u64 + 1)
        .read_to_end(&mut bytes)?;
    check(deadline)?;
    require(
        bytes.len() as u64 == length && file.metadata()?.len() == length,
        "retained shard plan file length changed",
    )?;
    check_file(path, file)?;
    // Both passes read the bounded physical file and check its independent
    // pin. Reuse the validated descriptor only on exact byte equality after
    // the live catalog check. A different observation takes the full decoder.
    let plan = if let Some(first) = previous.filter(|first| first.wire == bytes) {
        CellRetainedShardPlanV1::check_wire_pin(&bytes, expected, deadline)?;
        check(deadline)?;
        first.plan
    } else {
        CellRetainedShardPlanV1::decode_pinned(&bytes, expected, deadline)?
    };
    check_file(path, file)?;
    check(deadline)?;
    Ok(PlanRead { plan, wire: bytes })
}

fn open_file(path: &Path, create: bool) -> CellResultV1<File> {
    let mut options = OpenOptions::new();
    options.read(true);
    if create {
        options.write(true).create_new(true);
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options
            .mode(0o600)
            .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK);
    }
    Ok(options.open(path)?)
}

fn open_parent(path: &Path) -> CellResultV1<File> {
    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.custom_flags(libc::O_NOFOLLOW | libc::O_DIRECTORY);
    }
    Ok(options.open(path)?)
}

fn check_parent(path: &Path, file: &File) -> CellResultV1<()> {
    let entry = fs::symlink_metadata(path)?;
    let fd = file.metadata()?;
    require(
        entry.is_dir() && fd.is_dir(),
        "retained shard plan parent directory",
    )?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        require(
            entry.dev() == fd.dev() && entry.ino() == fd.ino(),
            "retained shard plan parent identity",
        )?;
    }
    Ok(())
}

fn check_file(path: &Path, file: &File) -> CellResultV1<()> {
    let entry = fs::symlink_metadata(path)?;
    let fd = file.metadata()?;
    require(
        entry.is_file() && fd.is_file(),
        "retained shard plan regular file",
    )?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        require(
            entry.dev() == fd.dev() && entry.ino() == fd.ino() && fd.nlink() == 1,
            "retained shard plan file identity",
        )?;
    }
    Ok(())
}

#[cfg(all(test, target_os = "linux"))]
impl CellRetainedShardPlanFileV1 {
    // Experimental fresh-target import only. The caller supplies the working
    // directory and the sole deadline. This does not automatically retry a
    // missing owner or admit a subsequent provider request.
    pub(in crate::cell) fn create_cold28(
        path: &Path,
        catalog: &mut CellVersionRetentionStoreV3,
        target: &CellStoreV1,
        original: CellRetainedShardPlanRequestV1,
        work: &Path,
        log: &mut crate::cell::store::Import28,
    ) -> CellResultV1<Self> {
        let end = log.end;
        check(end)?;
        parent_path(path)?;
        require(!path.try_exists()?, "cold28 existing output")?;
        let initial = target.cache_usage()?;
        require(
            initial.manifest_rows == 0 && initial.chunk_rows == 0 && initial.logical_bytes == 0,
            "cold28 target not empty",
        )?;
        let temporary = tempfile::tempdir_in(work)?;
        let staging = temporary.path().join("stage.sqlite");
        let scratch = CellStoreV1::open(&staging, target.config)?;
        log.stamp();
        check(end)?;
        let height = original.current_height;
        let candidate = CellRetainedShardPlanV1::build(catalog, &scratch, original, end)?;
        log.stamp();
        log.files(&staging, 0)?;
        let usage = scratch.cache_usage()?;
        log.counts[13] = usage.manifest_rows;
        log.counts[14] = usage.chunk_rows;
        log.counts[15] = usage.logical_bytes;
        drop(scratch);
        check(end)?;
        let reader = CellStoreV1::open_read_only(&staging)?;
        let all: Vec<_> = candidate
            .manifests()
            .iter()
            .chain(
                candidate
                    .chunks()
                    .iter()
                    .flat_map(|c| c.slots().iter().map(CellRs46ShardContractV1::manifest)),
            )
            .collect();
        log.stamp();
        target.import_cold28(&reader, &all, log)?;
        log.files(&target.path, 4)?;
        drop(reader);
        temporary.close()?;
        log.stamp();
        check(end)?;
        target.verify_resume_cache(all.into_iter(), end)?;
        log.stamp();
        log.counts[16] = fs::metadata(crate::cell::cache_wal::sidecar(&target.path, "-wal"))?.len();
        log.counts[17] = fs::metadata(&target.path)?.len();
        candidate.verify_current_catalog(catalog, height, end)?;
        log.stamp();
        check(end)?;
        let file = Self::persist(path, catalog, candidate, end)?;
        log.stamp();
        check(end)?;
        Ok(file)
    }
}

#[cfg(all(test, target_os = "linux"))]
impl CellRetainedShardPlanFileV1 {
    pub(in crate::cell) fn create_private30(
        path: &Path,
        catalog: &mut CellVersionRetentionStoreV3,
        target: &CellStoreV1,
        original: CellRetainedShardPlanRequestV1,
        log: &mut crate::cell::store::Import28,
    ) -> CellResultV1<Self> {
        let end = log.end;
        check(end)?;
        parent_path(path)?;
        require(!path.try_exists()?, "cold28 existing output")?;
        let initial = target.cache_usage()?;
        require(
            initial.manifest_rows == 0 && initial.chunk_rows == 0 && initial.logical_bytes == 0,
            "cold28 target not empty",
        )?;
        let scratch = crate::cell::store::Scratch30::new(target)?;
        log.stamp();
        check(end)?;
        let height = original.current_height;
        let candidate =
            CellRetainedShardPlanV1::derive_scratch30(catalog, &scratch, original, end)?;
        log.stamp();
        check(end)?;
        let all: Vec<_> = candidate
            .manifests()
            .iter()
            .chain(
                candidate
                    .chunks()
                    .iter()
                    .flat_map(|c| c.slots().iter().map(CellRs46ShardContractV1::manifest)),
            )
            .collect();
        scratch.transfer(target, &all, log)?;
        log.files(&target.path, 4)?;
        log.stamp();
        check(end)?;
        target.verify_resume_cache(all.into_iter(), end)?;
        log.stamp();
        log.counts[16] = fs::metadata(crate::cell::cache_wal::sidecar(&target.path, "-wal"))?.len();
        log.counts[17] = fs::metadata(&target.path)?.len();
        candidate.verify_current_catalog(catalog, height, end)?;
        log.stamp();
        check(end)?;
        let file = Self::persist(path, catalog, candidate, end)?;
        log.stamp();
        check(end)?;
        Ok(file)
    }
}
