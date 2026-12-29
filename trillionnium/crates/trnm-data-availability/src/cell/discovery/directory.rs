//! Fixed-capacity replay high water. Expiry does not delete identities or release
//! their quotas. This local owner does not resist complete host/database rollback.
use super::directory_wait::{lock_before, with_sqlite_deadline};
use super::*;
#[cfg(unix)]
use fs2::FileExt;
#[cfg(unix)]
use rusqlite::OpenFlags;
use rusqlite::{params, Connection, OptionalExtension, TransactionBehavior};
#[cfg(unix)]
use std::{fs::OpenOptions, time::Duration};
use std::{
    fs::{self, File},
    net::IpAddr,
    path::{Path, PathBuf},
    sync::Mutex,
    time::Instant,
};

const APPLICATION: i64 = 0x4344_5031;
const MAX_IDENTITIES: u64 = 512;
const MAX_OWNER: u64 = 16;
const MAX_MANIFEST: u64 = 16;
const MAX_SOURCE: u64 = 64;
const MAX_PREFIX: u64 = 128;
const MAX_PAGES: u64 = 4096;
const META: &str="CREATE TABLE discovery_meta_v1 (singleton INTEGER PRIMARY KEY CHECK(singleton=1),context BLOB NOT NULL CHECK(length(context)=128),clock BLOB NOT NULL CHECK(length(clock)=8),revision BLOB NOT NULL CHECK(length(revision)=8)) STRICT";
const RECORDS: &str="CREATE TABLE discovery_providers_v1 (manifest BLOB NOT NULL CHECK(length(manifest)=32),owner BLOB NOT NULL CHECK(length(owner)=32),sequence BLOB NOT NULL CHECK(length(sequence)=8),wire BLOB NOT NULL CHECK(length(wire)=335),digest BLOB NOT NULL CHECK(length(digest)=32),source BLOB NOT NULL CHECK(length(source)=17),prefix BLOB NOT NULL CHECK(length(prefix)=17),PRIMARY KEY(manifest,owner)) STRICT";

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellProviderDirectoryUsageV1 {
    pub retained_identities: u64,
    pub maximum_identities: u64,
    pub retained_wire_bytes: u64,
    pub database_bytes: u64,
    pub maximum_database_bytes: u64,
    /// Main DB pages are bounded; this is not a total disk/RSS reservation.
    /// DELETE rollback journal, filesystem metadata, SQLite buffers and
    /// transient query/signature allocations are reported as outside this cap.
    pub database_bound_includes_journal_or_rss: bool,
}

enum LookupClock {
    Advance,
    ReuseConfirmed,
    ClientFollowUp(u64),
}

// Binds pure follow-up reads to one request and its original absolute deadline.
// This carries no rows, lease or network budget across operations.
pub(super) struct ClientReads<'a> {
    directory: &'a CellProviderDirectoryV1,
    request: CellDiscoveryRequestV1,
    deadline: Instant,
    revision: u64,
}

impl ClientReads<'_> {
    pub(super) fn records(&mut self, now: u64) -> CellResultV1<Vec<CellProviderRecordV1>> {
        let (rows, revision) = self.directory.lookup(
            self.request,
            now,
            self.deadline,
            LookupClock::ClientFollowUp(self.revision),
        )?;
        self.revision = revision;
        Ok(rows)
    }

    pub(super) fn accept_verified(
        &mut self,
        record: &CellProviderRecordV1,
        source: IpAddr,
        now: u64,
        expiry: Instant,
    ) -> CellResultV1<()> {
        require(
            record.statement.request == self.request,
            "discovery immutable pin",
        )?;
        self.revision =
            self.directory
                .accept_revision(record, source, now, self.deadline.min(expiry))?;
        Ok(())
    }
}

struct State {
    db: Connection,
    observed_revision: u64,
}
pub struct CellProviderDirectoryV1 {
    context: CellDiscoveryContextV1,
    path: PathBuf,
    identity: File,
    state: Mutex<State>,
}

impl CellProviderDirectoryV1 {
    /// This development owner currently requires Unix file identity and locking.
    /// Unsupported platforms fail before opening or creating any path.
    #[cfg(not(unix))]
    pub fn open(_path: &Path, _context: CellDiscoveryContextV1) -> CellResultV1<Self> {
        Err(CellErrorV1::Invalid("discovery file identity unsupported"))
    }

