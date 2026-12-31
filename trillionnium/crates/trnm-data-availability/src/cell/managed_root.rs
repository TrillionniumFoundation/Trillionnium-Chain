//! Explicit, cooperative ownership of one fresh private cache root.
//! CMR1 is separate from TCL4. It binds caller-required limits, not an operator
//! identity, an OS quota, retention authority, or any production qualification.
//! Every cooperating user must retain the root lease. External/held/unlinked
//! costs are the caller's required outstanding value, as in runtime_root.
use super::{require, runtime_root, CellCacheConfigV4, CellErrorV1, CellResultV1, CellStoreV1};
use std::{
    collections::BTreeSet,
    fs::{self, File, OpenOptions},
    io::{Read, Write},
    ops::Deref,
    os::unix::fs::{DirBuilderExt, MetadataExt, OpenOptionsExt, PermissionsExt},
    path::{Path, PathBuf},
    time::Instant,
};

const MAX_OWNED: u64 = 2 * 1024 * 1024 * 1024;
const CONFIG: &str = "managed-root-config-v1";
const RECORD: &str = ".record-v1";
const IDENTITY: &str = ".identity-v1";
const REGISTRY_ENTRY_CAP: usize = 32768;

/// All values are mandatory and immutable on reopen. Database bytes reserve
/// the sum of registered TCL4 main-image limits. Materialized bytes reserve
/// complete declared outputs, including failed/unknown attempts until release.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellManagedRootConfigV1 {
    pub max_caches: u64,
    pub max_database_bytes: u64,
    pub max_materialized_bytes: u64,
    pub max_owned_bytes: u64,
}
impl CellManagedRootConfigV1 {
    pub fn validate(self) -> CellResultV1<()> {
        require(
            (1..=4096).contains(&self.max_caches)
                && (262144..=MAX_OWNED).contains(&self.max_database_bytes)
                && (1..=MAX_OWNED).contains(&self.max_materialized_bytes)
                && (1..=MAX_OWNED).contains(&self.max_owned_bytes),
            "managed root explicit finite limits",
        )
    }
    fn values(self) -> [u64; 4] {
        [
            self.max_caches,
            self.max_database_bytes,
            self.max_materialized_bytes,
            self.max_owned_bytes,
        ]
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellManagedRootUsageV1 {
    pub registered_caches: u64,
    pub reserved_database_bytes: u64,
    pub reserved_materialized_bytes: u64,
    pub census_bytes: u64,
    pub outstanding_owned_bytes: u64,
    /// Conservative census plus full cache/sidecar/output future reservations.
    /// This is cooperative admission, not an allocated-block or filesystem quota.
    pub projected_peak_bytes: u64,
    pub within_configured_limits: bool,
}

pub struct CellManagedRootV1 {
    root: PathBuf,
    config: CellManagedRootConfigV1,
    uid: u32,
    outstanding: u64,
    deadline: Instant,
    _lock: File,
}

/// A distinct recovery capability. It can inspect or reduce registered
/// occupancy, but has no open-cache, reserve-output, or materialize interface.
pub struct CellManagedRootReleaseV1 {
    owner: CellManagedRootV1,
}
impl CellManagedRootReleaseV1 {
    pub fn root(&self) -> &Path {
        self.owner.root()
    }
    pub fn usage(&self) -> CellResultV1<CellManagedRootUsageV1> {
        self.owner.measure(None, 0, 0, false)
    }
    pub fn release_cache(&mut self, id: &str) -> CellResultV1<bool> {
        self.owner.release_cache(id)
    }
    pub fn release_output(&mut self, id: &str) -> CellResultV1<bool> {
        self.owner.release_output(id)
    }
}

/// The cache cannot outlive its cooperative root lease through this interface.
pub struct CellManagedCacheV1<'a> {
    store: CellStoreV1,
    _owner: &'a CellManagedRootV1,
}
impl Deref for CellManagedCacheV1<'_> {
    type Target = CellStoreV1;
    fn deref(&self) -> &Self::Target {
        &self.store
    }
}