    #[cfg(unix)]
    pub fn open(path: &Path, context: CellDiscoveryContextV1) -> CellResultV1<Self> {
        context.validate()?;
        let parent = path
            .parent()
            .filter(|p| !p.as_os_str().is_empty())
            .unwrap_or(Path::new("."))
            .canonicalize()?;
        let path = parent.join(
            path.file_name()
                .ok_or(CellErrorV1::Invalid("discovery directory path"))?,
        );
        let mut options = OpenOptions::new();
        options.read(true).write(true).create(true).truncate(false);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options
                .mode(0o600)
                .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK);
        }
        let identity = options.open(&path)?;
        FileExt::try_lock_exclusive(&identity)?;
        check_identity(&path, &identity)?;
        // SQLite opens this path separately: the retained File is not proof of
        // SQLite's own descriptor identity. These checks detect an observed
        // stable replacement, not an adversarial A -> B -> A swap during open.
        // The hosting filesystem namespace must not be controlled by an attacker.
        let mut db = Connection::open_with_flags(
            &path,
            OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_NOFOLLOW,
        )?;
        db.busy_timeout(Duration::from_millis(100))?;
        db.pragma_update(None, "trusted_schema", false)?;
        let app: i64 = db.pragma_query_value(None, "application_id", |r| r.get(0))?;
        let version: i64 = db.pragma_query_value(None, "user_version", |r| r.get(0))?;
        if app == 0 && version == 0 {
            let count: i64 =
                db.query_row("SELECT count(*) FROM sqlite_schema", [], |r| r.get(0))?;
            require(count == 0, "foreign discovery database")?;
            db.pragma_update(None, "page_size", 4096)?;
            db.pragma_update(None, "journal_mode", "DELETE")?;
            db.pragma_update(None, "synchronous", "FULL")?;
            let tx = db.transaction_with_behavior(TransactionBehavior::Immediate)?;
            tx.execute_batch(META)?;
            tx.execute_batch(RECORDS)?;
            tx.pragma_update(None, "application_id", APPLICATION)?;
            tx.pragma_update(None, "user_version", 1)?;
            require(
                tx.execute(
                    "INSERT INTO discovery_meta_v1 VALUES(1,?1,?2,?3)",
                    params![
                        context.encode(),
                        wall_now()?.as_secs().to_be_bytes().as_slice(),
                        0u64.to_be_bytes().as_slice()
                    ],
                )? == 1,
                "discovery initial metadata",
            )?;
            tx.commit()?;
            File::open(&parent)?.sync_all()?;
        }
        db.pragma_update(None, "synchronous", "FULL")?;
        db.pragma_update(None, "max_page_count", MAX_PAGES)?;
        db.pragma_update(None, "cache_size", -2048)?;
        db.pragma_update(None, "mmap_size", 0)?;
        // Use one read snapshot for the final open checks. All connection
        // settings and any initialization commit precede this transaction.
        let readback = db.transaction()?;
        validate_schema(&readback)?;
        let (_, revision) = metadata(&readback, context)?;
        readback.commit()?;
        check_identity(&path, &identity)?;
        Ok(Self {
            context,
            path,
            identity,
            state: Mutex::new(State {
                db,
                observed_revision: revision,
            }),
        })
    }

    pub fn usage(&self) -> CellResultV1<CellProviderDirectoryUsageV1> {
        self.identity()?;
        let state = self
            .state
            .lock()
            .map_err(|_| CellErrorV1::Invalid("discovery owner poisoned"))?;
        validate_schema(&state.db)?;
        metadata(&state.db, self.context)?;
        let retained: u64 =
            state
                .db
                .query_row("SELECT count(*) FROM discovery_providers_v1", [], |r| {
                    r.get(0)
                })?;
        require(retained <= MAX_IDENTITIES, "discovery capacity integrity")?;
        let pages: u64 = state
            .db
            .pragma_query_value(None, "page_count", |r| r.get(0))?;
        self.identity()?;
        Ok(CellProviderDirectoryUsageV1 {
            retained_identities: retained,
            maximum_identities: MAX_IDENTITIES,
            retained_wire_bytes: retained * CELL_PROVIDER_RECORD_BYTES_V1 as u64,
            database_bytes: pages * 4096,
            maximum_database_bytes: MAX_PAGES * 4096,
            database_bound_includes_journal_or_rss: false,
        })
    }
    fn identity(&self) -> CellResultV1<()> {
        check_identity(&self.path, &self.identity)
    }

    // Called only after the network boundary verifies the actual signed record.
    // The source is the accepted socket or the queried bootstrap, never a field
    // supplied by an advertiser. No network operation occurs while this locks.
    pub(super) fn accept_verified(
        &self,
        record: &CellProviderRecordV1,
        source: IpAddr,
        now: u64,
        deadline: Instant,
    ) -> CellResultV1<()> {
        self.accept_revision(record, source, now, deadline)
            .map(|_| ())
    }

    fn accept_revision(
        &self,
        record: &CellProviderRecordV1,
        source: IpAddr,
        now: u64,
        deadline: Instant,
    ) -> CellResultV1<u64> {
        check_deadline(deadline)?;
        record.shape()?;
        record.live_at(now)?;
        require(
            record.statement.request.context == self.context,
            "discovery directory context",
        )?;
        self.identity()?;
        let mut state = cell_discovery_timing!(
            "directory_owner_lock",
            deadline,
            lock_before(&self.state, deadline)
        )?;
        let State {
            db,
            observed_revision,
        } = &mut *state;
        let minimum = *observed_revision;
        with_sqlite_deadline(db, deadline, |db, wait| {
            let tx = cell_discovery_timing!(
                "directory_begin_immediate",
                deadline,
                db.transaction_with_behavior(TransactionBehavior::Immediate)
            )?;
            wait.before_sql(&tx)?;
            validate_schema(&tx)?;
            let (clock, revision) = metadata(&tx, self.context)?;
            require(
                now >= clock && revision >= minimum,
                "discovery clock/revision rollback",
            )?;
            check_deadline(deadline)?;
            let prior = stored_with_record(
                &tx,
                record.statement.request.manifest,
                record.statement.owner,
            )?;
            let source = match source {
                IpAddr::V6(ip) => ip.to_ipv4_mapped().map(IpAddr::V4).unwrap_or(source),
                _ => source,
            };
            let mut origin = ip_bytes(source);
            let mut prefix = source_prefix(source);
            let wire = record.encode();
            let digest = record.digest();
            let sequence = record.statement.sequence.to_be_bytes();
            check_deadline(deadline)?;
            if let Some((prior, old)) = &prior {
                origin = prior.source;
                prefix = prior.prefix;
                require(
                    old.statement.request == record.statement.request,
                    "discovery immutable pin",
                )?;
                require(
                    record.statement.sequence >= old.statement.sequence,
                    "discovery sequence replay",
                )?;
                if record.statement.sequence == old.statement.sequence {
                    require(prior.wire == wire, "discovery sequence equivocation")?;
                } else {
                    require(tx.execute("UPDATE discovery_providers_v1 SET sequence=?1,wire=?2,digest=?3 WHERE manifest=?4 AND owner=?5 AND sequence=?6 AND digest=?7",params![sequence.as_slice(),&wire,digest.as_slice(),record.statement.request.manifest.as_slice(),record.statement.owner.as_slice(),prior.sequence.to_be_bytes().as_slice(),prior.digest.as_slice()])?==1,"discovery sequence CAS")?;
                }
            } else {
                let counts:(u64,u64,u64,u64,u64)=tx.query_row("SELECT count(*),coalesce(sum(owner=?1),0),coalesce(sum(manifest=?2),0),coalesce(sum(source=?3),0),coalesce(sum(prefix=?4),0) FROM discovery_providers_v1",params![record.statement.owner.as_slice(),record.statement.request.manifest.as_slice(),origin.as_slice(),prefix.as_slice()],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?,r.get(4)?)))?;
                require(
                    counts.0 < MAX_IDENTITIES
                        && counts.1 < MAX_OWNER
                        && counts.2 < MAX_MANIFEST
                        && counts.3 < MAX_SOURCE
                        && counts.4 < MAX_PREFIX,
                    "discovery identity capacity",
                )?;
                require(
                    tx.execute(
                        "INSERT INTO discovery_providers_v1 VALUES(?1,?2,?3,?4,?5,?6,?7)",
                        params![
                            record.statement.request.manifest.as_slice(),
                            record.statement.owner.as_slice(),
                            sequence.as_slice(),
                            &wire,
                            digest.as_slice(),
                            origin.as_slice(),
                            prefix.as_slice()
                        ],
                    )? == 1,
                    "discovery record insert",
                )?;
            }
            check_deadline(deadline)?;
            let next = cell_discovery_timing!(
                "directory_clock_cas",
                deadline,
                advance_clock(&tx, clock, revision, now)
            )?;
            validate_schema(&tx)?;
            let expected = Stored {
                sequence: record.statement.sequence,
                wire,
                digest,
                source: origin,
                prefix,
            };
            require(
                stored(
                    &tx,
                    record.statement.request.manifest,
                    record.statement.owner,
                )?
                .as_ref()
                    == Some(&expected),
                "discovery transaction readback",
            )?;
            require(
                metadata(&tx, self.context)? == (now, next),
                "discovery transaction clock readback",
            )?;
            self.identity()?;
            wait.before_sql(&tx)?;
            cell_discovery_timing!("directory_write_commit", deadline, tx.commit())?;
            #[cfg(all(test, unix))]
            late_commit_tests::after_commit(deadline);
            // The durable high water remains committed on a failed post-COMMIT
            // check. Retry reconciles it; no caller receives a fabricated ACK.
            self.identity()?;
            wait.before_sql(db)?;
            let readback =
                cell_discovery_timing!("directory_readback_begin", deadline, db.transaction())?;
            wait.before_sql(&readback)?;
            validate_schema(&readback)?;
            require(
                metadata(&readback, self.context)? == (now, next)
                    && stored(
                        &readback,
                        record.statement.request.manifest,
                        record.statement.owner,
                    )?
                    .as_ref()
                        == Some(&expected),
                "discovery committed readback",
            )?;
            wait.before_sql(&readback)?;
            cell_discovery_timing!("directory_readback_commit", deadline, readback.commit())?;
            self.identity()?;
            *observed_revision = next;
            check_deadline(deadline)?;
            Ok(next)
        })
    }

    pub(super) fn begin_client_reads(
        &self,
        request: CellDiscoveryRequestV1,
        now: u64,
        deadline: Instant,
    ) -> CellResultV1<ClientReads<'_>> {
        // Always advance at the start. Local rows never supply a candidate.
        let (_, revision) = self.lookup(request, now, deadline, LookupClock::Advance)?;
        Ok(ClientReads {
            directory: self,
            request,
            deadline,
            revision,
        })
    }

    pub(super) fn records(
        &self,
        request: CellDiscoveryRequestV1,
        now: u64,
        deadline: Instant,
    ) -> CellResultV1<Vec<CellProviderRecordV1>> {
        self.lookup(request, now, deadline, LookupClock::Advance)
            .map(|(rows, _)| rows)
    }

    // A server reply may reuse an already durable seconds-level floor.
    // Its revision tracks durable updates, not a count of requests served.
    // A client acceptance, publication or new wall second always uses the CAS.
    pub(super) fn records_for_reply(
        &self,
        request: CellDiscoveryRequestV1,
        now: u64,
        deadline: Instant,
    ) -> CellResultV1<Vec<CellProviderRecordV1>> {
        self.lookup(request, now, deadline, LookupClock::ReuseConfirmed)
            .map(|(rows, _)| rows)
    }

    fn lookup(
        &self,
        request: CellDiscoveryRequestV1,
        now: u64,
        deadline: Instant,
        policy: LookupClock,
    ) -> CellResultV1<(Vec<CellProviderRecordV1>, u64)> {
        check_deadline(deadline)?;
        self.identity()?;
        request.validate()?;
        require(
            request.context == self.context,
            "discovery directory context",
        )?;
        let mut state = cell_discovery_timing!(
            "directory_owner_lock",
            deadline,
            lock_before(&self.state, deadline)
        )?;
        let State {
            db,
            observed_revision,
        } = &mut *state;
        let minimum = *observed_revision;
        with_sqlite_deadline(db, deadline, |db, wait| {
            let tx = cell_discovery_timing!(
                "directory_begin_immediate",
                deadline,
                db.transaction_with_behavior(TransactionBehavior::Immediate)
            )?;
            wait.before_sql(&tx)?;
            validate_schema(&tx)?;
            let (clock, revision) = metadata(&tx, self.context)?;
            require(
                now >= clock && revision >= minimum,
                "discovery clock/revision rollback",
            )?;
            // A still-valid signed old wire is not the current high water. Read
            // every returned row through the same key/sequence/digest checks as a
            // publication; accepting wire alone would hide a partial SQL rewind.
            // Only the first snapshot supplies returned records. The second
            // still resolves and checks each row independently.
            let mut records = Vec::new();
            let rows = cell_discovery_timing!(
                "directory_rows",
                deadline,
                manifest_rows(&tx, request.manifest, deadline, Some(&mut records))
            )?;
            for record in &records {
                check_deadline(deadline)?;
                require(
                    record.statement.request.context == self.context,
                    "discovery stored namespace",
                )?;
            }
            check_deadline(deadline)?;
            // Always keep BEGIN IMMEDIATE, the original commit deadline and
            // the independent post-commit snapshot. Only skip the metadata
            // write when this owner already observed exactly this revision.
            // A late commit, uninitialized floor or overflow must not bypass CAS.
            let reusable = match policy {
                LookupClock::Advance => false,
                LookupClock::ReuseConfirmed => true,
                LookupClock::ClientFollowUp(confirmed) => confirmed == revision,
            };
            let next = if reusable
                && now == clock
                && revision == minimum
                && (1..u64::MAX).contains(&revision)
            {
                #[cfg(all(test, unix))]
                super::timing_probe::mark("directory_reuse_floor", Some(deadline), 1);
                revision
            } else {
                cell_discovery_timing!(
                    "directory_clock_cas",
                    deadline,
                    advance_clock(&tx, clock, revision, now)
                )?
            };
            validate_schema(&tx)?;
            require(
                metadata(&tx, self.context)? == (now, next),
                "discovery lookup clock readback",
            )?;
            self.identity()?;
            wait.before_sql(&tx)?;
            cell_discovery_timing!("directory_write_commit", deadline, tx.commit())?;
            #[cfg(all(test, unix))]
            late_commit_tests::after_commit(deadline);
            self.identity()?;
            wait.before_sql(db)?;
            let readback =
                cell_discovery_timing!("directory_readback_begin", deadline, db.transaction())?;
            wait.before_sql(&readback)?;
            validate_schema(&readback)?;
            require(
                metadata(&readback, self.context)? == (now, next)
                    && cell_discovery_timing!(
                        "directory_readback_rows",
                        deadline,
                        manifest_rows(&readback, request.manifest, deadline, None)
                    )? == rows,
                "discovery committed lookup readback",
            )?;
            wait.before_sql(&readback)?;
            cell_discovery_timing!("directory_readback_commit", deadline, readback.commit())?;
            self.identity()?;
            *observed_revision = next;
            check_deadline(deadline)?;
            Ok((records, next))
        })
    }
}

#[derive(PartialEq, Eq)]
struct Stored {
    sequence: u64,
    wire: Vec<u8>,
    digest: CellDigestV1,
    source: [u8; 17],
    prefix: [u8; 17],
}
impl Stored {
    fn record(&self) -> CellResultV1<CellProviderRecordV1> {
        let record = CellProviderRecordV1::decode(&self.wire)?;
        require(
            record.digest() == self.digest && record.statement.sequence == self.sequence,
            "discovery stored identity",
        )?;
        Ok(record)
    }
}
fn manifest_rows(
    db: &Connection,
    manifest: CellDigestV1,
    deadline: Instant,
    mut output: Option<&mut Vec<CellProviderRecordV1>>,
) -> CellResultV1<Vec<(CellDigestV1, Stored)>> {
    check_deadline(deadline)?;
    let owners = {
        let mut query=db.prepare_cached("SELECT substr(owner,1,33) FROM discovery_providers_v1 WHERE manifest=?1 ORDER BY owner LIMIT 17")?;
        let rows = query.query_map([manifest.as_slice()], |r| r.get::<_, Vec<u8>>(0))?;
        rows.collect::<Result<Vec<_>, _>>()?
    };
    require(
        owners.len() <= MAX_MANIFEST as usize,
        "discovery manifest capacity integrity",
    )?;
    if let Some(out) = &mut output {
        out.reserve_exact(owners.len());
    }
    owners
        .into_iter()
        .map(|owner| {
            check_deadline(deadline)?;
            let owner = fixed(owner)?;
            let (row, record) = stored_with_record(db, manifest, owner)?
                .ok_or(CellErrorV1::Invalid("discovery missing stored row"))?;
            if let Some(out) = &mut output {
                out.push(record);
            }
            Ok((owner, row))
        })
        .collect()
}
// Keep only compiled SELECTs for row, metadata and schema reads. Each
// invocation binds its own values and steps against the current snapshot.
// PRAGMAs stay uncached and every post-commit read uses a new transaction.
type RawStored = (Vec<u8>, Vec<u8>, Vec<u8>, Vec<u8>, Vec<u8>);
fn stored(
    db: &Connection,
    manifest: CellDigestV1,
    owner: CellDigestV1,
) -> CellResultV1<Option<Stored>> {
    Ok(stored_with_record(db, manifest, owner)?.map(|(row, _)| row))
}
fn stored_with_record(
    db: &Connection,
    manifest: CellDigestV1,
    owner: CellDigestV1,
) -> CellResultV1<Option<(Stored, CellProviderRecordV1)>> {
    let raw:Option<RawStored>=db.prepare_cached("SELECT substr(sequence,1,9),substr(wire,1,336),substr(digest,1,33),substr(source,1,18),substr(prefix,1,18) FROM discovery_providers_v1 WHERE manifest=?1 AND owner=?2")?.query_row(params![manifest.as_slice(),owner.as_slice()],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?,r.get(4)?))).optional()?;
    raw.map(|(sequence, wire, digest, source, prefix)| {
        let out = Stored {
            sequence: u64::from_be_bytes(fixed(sequence)?),
            wire,
            digest: fixed(digest)?,
            source: fixed(source)?,
            prefix: fixed(prefix)?,
        };
        let record = out.record()?;
        require(
            record.statement.request.manifest == manifest && record.statement.owner == owner,
            "discovery stored key",
        )?;
        let mut endpoint = [0; 19];
        endpoint[..17].copy_from_slice(&out.source);
        endpoint[18] = 1;
        let source = decode_endpoint(endpoint)?.ip();
        require(
            ip_bytes(source) == out.source && source_prefix(source) == out.prefix,
            "discovery stored source prefix",
        )?;
        Ok((out, record))
    })
    .transpose()
}
fn fixed<const N: usize>(bytes: Vec<u8>) -> CellResultV1<[u8; N]> {
    bytes
        .try_into()
        .map_err(|_| CellErrorV1::Invalid("discovery stored field length"))
}
fn metadata(db: &Connection, context: CellDiscoveryContextV1) -> CellResultV1<(u64, u64)> {
    let (actual,clock,revision):(Vec<u8>,Vec<u8>,Vec<u8>)=db.prepare_cached("SELECT substr(context,1,129),substr(clock,1,9),substr(revision,1,9) FROM discovery_meta_v1 WHERE singleton=1")?.query_row([],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?)))?;
    require(actual == context.encode(), "discovery persisted namespace")?;
    Ok((
        u64::from_be_bytes(fixed(clock)?),
        u64::from_be_bytes(fixed(revision)?),
    ))
}
fn advance_clock(db: &Connection, clock: u64, revision: u64, now: u64) -> CellResultV1<u64> {
    let next = revision
        .checked_add(1)
        .ok_or(CellErrorV1::Invalid("discovery revision overflow"))?;
    require(db.execute("UPDATE discovery_meta_v1 SET clock=?1,revision=?2 WHERE singleton=1 AND clock=?3 AND revision=?4",params![now.to_be_bytes().as_slice(),next.to_be_bytes().as_slice(),clock.to_be_bytes().as_slice(),revision.to_be_bytes().as_slice()])?==1,"discovery clock CAS")?;
    Ok(next)
}
fn validate_schema(db: &Connection) -> CellResultV1<()> {
    let app: i64 = db.pragma_query_value(None, "application_id", |r| r.get(0))?;
    let version: i64 = db.pragma_query_value(None, "user_version", |r| r.get(0))?;
    let journal: String = db.pragma_query_value(None, "journal_mode", |r| r.get(0))?;
    let page: u64 = db.pragma_query_value(None, "page_size", |r| r.get(0))?;
    let maximum: u64 = db.pragma_query_value(None, "max_page_count", |r| r.get(0))?;
    let pages: u64 = db.pragma_query_value(None, "page_count", |r| r.get(0))?;
    require(
        app == APPLICATION
            && version == 1
            && journal == "delete"
            && page == 4096
            && maximum == MAX_PAGES
            && pages <= MAX_PAGES,
        "discovery live namespace/resource mode",
    )?;
    let mut query=db.prepare_cached("SELECT type,substr(name,1,64),substr(tbl_name,1,64),substr(sql,1,2048) FROM sqlite_schema ORDER BY name LIMIT 4")?;
    let actual = query
        .query_map([], |r| {
            Ok((
                r.get::<_, String>(0)?,
                r.get::<_, String>(1)?,
                r.get::<_, String>(2)?,
                r.get::<_, Option<String>>(3)?,
            ))
        })?
        .collect::<Result<Vec<_>, _>>()?;
    let expected = vec![
        (
            "table".into(),
            "discovery_meta_v1".into(),
            "discovery_meta_v1".into(),
            Some(META.into()),
        ),
        (
            "table".into(),
            "discovery_providers_v1".into(),
            "discovery_providers_v1".into(),
            Some(RECORDS.into()),
        ),
        (
            "index".into(),
            "sqlite_autoindex_discovery_providers_v1_1".into(),
            "discovery_providers_v1".into(),
            None,
        ),
    ];
    require(actual == expected, "discovery live schema")
}
fn source_prefix(ip: IpAddr) -> [u8; 17] {
    let mut key = ip_bytes(ip);
    if ip.is_ipv4() {
        key[16] = 0;
    } else {
        key[9..].fill(0);
    }
    key
}
fn check_identity(path: &Path, file: &File) -> CellResultV1<()> {
    let named = fs::symlink_metadata(path)?;
    let opened = file.metadata()?;
    require(
        named.is_file() && opened.is_file(),
        "discovery database type",
    )?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        require(
            named.dev() == opened.dev() && named.ino() == opened.ino() && opened.nlink() == 1,
            "discovery database identity",
        )
    }
    #[cfg(not(unix))]
    {
        Err(CellErrorV1::Invalid("discovery file identity unsupported"))
    }
}