fn add(left: u64, right: u64) -> CellResultV1<u64> {
    left.checked_add(right)
        .ok_or(CellErrorV1::Invalid("managed budget overflow"))
}
fn name(value: &str) -> CellResultV1<()> {
    require(
        !value.is_empty()
            && value.len() <= 64
            && value
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || b"_-".contains(&b)),
        "managed entry basename",
    )
}
// A registration has a directory, its immutable record and its eventual file
// identity. Pending/failed records reserve all three names, not just the names
// that happen to exist today; successful completion cannot exhaust the scanner.
fn output_slots(records: usize, adding: bool) -> CellResultV1<()> {
    require(
        records
            .checked_add(usize::from(adding))
            .and_then(|n| n.checked_mul(3))
            .is_some_and(|n| n <= REGISTRY_ENTRY_CAP),
        "managed output registration slots exhausted",
    )
}

fn absent(path: &Path) -> CellResultV1<bool> {
    match fs::symlink_metadata(path) {
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(true),
        Err(e) => Err(e.into()),
        Ok(_) => Ok(false),
    }
}
fn identity(path: &Path, uid: u32, directory: bool) -> CellResultV1<[u64; 2]> {
    let m = fs::symlink_metadata(path)?;
    require(
        m.uid() == uid
            && !m.file_type().is_symlink()
            && if directory {
                m.is_dir() && m.permissions().mode() & 0o077 == 0
            } else {
                m.is_file() && m.nlink() == 1
            },
        "managed file owner/type/link",
    )?;
    Ok([m.dev(), m.ino()])
}
fn encode(magic: &[u8; 6], values: &[u64]) -> Vec<u8> {
    let mut bytes = magic.to_vec();
    for n in values {
        bytes.extend_from_slice(&n.to_be_bytes());
    }
    bytes
}
fn read_values(path: &Path, magic: &[u8; 6], count: usize, uid: u32) -> CellResultV1<Vec<u64>> {
    identity(path, uid, false)?;
    let mut file = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path)?;
    let mut bytes = Vec::new();
    Read::by_ref(&mut file)
        .take((7 + count * 8) as u64)
        .read_to_end(&mut bytes)?;
    require(
        bytes.len() == 6 + count * 8 && bytes[..6] == *magic,
        "managed persistent namespace/length",
    )?;
    Ok(bytes[6..]
        .chunks_exact(8)
        .map(|chunk| u64::from_be_bytes(chunk.try_into().unwrap()))
        .collect())
}
fn write_new(path: &Path, magic: &[u8; 6], values: &[u64]) -> CellResultV1<()> {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .custom_flags(libc::O_NOFOLLOW)
        .open(path)?;
    file.write_all(&encode(magic, values))?;
    file.sync_all()?;
    File::open(
        path.parent()
            .ok_or(CellErrorV1::Invalid("managed parent"))?,
    )?
    .sync_all()?;
    Ok(())
}

impl CellManagedRootV1 {
    /// Fresh directory only. Existing directories/data are never adopted,
    /// migrated, cleared, or silently assigned new limits.
    pub fn create(
        root: &Path,
        config: CellManagedRootConfigV1,
        outstanding_owned_bytes: Option<u64>,
        deadline: Instant,
    ) -> CellResultV1<Self> {
        config.validate()?;
        require(
            outstanding_owned_bytes.is_some(),
            "managed unresolved owned cost",
        )?;
        require(Instant::now() <= deadline, "managed original deadline")?;
        fs::DirBuilder::new().mode(0o700).create(root)?;
        let root = root.canonicalize()?;
        let m = fs::symlink_metadata(&root)?;
        let ids = identity(&root, m.uid(), true)?;
        for child in ["caches", "outputs"] {
            fs::DirBuilder::new().mode(0o700).create(root.join(child))?;
        }
        let mut values = ids.to_vec();
        values.extend(identity(&root.join("caches"), m.uid(), true)?);
        values.extend(identity(&root.join("outputs"), m.uid(), true)?);
        values.extend(config.values());
        write_new(&root.join(CONFIG), b"CMR1\0\0", &values)?;
        File::open(
            root.parent()
                .ok_or(CellErrorV1::Invalid("managed root parent"))?,
        )?
        .sync_all()?;
        Self::open(&root, config, outstanding_owned_bytes, deadline)
    }

    pub fn open(
        root: &Path,
        config: CellManagedRootConfigV1,
        outstanding_owned_bytes: Option<u64>,
        deadline: Instant,
    ) -> CellResultV1<Self> {
        Self::open_mode(root, config, outstanding_owned_bytes, deadline, true)
    }