#[cfg(all(test, unix))]
mod deadline_fixture {
    use super::*;

    pub(super) type Directory = CellProviderDirectoryV1;
    pub(super) type Record = CellProviderRecordV1;
    pub(super) const META_TABLE: &str = "discovery_meta_v1";
    pub(super) const RECORD_TABLE: &str = "discovery_providers_v1";

    pub(super) fn fixture(path: &Path) -> (Directory, Record, Record, u64) {
        let context = CellDiscoveryContextV1 {
            namespace: [81; 32],
            network: [82; 32],
            parameters: [83; 32],
            genesis: [84; 32],
        };
        let request = CellDiscoveryRequestV1 {
            context,
            cell_context: [85; 32],
            manifest: [86; 32],
        };
        let directory = Directory::open(path, context).unwrap();
        let now = wall_now().unwrap().as_secs();
        let key = SigningKey::from_bytes(&[87; 32]);
        let record = |sequence| {
            CellProviderRecordV1::sign(
                CellProviderStatementV1 {
                    request,
                    owner: key.verifying_key().to_bytes(),
                    endpoint: "127.0.0.1:19081".parse().unwrap(),
                    sequence,
                    issued_unix_seconds: now,
                    expires_unix_seconds: now + 240,
                },
                &key,
            )
            .unwrap()
        };
        (directory, record(1), record(2), now)
    }
}

#[cfg(all(test, unix))]
mod deadline_tests {
    crate::cell::discovery::directory_deadline_tests::declare_tests!();
}

#[cfg(all(test, unix))]
mod same_clock_tests {
    use super::*;

    #[test]
    fn server_lookup_reuses_only_a_confirmed_clock_and_rechecks_after_reopen() {
        let root = tempfile::tempdir().unwrap();
        let path = root.path().join("rendezvous");
        let (directory, first, next, now) = deadline_fixture::fixture(&path);
        let context = first.statement.request.context;
        let request = first.statement.request;
        let deadline = || Instant::now() + Duration::from_secs(10);
        let source = first.statement.endpoint.ip();
        let state = |d: &CellProviderDirectoryV1| {
            let s = d.state.lock().unwrap();
            let (clock, revision) = metadata(&s.db, context).unwrap();
            assert_eq!(revision, s.observed_revision);
            (clock, revision, s.db.total_changes())
        };
        first.verify_signature().unwrap();
        directory
            .accept_verified(&first, source, now, deadline())
            .unwrap();
        let before = state(&directory);
        assert_eq!((before.0, before.1), (now, 1));
        let raw = fs::read(&path).unwrap();
        let lookup = |d: &CellProviderDirectoryV1, time, record: &CellProviderRecordV1| {
            let rows = d.records_for_reply(request, time, deadline()).unwrap();
            assert_eq!(rows, std::slice::from_ref(record));
        };
        lookup(&directory, now, &first);
        assert_eq!(state(&directory), before);
        assert_eq!(fs::read(&path).unwrap(), raw);
        // Standalone reads and all publications retain the original revision CAS.
        directory.records(request, now, deadline()).unwrap();
        assert_eq!(state(&directory), (now, 2, before.2 + 1));
        directory
            .accept_verified(&first, source, now, deadline())
            .unwrap();
        assert_eq!(state(&directory), (now, 3, before.2 + 2));
        lookup(&directory, now + 1, &first);
        assert_eq!(state(&directory), (now + 1, 4, before.2 + 3));
        drop(directory);
        let reopened = CellProviderDirectoryV1::open(&path, context).unwrap();
        let initial = state(&reopened);
        assert_eq!((initial.0, initial.1), (now + 1, 4));
        lookup(&reopened, now + 1, &first);
        assert_eq!(state(&reopened), initial);
        assert!(reopened
            .records_for_reply(request, now, deadline())
            .is_err());
        assert_eq!(state(&reopened), initial);
        next.verify_signature().unwrap();
        reopened
            .accept_verified(&next, source, now + 1, deadline())
            .unwrap();
        let updated = state(&reopened);
        assert_eq!((updated.0, updated.1), (now + 1, 5));
        lookup(&reopened, now + 1, &next);
        assert_eq!(state(&reopened), updated);
    }