    /// Recovery is possible when conservative census + future reservations now
    /// exceeds admission. Original identities/config/lock/census still validate.
    /// The distinct result cannot create/open a cache or reserve more output.
    pub fn open_for_release(
        root: &Path,
        config: CellManagedRootConfigV1,
        outstanding_owned_bytes: Option<u64>,
        deadline: Instant,
    ) -> CellResultV1<CellManagedRootReleaseV1> {
        Ok(CellManagedRootReleaseV1 {
            owner: Self::open_mode(root, config, outstanding_owned_bytes, deadline, false)?,
        })
    }

    fn open_mode(
        root: &Path,
        config: CellManagedRootConfigV1,
        outstanding_owned_bytes: Option<u64>,
        deadline: Instant,
        require_admission: bool,
    ) -> CellResultV1<Self> {
        config.validate()?;
        let outstanding =
            outstanding_owned_bytes.ok_or(CellErrorV1::Invalid("managed unresolved owned cost"))?;
        require(Instant::now() <= deadline, "managed original deadline")?;
        require(
            !fs::symlink_metadata(root)?.file_type().is_symlink(),
            "managed root symlink",
        )?;
        let root = root.canonicalize()?;
        let m = fs::symlink_metadata(&root)?;
        let ids = identity(&root, m.uid(), true)?;
        let values = read_values(&root.join(CONFIG), b"CMR1\0\0", 10, m.uid())?;
        require(
            values[..2] == ids
                && values[2..4] == identity(&root.join("caches"), m.uid(), true)?
                && values[4..6] == identity(&root.join("outputs"), m.uid(), true)?
                && values[6..] == config.values(),
            "managed immutable root identity/config",
        )?;
        for entry in fs::read_dir(&root)? {
            let filename = entry?.file_name();
            require(
                filename.to_str().is_some_and(|n| {
                    [CONFIG, "runtime-owner-v1.lock", "caches", "outputs"].contains(&n)
                }),
                "managed unregistered root entry",
            )?;
        }
        // The exact existing runtime-root owner lock is shared with runtime
        // materialization; two supported owners cannot independently admit.
        let lock = runtime_root::scope_lock(&root)?;
        let owner = Self {
            root,
            config,
            uid: m.uid(),
            outstanding,
            deadline,
            _lock: lock,
        };
        owner.measure(None, 0, 0, require_admission)?;
        Ok(owner)
    }

    pub fn root(&self) -> &Path {
        &self.root
    }

    fn check_deadline(&self) -> CellResultV1<()> {
        require(Instant::now() <= self.deadline, "managed original deadline")
    }

    fn parent(&self, output: bool) -> PathBuf {
        self.root.join(if output { "outputs" } else { "caches" })
    }

    fn paths(&self, id: &str, output: bool) -> CellResultV1<(PathBuf, PathBuf, PathBuf)> {
        name(id)?;
        let parent = self.parent(output);
        identity(&parent, self.uid, true)?;
        Ok((
            parent.join(id),
            parent.join(format!("{id}{RECORD}")),
            parent.join(format!("{id}{IDENTITY}")),
        ))
    }

    fn entries(&self, output: bool) -> CellResultV1<Vec<(String, Vec<u64>)>> {
        self.check_deadline()?;
        let parent = self.parent(output);
        identity(&parent, self.uid, true)?;
        let mut records = Vec::new();
        let mut seen = BTreeSet::new();
        for entry in fs::read_dir(&parent)? {
            self.check_deadline()?;
            let entry = entry?;
            let value = entry
                .file_name()
                .into_string()
                .map_err(|_| CellErrorV1::Invalid("managed entry encoding"))?;
            require(seen.insert(value), "managed duplicate entry")?;
            require(
                seen.len() <= REGISTRY_ENTRY_CAP,
                "managed entry count bound",
            )?;
        }
        for value in &seen {
            if let Some(id) = value.strip_suffix(RECORD) {
                name(id)?;
                let (dir, record, file_id) = self.paths(id, output)?;
                let fields = read_values(
                    &record,
                    if output { b"CMRO1\0" } else { b"CMRC1\0" },
                    if output { 3 } else { 6 },
                    self.uid,
                )?;
                if !absent(&dir)? {
                    require(
                        identity(&dir, self.uid, true)? == fields[..2],
                        "managed registered directory identity",
                    )?;
                }
                if !absent(&file_id)? {
                    read_values(&file_id, b"CMRI1\0", 2, self.uid)?;
                }
                records.push((id.to_owned(), fields));
            } else {
                let id = value.strip_suffix(IDENTITY).unwrap_or(value);
                name(id)?;
                require(
                    seen.contains(&format!("{id}{RECORD}")),
                    "managed unregistered entry",
                )?;
            }
        }
        Ok(records)
    }