    #[test]
    fn server_lookup_still_waits_for_commit_and_preserves_the_original_deadline() {
        let root = tempfile::tempdir().unwrap();
        let path = root.path().join("rendezvous");
        let (directory, first, _, now) = deadline_fixture::fixture(&path);
        let request = first.statement.request;
        first.verify_signature().unwrap();
        directory
            .accept_verified(
                &first,
                first.statement.endpoint.ip(),
                now,
                Instant::now() + Duration::from_secs(10),
            )
            .unwrap();
        let mut other = Connection::open(&path).unwrap();
        let read = other.transaction().unwrap();
        assert_eq!(metadata(&read, request.context).unwrap(), (now, 1));
        let result =
            directory.records_for_reply(request, now, Instant::now() + Duration::from_millis(50));
        match result {
            Err(CellErrorV1::Invalid("discovery absolute deadline")) => (),
            Err(CellErrorV1::Sql(rusqlite::Error::SqliteFailure(code, _)))
                if code.code == rusqlite::ErrorCode::DatabaseBusy => {}
            other => panic!("reader must still block COMMIT: {other:?}"),
        }
        assert_eq!(metadata(&read, request.context).unwrap(), (now, 1));
        read.rollback().unwrap();
        let rows = directory
            .records_for_reply(request, now, Instant::now() + Duration::from_secs(10))
            .unwrap();
        assert_eq!(rows, [first]);
    }
}

#[cfg(all(test, unix))]
#[test]
fn first_publication_rebinds_reads_and_reopens_without_metadata_writes() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("directory");
    let (directory, first, next, now) = deadline_fixture::fixture(&path);
    let request = first.statement.request;
    let context = request.context;
    let key = SigningKey::from_bytes(&[88; 32]);
    let second = CellProviderRecordV1::sign(
        CellProviderStatementV1 {
            request: CellDiscoveryRequestV1 {
                manifest: [89; 32],
                ..request
            },
            owner: key.verifying_key().to_bytes(),
            endpoint: first.statement.endpoint,
            sequence: 1,
            issued_unix_seconds: now,
            expires_unix_seconds: now + 240,
        },
        &key,
    )
    .unwrap();
    let publish = |d: &CellProviderDirectoryV1, record: &CellProviderRecordV1| {
        record.verify_signature().unwrap();
        let deadline = Instant::now() + Duration::from_secs(10);
        d.accept_verified(record, record.statement.endpoint.ip(), now, deadline)
            .unwrap();
    };
    let check = |d: &CellProviderDirectoryV1, revision: u64, rows: &[&CellProviderRecordV1]| {
        let state = d.state.lock().unwrap();
        assert!(state.db.is_autocommit());
        assert_eq!(state.observed_revision, revision);
        validate_schema(&state.db).unwrap();
        let sync: u64 = state
            .db
            .pragma_query_value(None, "synchronous", |r| r.get(0))
            .unwrap();
        assert_eq!(sync, 2);
        let fresh = Connection::open_with_flags(&path, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
        for db in [&state.db, &fresh] {
            assert_eq!(metadata(db, context).unwrap(), (now, revision));
            for &expected in rows {
                let pin = &expected.statement;
                let row = stored(db, pin.request.manifest, pin.owner)
                    .unwrap()
                    .unwrap();
                assert_eq!(row.record().unwrap(), *expected);
                assert_eq!(row.wire, expected.encode());
            }
        }
    };
    publish(&directory, &first);
    check(&directory, 1, &[&first]);
    publish(&directory, &second);
    check(&directory, 2, &[&second, &first]);
    drop(directory);

    let reopened = CellProviderDirectoryV1::open(&path, context).unwrap();
    check(&reopened, 2, &[&first, &second]);
    assert_eq!(reopened.state.lock().unwrap().db.total_changes(), 0);
    publish(&reopened, &next);
    check(&reopened, 3, &[&next, &second]);
    drop(reopened);

    let final_owner = CellProviderDirectoryV1::open(&path, context).unwrap();
    check(&final_owner, 3, &[&second, &next]);
    assert_eq!(final_owner.state.lock().unwrap().db.total_changes(), 0);
}