    fn terms(values: &[u64]) -> CellResultV1<CellCacheConfigV4> {
        let config = CellCacheConfigV4 {
            max_database_bytes: values[2],
            max_logical_bytes: values[3],
            max_chunk_rows: values[4],
            max_manifest_rows: values[5],
        };
        config.validate()?;
        Ok(config)
    }

    fn round(bytes: u64, granularity: u64) -> CellResultV1<u64> {
        bytes
            .div_ceil(granularity)
            .checked_mul(granularity)
            .ok_or(CellErrorV1::Invalid("managed allocation overflow"))
    }

    fn cache_future(config: CellCacheConfigV4, granularity: u64) -> CellResultV1<u64> {
        add(
            add(
                Self::round(config.max_database_bytes, granularity)?,
                Self::round(config.max_wal_bytes()?, granularity)?,
            )?,
            Self::round(config.max_shm_bytes()?, granularity)?,
        )
    }

    fn budget(
        &self,
        new_cache: Option<CellCacheConfigV4>,
        new_output: u64,
        extra_entries: u64,
    ) -> CellResultV1<CellManagedRootUsageV1> {
        self.measure(new_cache, new_output, extra_entries, true)
    }

    fn measure(
        &self,
        new_cache: Option<CellCacheConfigV4>,
        new_output: u64,
        extra_entries: u64,
        require_admission: bool,
    ) -> CellResultV1<CellManagedRootUsageV1> {
        self.check_deadline()?;
        let caches = self.entries(false)?;
        let outputs = self.entries(true)?;
        if require_admission {
            output_slots(outputs.len(), new_output > 0)?;
        }
        let granularity = fs2::allocation_granularity(&self.root)?;
        require(
            (1..=64 * 1024 * 1024).contains(&granularity),
            "managed allocation unit",
        )?;
        let mut count = caches.len() as u64;
        let mut database = 0;
        let mut future = 0;
        for (id, fields) in caches {
            let terms = Self::terms(&fields)?;
            let db = self.cache_path(&id)?;
            if !absent(&db)? {
                require(
                    fs::symlink_metadata(&db)?.len() <= terms.max_database_bytes,
                    "managed registered database bound",
                )?;
                super::cache_wal::check_sidecars(&db, terms)?;
            }
            database = add(database, terms.max_database_bytes)?;
            future = add(future, Self::cache_future(terms, granularity)?)?;
        }
        if let Some(terms) = new_cache {
            terms.validate()?;
            count = add(count, 1)?;
            database = add(database, terms.max_database_bytes)?;
            future = add(future, Self::cache_future(terms, granularity)?)?;
        }
        let mut materialized = new_output;
        let mut allocated_output = Self::round(new_output, granularity)?;
        for (id, fields) in outputs {
            require(fields[2] > 0, "managed output reservation")?;
            materialized = add(materialized, fields[2])?;
            allocated_output = add(allocated_output, Self::round(fields[2], granularity)?)?;
            let dir = self.paths(&id, true)?.0;
            if !absent(&dir)? {
                let mut observed = 0;
                for entry in fs::read_dir(dir)? {
                    let path = entry?.path();
                    identity(&path, self.uid, false)?;
                    observed = add(observed, fs::symlink_metadata(path)?.len())?;
                }
                require(observed <= fields[2], "managed retained output bound")?;
            }
        }
        if require_admission {
            require(
                count <= self.config.max_caches,
                "managed cache count exhausted",
            )?;
            require(
                database <= self.config.max_database_bytes,
                "managed total database budget exhausted",
            )?;
            require(
                materialized <= self.config.max_materialized_bytes,
                "managed materialization budget exhausted",
            )?;
        }
        let baseline = runtime_root::census(&self.root, self.uid, &mut 0, self.deadline)?;
        // Conservatively retain the entire future reservation even for bytes
        // already observed by census; there is no guessed subtraction/refund.
        future = add(future, allocated_output)?;
        let metadata = extra_entries
            .checked_mul(granularity)
            .ok_or(CellErrorV1::Invalid("managed metadata overflow"))?;
        let peak = add(add(add(baseline, self.outstanding)?, future)?, metadata)?;
        if require_admission {
            require(
                peak <= self.config.max_owned_bytes,
                "managed same-owner peak admission",
            )?;
        }
        let within_configured_limits = count <= self.config.max_caches
            && database <= self.config.max_database_bytes
            && materialized <= self.config.max_materialized_bytes
            && peak <= self.config.max_owned_bytes;
        Ok(CellManagedRootUsageV1 {
            registered_caches: count,
            reserved_database_bytes: database,
            reserved_materialized_bytes: materialized,
            census_bytes: baseline,
            outstanding_owned_bytes: self.outstanding,
            projected_peak_bytes: peak,
            within_configured_limits,
        })
    }