#[cfg(all(test, unix))]
mod client_read_tests;

#[cfg(all(test, unix))]
mod late_commit_tests {
    use super::*;

    thread_local! {
        static EXPIRE: std::cell::Cell<Option<Instant>> = const { std::cell::Cell::new(None) };
    }

    // Only the calling test thread can opt in, for one explicit deadline.
    // Hold the return from a real COMMIT until the original budget expires.
    pub(super) fn after_commit(deadline: Instant) {
        EXPIRE.with(|armed| {
            if let Some(expected) = armed.take() {
                assert_eq!(expected, deadline);
                std::thread::sleep(deadline.saturating_duration_since(Instant::now()));
            }
        });
    }

    #[test]
    #[ignore = "uses four real elapsed deadlines and independent SQLite snapshots"]
    fn late_commit_preserves_the_row_and_reconciles_before_clock_reuse() {
        for publish in [true, false] {
            for reopen in [false, true] {
                let root = tempfile::tempdir().unwrap();
                let path = root.path().join("directory");
                let (mut directory, first, second, now) = deadline_fixture::fixture(&path);
                let request = first.statement.request;
                let source = first.statement.endpoint.ip();
                let fresh = || Instant::now() + Duration::from_secs(10);
                first.verify_signature().unwrap();
                second.verify_signature().unwrap();
                directory
                    .accept_verified(&first, source, now, fresh())
                    .unwrap();

                let check = |d: &CellProviderDirectoryV1,
                             seen,
                             clock,
                             revision,
                             row: &CellProviderRecordV1| {
                    let state = d.state.lock().unwrap();
                    assert_eq!(state.observed_revision, seen);
                    assert!(state.db.is_autocommit());
                    let timeout: u64 = state
                        .db
                        .pragma_query_value(None, "busy_timeout", |r| r.get(0))
                        .unwrap();
                    assert_eq!(timeout, 100);
                    let mut reader =
                        Connection::open_with_flags(&path, OpenFlags::SQLITE_OPEN_READ_ONLY)
                            .unwrap();
                    let read = reader.transaction().unwrap();
                    assert_eq!(metadata(&read, request.context).unwrap(), (clock, revision));
                    let stored = stored(&read, request.manifest, first.statement.owner)
                        .unwrap()
                        .unwrap();
                    assert_eq!(stored.wire, row.encode());
                    assert_eq!(stored.record().unwrap(), *row);
                    read.commit().unwrap();
                };
                check(&directory, 1, now, 1, &first);

                let deadline = Instant::now() + Duration::from_secs(2);
                EXPIRE.with(|armed| assert!(armed.replace(Some(deadline)).is_none()));
                let late = if publish {
                    directory.accept_verified(&second, source, now + 1, deadline)
                } else {
                    directory
                        .records_for_reply(request, now + 1, deadline)
                        .map(|_| ())
                };
                EXPIRE.with(|armed| assert!(armed.get().is_none(), "COMMIT was not reached"));
                assert!(matches!(
                    late,
                    Err(CellErrorV1::Invalid("discovery absolute deadline"))
                ));
                assert!(Instant::now() >= deadline);
                let expected = if publish { &second } else { &first };
                check(&directory, 1, now + 1, 2, expected);

                if reopen {
                    drop(directory);
                    directory = CellProviderDirectoryV1::open(&path, request.context).unwrap();
                    check(&directory, 2, now + 1, 2, expected);
                }
                // Reopening confirmed revision 2. The retained owner still sees
                // revision 1 and must reconcile, even with the same wall second.
                let revision = if reopen { 2 } else { 3 };
                let rows = directory
                    .records_for_reply(request, now + 1, fresh())
                    .unwrap();
                assert_eq!(rows, std::slice::from_ref(expected));
                check(&directory, revision, now + 1, revision, expected);
                let before = directory.state.lock().unwrap().db.total_changes();
                let rows = directory
                    .records_for_reply(request, now + 1, fresh())
                    .unwrap();
                assert_eq!(rows, std::slice::from_ref(expected));
                assert_eq!(directory.state.lock().unwrap().db.total_changes(), before);
                directory
                    .accept_verified(&second, source, now + 1, fresh())
                    .unwrap();
                check(&directory, revision + 1, now + 1, revision + 1, &second);
                drop(directory);
                let last = CellProviderDirectoryV1::open(&path, request.context).unwrap();
                check(&last, revision + 1, now + 1, revision + 1, &second);
                eprintln!("DISCOVERY_LATE publish={publish} reopen={reopen} durable=2 reconciled={revision} final={}", revision+1);
            }
        }
    }
}