    pub fn usage(&self) -> CellResultV1<CellManagedRootUsageV1> {
        self.budget(None, 0, 0)
    }

    fn cache_is_new(&self, id: &str, config: CellCacheConfigV4) -> CellResultV1<bool> {
        config.validate()?;
        let (dir, record, _) = self.paths(id, false)?;
        if absent(&record)? {
            require(
                absent(&dir)?,
                "managed cache directory without registration",
            )?;
            Ok(true)
        } else {
            let fields = read_values(&record, b"CMRC1\0", 6, self.uid)?;
            require(
                Self::terms(&fields)? == config,
                "managed immutable cache config",
            )?;
            require(
                identity(&dir, self.uid, true)? == fields[..2],
                "managed registered directory identity",
            )?;
            Ok(false)
        }
    }

    /// Joint refusal happens before either cache or output registration.
    pub fn admit(
        &self,
        cache: &str,
        config: CellCacheConfigV4,
        output: Option<(&str, u64)>,
    ) -> CellResultV1<()> {
        let new = self.cache_is_new(cache, config)?;
        let bytes = if let Some((id, bytes)) = output {
            require(bytes > 0, "managed output positive reservation")?;
            let (dir, record, file_id) = self.paths(id, true)?;
            require(
                absent(&dir)? && absent(&record)? && absent(&file_id)?,
                "managed output operation already reserved",
            )?;
            bytes
        } else {
            0
        };
        self.budget(
            new.then_some(config),
            bytes,
            if new { 8 } else { 0 } + if output.is_some() { 5 } else { 0 },
        )?;
        Ok(())
    }

    pub fn cache_path(&self, id: &str) -> CellResultV1<PathBuf> {
        Ok(self.paths(id, false)?.0.join("cache.db"))
    }

    pub fn output_path(&self, id: &str) -> CellResultV1<PathBuf> {
        Ok(self.paths(id, true)?.0.join("payload"))
    }

    pub fn open_cache<'a>(
        &'a self,
        id: &str,
        config: CellCacheConfigV4,
    ) -> CellResultV1<CellManagedCacheV1<'a>> {
        let new = self.cache_is_new(id, config)?;
        self.budget(new.then_some(config), 0, if new { 8 } else { 0 })?;
        let (dir, record, file_id) = self.paths(id, false)?;
        if new {
            fs::DirBuilder::new().mode(0o700).create(&dir)?;
            let mut fields = identity(&dir, self.uid, true)?.to_vec();
            fields.extend([
                config.max_database_bytes,
                config.max_logical_bytes,
                config.max_chunk_rows,
                config.max_manifest_rows,
            ]);
            write_new(&record, b"CMRC1\0", &fields)?;
        }
        let path = dir.join("cache.db");
        if !absent(&file_id)? {
            let expected = read_values(&file_id, b"CMRI1\0", 2, self.uid)?;
            require(
                identity(&path, self.uid, false)? == expected[..],
                "managed registered cache file identity",
            )?;
        }
        let store = CellStoreV1::open(&path, config)?;
        if absent(&file_id)? {
            write_new(&file_id, b"CMRI1\0", &identity(&path, self.uid, false)?)?;
        }
        self.usage()?;
        Ok(CellManagedCacheV1 {
            store,
            _owner: self,
        })
    }

    /// The complete output reservation survives success, failure and drop.
    /// A retry cannot mint a fresh reservation for an existing operation id.
    pub fn reserve_output(&self, id: &str, max_bytes: u64) -> CellResultV1<PathBuf> {
        require(max_bytes > 0, "managed output positive reservation")?;
        let (dir, record, file_id) = self.paths(id, true)?;
        require(
            absent(&dir)? && absent(&record)? && absent(&file_id)?,
            "managed output operation already reserved",
        )?;
        self.budget(None, max_bytes, 5)?;
        fs::DirBuilder::new().mode(0o700).create(&dir)?;
        let mut fields = identity(&dir, self.uid, true)?.to_vec();
        fields.push(max_bytes);
        write_new(&record, b"CMRO1\0", &fields)?;
        Ok(dir.join("payload"))
    }

    /// Bind the actual published inode after the original materializer succeeds.
    /// Failure here leaves all bytes and the original reservation for inspection.
    pub fn finish_output(&self, id: &str) -> CellResultV1<()> {
        self.check_deadline()?;
        let (dir, record, file_id) = self.paths(id, true)?;
        let fields = read_values(&record, b"CMRO1\0", 3, self.uid)?;
        require(
            identity(&dir, self.uid, true)? == fields[..2],
            "managed registered directory identity",
        )?;
        let path = dir.join("payload");
        let observed = identity(&path, self.uid, false)?;
        require(
            fs::metadata(&path)?.len() <= fields[2],
            "managed output declared bound",
        )?;
        if absent(&file_id)? {
            write_new(&file_id, b"CMRI1\0", &observed)?;
        } else {
            require(
                read_values(&file_id, b"CMRI1\0", 2, self.uid)? == observed,
                "managed registered output file identity",
            )?;
        }
        self.usage()?;
        Ok(())
    }

    /// Explicit, cooperative release. The immutable registration remains charged
    /// until all allowed registered files and their original directory are
    /// deleted and the parent is synced. Unknown partials/identities refuse.
    /// All managed handles must have closed; outstanding external costs remain
    /// the caller's explicit input. This cannot reclaim held external extents.
    pub fn release_cache(&mut self, id: &str) -> CellResultV1<bool> {
        self.release(id, false)
    }
    pub fn release_output(&mut self, id: &str) -> CellResultV1<bool> {
        self.release(id, true)
    }
    fn release(&mut self, id: &str, output: bool) -> CellResultV1<bool> {
        self.check_deadline()?;
        let (dir, record, file_id) = self.paths(id, output)?;
        if absent(&record)? {
            require(
                absent(&dir)? && absent(&file_id)?,
                "managed unregistered release",
            )?;
            return Ok(false);
        }
        let fields = read_values(
            &record,
            if output { b"CMRO1\0" } else { b"CMRC1\0" },
            if output { 3 } else { 6 },
            self.uid,
        )?;
        if !absent(&dir)? {
            require(
                identity(&dir, self.uid, true)? == fields[..2],
                "managed registered directory identity",
            )?;
            let payload = dir.join(if output { "payload" } else { "cache.db" });
            if !absent(&payload)? {
                require(!absent(&file_id)?, "managed unresolved file identity")?;
                require(
                    identity(&payload, self.uid, false)?
                        == read_values(&file_id, b"CMRI1\0", 2, self.uid)?[..],
                    "managed registered file identity",
                )?;
            }
            let allowed: &[&str] = if output {
                &["payload"]
            } else {
                &[
                    "cache.db",
                    "cache.db-wal",
                    "cache.db-shm",
                    "cache.db-journal",
                    "cache.db-writer-lock-v4",
                ]
            };
            let mut paths = Vec::new();
            for entry in fs::read_dir(&dir)? {
                self.check_deadline()?;
                let entry = entry?;
                let filename = entry.file_name();
                require(
                    filename.to_str().is_some_and(|n| allowed.contains(&n)),
                    "managed unresolved partial or foreign file",
                )?;
                identity(&entry.path(), self.uid, false)?;
                paths.push(entry.path());
            }
            // Entire removal plan validates before the first mutation.
            for path in paths {
                fs::remove_file(path)?;
            }
            File::open(&dir)?.sync_all()?;
            fs::remove_dir(&dir)?;
            File::open(self.parent(output))?.sync_all()?;
        }
        File::open(self.parent(output))?.sync_all()?;
        // Directory absence is durable before accounting is released. A crash
        // before these last removals overcharges and is safely retryable.
        if !absent(&file_id)? {
            fs::remove_file(&file_id)?;
        }
        fs::remove_file(&record)?;
        File::open(self.parent(output))?.sync_all()?;
        self.measure(None, 0, 0, false)?;
        Ok(true)
    }
}

#[cfg(test)]
#[path = "managed_root_tests.rs"]
mod tests;
