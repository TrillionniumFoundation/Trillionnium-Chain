//! Bounded, durable local worker journals. Invalid history is never an empty log.
//! Locks retain one inode and release on process death; lock paths are never unlinked.
use anyhow::{anyhow, ensure, Context, Result};
use serde::{de::DeserializeOwned, Serialize};
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Seek, SeekFrom, Write};
use std::path::Path;

pub(crate) const MAX_LOG_BYTES: u64 = 64 * 1024 * 1024;
pub(crate) const MAX_LOG_RECORDS: usize = 100_000;

fn parent(path: &Path) -> &Path {
    path.parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or_else(|| Path::new("."))
}

fn open_regular(path: &Path, writable: bool, create: bool) -> Result<File> {
    let mut options = OpenOptions::new();
    options
        .read(true)
        .write(writable)
        .create(create)
        .truncate(false);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600).custom_flags(
            (rustix::fs::OFlags::NOFOLLOW | rustix::fs::OFlags::NONBLOCK).bits() as i32,
        );
    }
    let file = options.open(path)?;
    let metadata = file.metadata()?;
    ensure!(metadata.is_file(), "worker journal requires a regular file");
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        ensure!(
            metadata.nlink() == 1
                && metadata.uid() == rustix::process::geteuid().as_raw()
                && metadata.mode() & 0o022 == 0,
            "worker journal must be owned locally and not writable by other users"
        );
    }
    Ok(file)
}

fn try_lock(file: &File, exclusive: bool) -> Result<bool> {
    #[cfg(unix)]
    {
        use rustix::fs::{flock, FlockOperation};
        let operation = if exclusive {
            FlockOperation::NonBlockingLockExclusive
        } else {
            FlockOperation::NonBlockingLockShared
        };
        match flock(file, operation) {
            Ok(()) => Ok(true),
            Err(rustix::io::Errno::AGAIN) => Ok(false),
            Err(error) => Err(error.into()),
        }
    }
    #[cfg(not(unix))]
    {
        let _ = (file, exclusive);
        anyhow::bail!("durable worker journal locking is unavailable on this platform")
    }
}

fn lock_for_io(file: &File, exclusive: bool) -> Result<()> {
    // A concurrent append or the short fork/exec descriptor lifetime may
    // retain a lock. Wait within one fixed deadline, never reset it on retry.
    let deadline = std::time::Instant::now() + std::time::Duration::from_millis(500);
    loop {
        if try_lock(file, exclusive)? {
            return Ok(());
        }
        ensure!(
            std::time::Instant::now() < deadline,
            "worker journal lock deadline"
        );
        std::thread::sleep(std::time::Duration::from_millis(1));
    }
}

fn check_named_file(path: &Path, file: &File) -> Result<()> {
    let named = fs::symlink_metadata(path)?;
    let opened = file.metadata()?;
    ensure!(named.is_file(), "worker journal path was replaced");
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        ensure!(
            named.dev() == opened.dev() && named.ino() == opened.ino(),
            "worker journal inode was replaced"
        );
    }
    #[cfg(not(unix))]
    let _ = opened;
    Ok(())
}

pub(crate) fn try_lock_path(path: &Path) -> Result<Option<File>> {
    fs::create_dir_all(parent(path))?;
    let file = open_regular(path, true, true)?;
    if !try_lock(&file, true)? {
        return Ok(None);
    }
    check_named_file(path, &file)?;
    Ok(Some(file))
}

fn read_locked(file: &mut File) -> Result<Vec<u8>> {
    ensure!(
        file.metadata()?.len() <= MAX_LOG_BYTES,
        "worker journal byte capacity"
    );
    file.seek(SeekFrom::Start(0))?;
    let mut bytes = Vec::new();
    Read::by_ref(file)
        .take(MAX_LOG_BYTES + 1)
        .read_to_end(&mut bytes)?;
    ensure!(
        bytes.len() as u64 <= MAX_LOG_BYTES,
        "worker journal byte capacity"
    );
    #[cfg(not(worker_journal_read_framing_hia))]
    ensure!(
        bytes.is_empty() || bytes.ends_with(b"\n"),
        "incomplete worker journal record"
    );
    #[cfg(worker_journal_read_framing_hia)]
    ensure!(
        trnm_worker_task_state_boundary::journal_read_framing::is_complete(&bytes)?,
        "incomplete worker journal record"
    );
    let raw = std::str::from_utf8(&bytes)?;
    #[cfg(not(worker_journal_record_capacity_hia))]
    ensure!(
        raw.lines()
            .filter(|line| !line.trim().is_empty())
            .take(MAX_LOG_RECORDS + 1)
            .count()
            <= MAX_LOG_RECORDS,
        "worker journal record capacity"
    );
    #[cfg(worker_journal_record_capacity_hia)]
    ensure!(
        trnm_worker_task_state_boundary::journal_record_capacity::count(raw)? <= MAX_LOG_RECORDS,
        "worker journal record capacity"
    );
    Ok(bytes)
}

pub(crate) fn read_raw(path: &Path) -> Result<Vec<u8>> {
    let mut file = match open_regular(path, false, false) {
        Ok(file) => file,
        Err(error)
            if error
                .downcast_ref::<std::io::Error>()
                .is_some_and(|io| io.kind() == std::io::ErrorKind::NotFound) =>
        {
            return Ok(Vec::new())
        }
        Err(error) => return Err(error),
    };
    lock_for_io(&file, false)?;
    check_named_file(path, &file)?;
    let bytes = read_locked(&mut file)?;
    check_named_file(path, &file)?;
    Ok(bytes)
}

#[cfg(not(worker_journal_blank_record_hia))]
pub(crate) fn decode<T: DeserializeOwned>(bytes: &[u8]) -> Result<Vec<T>> {
    std::str::from_utf8(bytes)?
        .lines()
        .filter(|line| !line.trim().is_empty())
        .map(|line| serde_json::from_str(line).context("invalid worker journal record"))
        .collect()
}

#[cfg(worker_journal_blank_record_hia)]
pub(crate) fn decode<T: DeserializeOwned>(bytes: &[u8]) -> Result<Vec<T>> {
    let raw = std::str::from_utf8(bytes)?;
    let mut records = Vec::new();
    for line in raw.lines() {
        if !trnm_worker_task_state_boundary::journal_blank_record::is_blank(line)? {
            records.push(serde_json::from_str(line).context("invalid worker journal record")?);
        }
    }
    Ok(records)
}

pub(crate) fn read<T: DeserializeOwned>(path: &Path) -> Result<Vec<T>> {
    decode(&read_raw(path)?)
}

#[cfg(worker_journal_byte_extent_hia)]
fn enforce_journal_byte_extent(left: usize, right: usize) -> Result<()> {
    trnm_worker_task_state_boundary::journal_byte_extent::check(left, right)
        .map_err(anyhow::Error::from)
}

pub(crate) fn append(path: &Path, line: &str) -> Result<()> {
    #[cfg(not(worker_journal_append_line_break_hia))]
    ensure!(
        !line.contains(['\n', '\r']),
        "one complete JSON record is required"
    );
    #[cfg(worker_journal_append_line_break_hia)]
    ensure!(
        !trnm_worker_task_state_boundary::journal_append_line_break::has_break(line)?,
        "one complete JSON record is required"
    );
    let _: serde_json::Value = serde_json::from_str(line)?;
    fs::create_dir_all(parent(path))?;
    let mut file = open_regular(path, true, true)?;
    lock_for_io(&file, true)?;
    check_named_file(path, &file)?;
    let bytes = read_locked(&mut file)?;
    let records: Vec<serde_json::Value> = decode(&bytes)?;
    ensure!(
        records.len() < MAX_LOG_RECORDS,
        "worker journal record capacity"
    );
    #[cfg(not(worker_journal_byte_extent_hia))]
    let total = bytes
        .len()
        .checked_add(line.len())
        .and_then(|n| n.checked_add(1))
        .ok_or_else(|| anyhow!("worker journal length overflow"))?;
    #[cfg(not(worker_journal_byte_extent_hia))]
    ensure!(
        total as u64 <= MAX_LOG_BYTES,
        "worker journal byte capacity"
    );
    #[cfg(worker_journal_byte_extent_hia)]
    enforce_journal_byte_extent(bytes.len(), line.len())?;
    file.seek(SeekFrom::End(0))?;
    file.write_all(line.as_bytes())?;
    file.write_all(b"\n")?;
    file.sync_all()?;
    check_named_file(path, &file)?;
    File::open(parent(path))?.sync_all()?;
    Ok(())
}

fn encode<T: Serialize>(records: &[T]) -> Result<Vec<u8>> {
    ensure!(
        records.len() <= MAX_LOG_RECORDS,
        "worker journal record capacity"
    );
    let mut bytes = Vec::new();
    for record in records {
        let encoded = serde_json::to_vec(record)?;
        #[cfg(not(worker_journal_byte_extent_hia))]
        let total = bytes
            .len()
            .checked_add(encoded.len())
            .and_then(|n| n.checked_add(1))
            .ok_or_else(|| anyhow!("worker journal length overflow"))?;
        #[cfg(not(worker_journal_byte_extent_hia))]
        ensure!(
            total as u64 <= MAX_LOG_BYTES,
            "worker journal byte capacity"
        );
        #[cfg(worker_journal_byte_extent_hia)]
        enforce_journal_byte_extent(bytes.len(), encoded.len())?;
        bytes.extend_from_slice(&encoded);
        bytes.push(b'\n');
    }
    Ok(bytes)
}

/// Atomically replace an ingress snapshot after its original read digest agrees.
pub(crate) fn replace<T: Serialize>(
    path: &Path,
    records: &[T],
    expected_digest: [u8; 32],
) -> Result<()> {
    use sha2::{Digest, Sha256};
    let bytes = encode(records)?;
    let _guard = lock_snapshot(path)?;
    let current: [u8; 32] = Sha256::digest(read_raw(path)?).into();
    ensure!(
        current == expected_digest,
        "ingress snapshot changed; reload before retry"
    );
    atomic_write(path, &bytes)
}

fn lock_snapshot(path: &Path) -> Result<File> {
    let base = path
        .file_name()
        .ok_or_else(|| anyhow!("journal filename required"))?;
    let mut lock_name = std::ffi::OsString::from(".");
    lock_name.push(base);
    lock_name.push(".snapshot.lock");
    let lock_path = parent(path).join(lock_name);
    fs::create_dir_all(parent(path))?;
    let guard = open_regular(&lock_path, true, true)?;
    lock_for_io(&guard, true)?;
    check_named_file(&lock_path, &guard)?;
    Ok(guard)
}

fn atomic_write(path: &Path, bytes: &[u8]) -> Result<()> {
    let base = path
        .file_name()
        .ok_or_else(|| anyhow!("journal filename required"))?;
    let mut random = [0_u8; 16];
    getrandom::fill(&mut random).map_err(|error| anyhow!("snapshot entropy: {error}"))?;
    let mut temporary_name = std::ffi::OsString::from(".");
    temporary_name.push(base);
    temporary_name.push(format!(".{}.tmp", hex::encode(random)));
    let temporary = parent(path).join(temporary_name);
    let mut options = OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options
            .mode(0o600)
            .custom_flags(rustix::fs::OFlags::NOFOLLOW.bits() as i32);
    }
    let mut file = options.open(&temporary)?;
    let result = (|| -> Result<()> {
        file.write_all(bytes)?;
        file.sync_all()?;
        check_named_file(&temporary, &file)?;
        fs::rename(&temporary, path)?;
        check_named_file(path, &file)?;
        File::open(parent(path))?.sync_all()?;
        Ok(())
    })();
    if result.is_err() {
        let _ = fs::remove_file(&temporary);
    }
    result
}

// Task identities prepare and synchronize unpublished data without holding the
// snapshot lock. Every commit rechecks the exact observed state while holding
// the same lock inode. Generic journal replacement is unchanged.
const TASK_IDENTITY_WAIT: std::time::Duration = std::time::Duration::from_millis(500);
const TASK_IDENTITY_RETRY_PAUSE: std::time::Duration = std::time::Duration::from_millis(1);

struct TaskIdentityWaitBudget {
    remaining: std::time::Duration,
}

impl TaskIdentityWaitBudget {
    fn new() -> Self {
        Self {
            remaining: TASK_IDENTITY_WAIT,
        }
    }

    fn acquire(&mut self, file: &File) -> Result<()> {
        self.acquire_with(
            || try_lock(file, true),
            std::time::Instant::now,
            std::thread::sleep,
        )
    }

    // The private clock and wait arguments let tests account for contention
    // without scheduler-dependent sleeps. Production always uses Instant.
    fn acquire_with<A, N, S>(&mut self, mut attempt: A, mut now: N, mut sleep: S) -> Result<()>
    where
        A: FnMut() -> Result<bool>,
        N: FnMut() -> std::time::Instant,
        S: FnMut(std::time::Duration),
    {
        let started = now();
        let deadline = started + self.remaining;
        let result = (|| -> Result<()> {
            loop {
                // Preserve the original successful-flock-before-deadline
                // ordering, including a successful current commit at zero.
                if attempt()? {
                    return Ok(());
                }
                ensure!(now() < deadline, "worker journal lock deadline");
                sleep(TASK_IDENTITY_RETRY_PAUSE);
            }
        })();
        self.remaining = self
            .remaining
            .saturating_sub(now().saturating_duration_since(started));
        result
    }

    fn conflict(&mut self, recheck_elapsed: std::time::Duration) -> Result<()> {
        self.conflict_with(recheck_elapsed, std::time::Instant::now, std::thread::sleep)
    }

    fn conflict_with<N, S>(
        &mut self,
        recheck_elapsed: std::time::Duration,
        mut now: N,
        mut sleep: S,
    ) -> Result<()>
    where
        N: FnMut() -> std::time::Instant,
        S: FnMut(std::time::Duration),
    {
        self.remaining = self.remaining.saturating_sub(recheck_elapsed);
        ensure!(!self.remaining.is_zero(), "worker journal lock deadline");
        let started = now();
        sleep(TASK_IDENTITY_RETRY_PAUSE);
        self.remaining = self
            .remaining
            .saturating_sub(now().saturating_duration_since(started));
        // No exhausted conflict starts another preparation or lock attempt.
        // The charged backoff makes sustained conflicts finite; it promises
        // neither FIFO admission nor successful allocation under contention.
        ensure!(!self.remaining.is_zero(), "worker journal lock deadline");
        Ok(())
    }
}

struct TaskIdentityLock {
    path: std::path::PathBuf,
    file: File,
}

impl TaskIdentityLock {
    fn open(path: &Path) -> Result<Self> {
        let base = path
            .file_name()
            .ok_or_else(|| anyhow!("journal filename required"))?;
        let mut lock_name = std::ffi::OsString::from(".");
        lock_name.push(base);
        lock_name.push(".snapshot.lock");
        let lock_path = parent(path).join(lock_name);
        fs::create_dir_all(parent(path))?;
        let file = open_regular(&lock_path, true, true)?;
        Ok(Self {
            path: lock_path,
            file,
        })
    }

    fn acquire(&self, budget: &mut TaskIdentityWaitBudget) -> Result<()> {
        budget.acquire(&self.file)?;
        check_named_file(&self.path, &self.file)
    }

    fn release(&self) -> Result<()> {
        #[cfg(unix)]
        {
            // Keep this non-cloned descriptor alive across every phase. A
            // cloned descriptor would share the flock and prevent release.
            rustix::fs::flock(&self.file, rustix::fs::FlockOperation::Unlock)?;
            Ok(())
        }
        #[cfg(not(unix))]
        {
            anyhow::bail!("durable worker journal locking is unavailable on this platform")
        }
    }
}

struct TaskIdentityObservation {
    last_task_id: u64,
    bytes: Option<Vec<u8>>,
    #[cfg(unix)]
    identity: Option<(u64, u64)>,
    // Retaining the old descriptor excludes inode-reuse ABA while its
    // unpublished successor is being prepared.
    _file: Option<File>,
}

impl TaskIdentityObservation {
    fn read(path: &Path) -> Result<Self> {
        match open_regular(path, false, false) {
            Ok(mut file) => {
                let metadata = file.metadata()?;
                ensure!(metadata.len() <= 4096, "worker task state byte capacity");
                let mut bytes = Vec::new();
                Read::by_ref(&mut file).take(4097).read_to_end(&mut bytes)?;
                ensure!(bytes.len() <= 4096, "worker task state byte capacity");
                check_named_file(path, &file)?;
                let state = serde_json::from_slice::<crate::WorkerState>(&bytes)?;
                #[cfg(unix)]
                let identity = {
                    use std::os::unix::fs::MetadataExt;
                    Some((metadata.dev(), metadata.ino()))
                };
                Ok(Self {
                    last_task_id: state.last_task_id,
                    bytes: Some(bytes),
                    #[cfg(unix)]
                    identity,
                    _file: Some(file),
                })
            }
            Err(error)
                if error
                    .downcast_ref::<std::io::Error>()
                    .is_some_and(|io| io.kind() == std::io::ErrorKind::NotFound) =>
            {
                Ok(Self {
                    last_task_id: 1000,
                    bytes: None,
                    #[cfg(unix)]
                    identity: None,
                    _file: None,
                })
            }
            Err(error) => Err(error),
        }
    }

    fn matches(&self, current: &Self) -> bool {
        if self.bytes != current.bytes {
            return false;
        }
        #[cfg(unix)]
        {
            self.identity == current.identity
        }
        #[cfg(not(unix))]
        {
            // Lock acquisition refuses this platform before observation.
            self.bytes.is_none() && current.bytes.is_none()
        }
    }
}

struct PreparedTaskIdentity {
    temporary: std::path::PathBuf,
    file: File,
    renamed: bool,
}

impl PreparedTaskIdentity {
    fn new<S>(path: &Path, bytes: &[u8], sync_file: &mut S) -> Result<Self>
    where
        S: FnMut(&File) -> std::io::Result<()>,
    {
        let base = path
            .file_name()
            .ok_or_else(|| anyhow!("journal filename required"))?;
        let mut random = [0_u8; 16];
        getrandom::fill(&mut random).map_err(|error| anyhow!("snapshot entropy: {error}"))?;
        let mut temporary_name = std::ffi::OsString::from(".");
        temporary_name.push(base);
        temporary_name.push(format!(".{}.tmp", hex::encode(random)));
        let temporary = parent(path).join(temporary_name);
        let mut options = OpenOptions::new();
        options.write(true).create_new(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options
                .mode(0o600)
                .custom_flags(rustix::fs::OFlags::NOFOLLOW.bits() as i32);
        }
        // Do not assume ownership or arrange cleanup before O_EXCL succeeds.
        let file = options.open(&temporary)?;
        let mut prepared = Self {
            temporary,
            file,
            renamed: false,
        };
        prepared.file.write_all(bytes)?;
        sync_file(&prepared.file)?;
        check_named_file(&prepared.temporary, &prepared.file)?;
        Ok(prepared)
    }

    fn publish(&mut self, path: &Path) -> Result<File> {
        // Every visible target has synchronized data. An earlier allocator's
        // directory sync can therefore safely include a later rename.
        check_named_file(&self.temporary, &self.file)?;
        fs::rename(&self.temporary, path)?;
        self.renamed = true;
        check_named_file(path, &self.file)?;
        Ok(File::open(parent(path))?)
    }
}

impl Drop for PreparedTaskIdentity {
    fn drop(&mut self) {
        // A renamed target is never cleanup state, even if its subsequent
        // named-inode check, directory open or directory sync fails.
        if !self.renamed && check_named_file(&self.temporary, &self.file).is_ok() {
            let _ = fs::remove_file(&self.temporary);
        }
    }
}

// Keep the original rename-error regression on the same preparation/commit
// implementation. The production allocator uses the two-lock-phase path.
#[cfg(test)]
fn write_task_identity_snapshot<F>(
    path: &Path,
    bytes: &[u8],
    guard: File,
    sync_directory: F,
) -> Result<()>
where
    F: FnOnce(&File) -> std::io::Result<()>,
{
    let mut sync_file = File::sync_all;
    let mut prepared = PreparedTaskIdentity::new(path, bytes, &mut sync_file)?;
    let directory = prepared.publish(path)?;
    drop(guard);
    sync_directory(&directory).map_err(anyhow::Error::from)
}

fn advance_task_identity(last_task_id: u64) -> Result<(u64, Vec<u8>)> {
    #[cfg(worker_task_state_hia)]
    {
        use trnm_worker_task_state_boundary::AdvanceError;

        let advanced = trnm_worker_task_state_boundary::advance(last_task_id)
            .ok_or_else(|| anyhow!("native worker task state profile unavailable"))?
            .map_err(|error| match error {
                AdvanceError::Exhausted => anyhow!("worker task identity exhausted"),
                AdvanceError::InvalidResponse => anyhow!("invalid native worker task state output"),
            })?;
        Ok((advanced.identity(), advanced.json().to_vec()))
    }
    #[cfg(not(worker_task_state_hia))]
    {
        let last_task_id = last_task_id
            .checked_add(1)
            .ok_or_else(|| anyhow!("worker task identity exhausted"))?;
        let state = crate::WorkerState { last_task_id };
        let mut bytes = serde_json::to_vec_pretty(&state)?;
        bytes.push(b'\n');
        Ok((last_task_id, bytes))
    }
}

pub(crate) fn next_task_id(path: &Path) -> Result<u64> {
    next_task_id_with_directory_sync(path, File::sync_all)
}

fn next_task_id_with_directory_sync<F>(path: &Path, sync_directory: F) -> Result<u64>
where
    F: FnOnce(&File) -> std::io::Result<()>,
{
    next_task_id_with_syncs(path, File::sync_all, sync_directory)
}

fn next_task_id_with_syncs<S, F>(path: &Path, mut sync_file: S, sync_directory: F) -> Result<u64>
where
    S: FnMut(&File) -> std::io::Result<()>,
    F: FnOnce(&File) -> std::io::Result<()>,
{
    let snapshot_lock = TaskIdentityLock::open(path)?;
    let mut budget = TaskIdentityWaitBudget::new();
    snapshot_lock.acquire(&mut budget)?;
    let mut observed = TaskIdentityObservation::read(path)?;
    let mut proposed = advance_task_identity(observed.last_task_id)?;
    snapshot_lock.release()?;

    loop {
        let mut prepared = PreparedTaskIdentity::new(path, &proposed.1, &mut sync_file)?;
        snapshot_lock.acquire(&mut budget)?;
        let recheck_started = std::time::Instant::now();
        let current = TaskIdentityObservation::read(path)?;
        if !observed.matches(&current) {
            let next_proposed = advance_task_identity(current.last_task_id)?;
            let recheck_elapsed = recheck_started.elapsed();
            snapshot_lock.release()?;
            drop(prepared);
            observed = current;
            proposed = next_proposed;
            budget.conflict(recheck_elapsed)?;
            continue;
        }

        let directory = prepared.publish(path)?;
        drop(snapshot_lock);
        sync_directory(&directory)?;
        return Ok(proposed.0);
    }
}

#[cfg(test)]
mod task_identity_directory_sync_tests {
    use super::*;
    use std::sync::mpsc;
    use std::time::Duration;

    fn interleaved_completion_case(inject_sync_error: bool) {
        let temporary = tempfile::tempdir().unwrap();
        let path = temporary.path().join("state.json");
        let first_path = path.clone();
        let (entered_tx, entered_rx) = mpsc::channel();
        let (release_tx, release_rx) = mpsc::channel();
        let (finished_tx, finished_rx) = mpsc::channel();
        let first = std::thread::spawn(move || {
            let result = next_task_id_with_directory_sync(&first_path, |directory| {
                entered_tx
                    .send(())
                    .map_err(|error| std::io::Error::other(error.to_string()))?;
                release_rx
                    .recv_timeout(Duration::from_secs(10))
                    .map_err(|error| std::io::Error::other(error.to_string()))?;
                if inject_sync_error {
                    Err(std::io::Error::other("injected task-directory sync error"))
                } else {
                    directory.sync_all()
                }
            });
            let _ = finished_tx.send(result.as_ref().copied().map_err(ToString::to_string));
            result
        });

        let entered = entered_rx.recv_timeout(Duration::from_secs(10));
        let second = entered.as_ref().ok().map(|_| next_task_id(&path));
        let finished_before_release = finished_rx.try_recv();
        // Always release and join before making assertions, including on a
        // failing implementation, so this test cannot strand its own waiter.
        let _ = release_tx.send(());
        let first_result = first.join().expect("first allocator panicked");
        assert!(
            entered.is_ok(),
            "first directory-sync point was not reached"
        );
        assert!(
            matches!(finished_before_release, Err(mpsc::TryRecvError::Empty)),
            "the first allocation returned before its own sync completion"
        );
        assert_eq!(
            second
                .expect("second allocation was not attempted")
                .unwrap(),
            1002
        );
        if inject_sync_error {
            assert_eq!(
                first_result.unwrap_err().to_string(),
                "injected task-directory sync error"
            );
        } else {
            assert_eq!(first_result.unwrap(), 1001);
        }
        assert_eq!(next_task_id(&path).unwrap(), 1003);
        let stored: crate::WorkerState = serde_json::from_slice(&fs::read(&path).unwrap()).unwrap();
        assert_eq!(stored.last_task_id, 1003);
    }

    #[test]
    fn later_identity_finishes_while_prior_directory_sync_is_pending() {
        interleaved_completion_case(false);
    }

    #[test]
    fn prior_directory_sync_error_propagates_after_later_success() {
        interleaved_completion_case(true);
    }

    #[test]
    fn rename_error_keeps_the_original_target_and_releases_the_guard() {
        let temporary = tempfile::tempdir().unwrap();
        let path = temporary.path().join("blocked.json");
        fs::create_dir(&path).unwrap();
        let guard = lock_snapshot(&path).unwrap();
        let sync_called = std::cell::Cell::new(false);
        let result = write_task_identity_snapshot(&path, b"task-state", guard, |_| {
            sync_called.set(true);
            Ok(())
        });
        assert!(result.is_err());
        assert!(!sync_called.get());
        assert!(path.is_dir());
        assert!(fs::read_dir(temporary.path()).unwrap().all(|entry| !entry
            .unwrap()
            .file_name()
            .to_string_lossy()
            .ends_with(".tmp")));
        assert!(lock_snapshot(&path).is_ok());
    }
}

#[cfg(all(test, unix))]
mod task_identity_optimistic_commit_tests {
    use super::*;
    use std::cell::Cell;
    use std::os::unix::fs::MetadataExt;
    use std::sync::mpsc;
    use std::time::{Duration, Instant};

    fn assert_no_temporary_files(directory: &Path) {
        assert!(fs::read_dir(directory).unwrap().all(|entry| !entry
            .unwrap()
            .file_name()
            .to_string_lossy()
            .ends_with(".tmp")));
    }

    fn stored_identity(path: &Path) -> u64 {
        serde_json::from_slice::<crate::WorkerState>(&fs::read(path).unwrap())
            .unwrap()
            .last_task_id
    }

    fn named_identity(path: &Path) -> (u64, u64) {
        let metadata = fs::symlink_metadata(path).unwrap();
        (metadata.dev(), metadata.ino())
    }

    #[test]
    fn blocked_data_sync_allows_a_later_commit_and_recomputes_the_stale_identity() {
        let temporary = tempfile::tempdir().unwrap();
        let path = temporary.path().join("state.json");
        let first_path = path.clone();
        let (entered_tx, entered_rx) = mpsc::channel();
        let (release_tx, release_rx) = mpsc::channel();
        let (finished_tx, finished_rx) = mpsc::channel();
        let first = std::thread::spawn(move || {
            let mut preparations = 0;
            let result = next_task_id_with_syncs(
                &first_path,
                |file| {
                    preparations += 1;
                    if preparations == 1 {
                        entered_tx
                            .send(())
                            .map_err(|error| std::io::Error::other(error.to_string()))?;
                        release_rx
                            .recv_timeout(Duration::from_secs(10))
                            .map_err(|error| std::io::Error::other(error.to_string()))?;
                    }
                    file.sync_all()
                },
                File::sync_all,
            );
            let _ = finished_tx.send(result.as_ref().copied().map_err(ToString::to_string));
            (result, preparations)
        });

        let entered = entered_rx.recv_timeout(Duration::from_secs(10));
        let absent_before_second = entered.as_ref().ok().map(|_| {
            fs::symlink_metadata(&path)
                .is_err_and(|error| error.kind() == std::io::ErrorKind::NotFound)
        });
        let second = entered.as_ref().ok().map(|_| next_task_id(&path));
        let state_before_release = second.as_ref().and_then(|result| {
            result.as_ref().ok().map(|_| {
                fs::read(&path).and_then(|bytes| {
                    serde_json::from_slice::<crate::WorkerState>(&bytes)
                        .map(|state| state.last_task_id)
                        .map_err(std::io::Error::other)
                })
            })
        });
        let finished_before_release = finished_rx.try_recv();

        // Release and join before any assertion, including when the second
        // call failed, so a regressed implementation cannot strand this test.
        let _ = release_tx.send(());
        let (first_result, preparations) = first.join().expect("first allocator panicked");
        assert!(entered.is_ok(), "first data-sync point was not reached");
        assert_eq!(absent_before_second, Some(true));
        assert!(
            matches!(finished_before_release, Err(mpsc::TryRecvError::Empty)),
            "the first allocation returned before its data sync completed"
        );
        assert_eq!(
            second
                .expect("second allocation was not attempted")
                .unwrap(),
            1001
        );
        assert_eq!(
            state_before_release
                .expect("second allocation did not finish")
                .unwrap(),
            1001
        );
        assert_eq!(first_result.unwrap(), 1002);
        assert_eq!(preparations, 2, "the stale candidate must be discarded");
        assert_eq!(stored_identity(&path), 1002);
        assert_no_temporary_files(temporary.path());
        assert_eq!(next_task_id(&path).unwrap(), 1003);
    }

    #[test]
    fn failed_data_sync_leaves_absent_or_existing_state_unchanged() {
        for initialized in [false, true] {
            let temporary = tempfile::tempdir().unwrap();
            let path = temporary.path().join("state.json");
            let expected_next = if initialized {
                assert_eq!(next_task_id(&path).unwrap(), 1001);
                1002
            } else {
                1001
            };
            let before = initialized.then(|| (fs::read(&path).unwrap(), named_identity(&path)));
            let directory_sync_called = Cell::new(false);
            let error = next_task_id_with_syncs(
                &path,
                |_| Err(std::io::Error::other("injected task-data sync error")),
                |_| {
                    directory_sync_called.set(true);
                    Ok(())
                },
            )
            .unwrap_err();
            assert_eq!(error.to_string(), "injected task-data sync error");
            assert!(!directory_sync_called.get());
            match before {
                Some((bytes, identity)) => {
                    assert_eq!(fs::read(&path).unwrap(), bytes);
                    assert_eq!(named_identity(&path), identity);
                }
                None => assert!(fs::symlink_metadata(&path)
                    .is_err_and(|error| error.kind() == std::io::ErrorKind::NotFound)),
            }
            assert_no_temporary_files(temporary.path());
            assert_eq!(next_task_id(&path).unwrap(), expected_next);
        }
    }

    #[test]
    fn directory_sync_error_retains_the_published_target_and_releases_ownership() {
        let temporary = tempfile::tempdir().unwrap();
        let path = temporary.path().join("state.json");
        let error = next_task_id_with_syncs(&path, File::sync_all, |_| {
            Err(std::io::Error::other(
                "injected committed directory-sync error",
            ))
        })
        .unwrap_err();
        assert_eq!(error.to_string(), "injected committed directory-sync error");
        assert_eq!(stored_identity(&path), 1001);
        assert_no_temporary_files(temporary.path());
        assert_eq!(next_task_id(&path).unwrap(), 1002);
    }

    #[test]
    fn replaced_snapshot_lock_inode_is_refused_before_publication() {
        use std::os::unix::fs::OpenOptionsExt;

        let temporary = tempfile::tempdir().unwrap();
        let path = temporary.path().join("state.json");
        assert_eq!(next_task_id(&path).unwrap(), 1001);
        let before = (fs::read(&path).unwrap(), named_identity(&path));
        let lock_path = temporary.path().join(".state.json.snapshot.lock");
        let moved_lock = temporary.path().join("retained-original-lock");
        let mut replacement = None;
        let error = next_task_id_with_syncs(
            &path,
            |file| {
                file.sync_all()?;
                fs::rename(&lock_path, &moved_lock)?;
                replacement = Some(
                    OpenOptions::new()
                        .read(true)
                        .write(true)
                        .create_new(true)
                        .mode(0o600)
                        .open(&lock_path)?,
                );
                Ok(())
            },
            File::sync_all,
        )
        .unwrap_err();
        assert_eq!(error.to_string(), "worker journal inode was replaced");
        assert_eq!(fs::read(&path).unwrap(), before.0);
        assert_eq!(named_identity(&path), before.1);
        assert_no_temporary_files(temporary.path());
        assert!(replacement.as_ref().unwrap().metadata().unwrap().is_file());
        let original_lock = open_regular(&moved_lock, true, false).unwrap();
        assert!(
            try_lock(&original_lock, true).unwrap(),
            "a rejected commit must release the retained original lock"
        );
    }

    #[test]
    fn state_recheck_requires_exact_bytes_and_the_original_inode() {
        for replace_inode in [false, true] {
            let temporary = tempfile::tempdir().unwrap();
            let path = temporary.path().join("state.json");
            assert_eq!(next_task_id(&path).unwrap(), 1001);
            let before = fs::read(&path).unwrap();
            let before_identity = named_identity(&path);
            let mut changed = vec![b' '];
            changed.extend_from_slice(&before);
            let mut preparations = 0;
            let mut observed_replacement_identity = None;
            let result = next_task_id_with_syncs(
                &path,
                |file| {
                    preparations += 1;
                    file.sync_all()?;
                    if preparations == 1 {
                        let guard = lock_snapshot(&path)
                            .map_err(|error| std::io::Error::other(error.to_string()))?;
                        if replace_inode {
                            // Exactly the same complete bytes on a new inode
                            // must not be mistaken for the observed snapshot.
                            atomic_write(&path, &before)
                                .map_err(|error| std::io::Error::other(error.to_string()))?;
                        } else {
                            // The same decoded value and inode with different
                            // complete bytes must also force another proposal.
                            let mut current = open_regular(&path, true, false)
                                .map_err(|error| std::io::Error::other(error.to_string()))?;
                            current.set_len(0)?;
                            current.seek(SeekFrom::Start(0))?;
                            current.write_all(&changed)?;
                            current.sync_all()?;
                        }
                        let metadata = fs::symlink_metadata(&path)?;
                        observed_replacement_identity = Some((metadata.dev(), metadata.ino()));
                        drop(guard);
                    }
                    Ok(())
                },
                File::sync_all,
            );
            assert_eq!(result.unwrap(), 1002);
            assert_eq!(preparations, 2);
            if replace_inode {
                assert_ne!(observed_replacement_identity.unwrap(), before_identity);
            } else {
                assert_eq!(observed_replacement_identity.unwrap(), before_identity);
            }
            assert_eq!(stored_identity(&path), 1002);
            assert_no_temporary_files(temporary.path());
            assert_eq!(next_task_id(&path).unwrap(), 1003);
        }
    }

    #[test]
    fn prepublication_cleanup_does_not_unlink_a_replacement_temporary() {
        use std::os::unix::fs::OpenOptionsExt;

        let temporary = tempfile::tempdir().unwrap();
        let path = temporary.path().join("state.json");
        let moved = temporary.path().join("retained-original-candidate");
        let mut substituted_path = None;
        let error = next_task_id_with_syncs(
            &path,
            |_| {
                let candidate = fs::read_dir(temporary.path())?
                    .map(|entry| entry.map(|entry| entry.path()))
                    .collect::<std::io::Result<Vec<_>>>()?
                    .into_iter()
                    .find(|candidate| {
                        candidate
                            .file_name()
                            .is_some_and(|name| name.to_string_lossy().ends_with(".tmp"))
                    })
                    .ok_or_else(|| std::io::Error::other("candidate path not found"))?;
                fs::rename(&candidate, &moved)?;
                let mut unrelated = OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .mode(0o600)
                    .open(&candidate)?;
                unrelated.write_all(b"unrelated replacement")?;
                substituted_path = Some(candidate);
                Err(std::io::Error::other("injected replaced temporary failure"))
            },
            File::sync_all,
        )
        .unwrap_err();
        assert_eq!(error.to_string(), "injected replaced temporary failure");
        assert!(fs::symlink_metadata(&path)
            .is_err_and(|error| error.kind() == std::io::ErrorKind::NotFound));
        assert_eq!(
            fs::read(substituted_path.unwrap()).unwrap(),
            b"unrelated replacement"
        );
        assert!(moved.is_file());
        assert!(lock_snapshot(&path).is_ok());
    }

    #[test]
    fn one_wait_budget_spans_acquisitions_rechecks_and_every_conflict_retry() {
        let origin = Instant::now();
        let elapsed = Cell::new(Duration::ZERO);
        let attempts = Cell::new(0);
        let mut budget = TaskIdentityWaitBudget::new();
        budget
            .acquire_with(
                || {
                    let previous = attempts.get();
                    attempts.set(previous + 1);
                    Ok(previous != 0)
                },
                || origin + elapsed.get(),
                |requested| {
                    assert_eq!(requested, Duration::from_millis(1));
                    elapsed.set(elapsed.get() + Duration::from_millis(300));
                },
            )
            .unwrap();
        assert_eq!(budget.remaining, Duration::from_millis(200));

        // Unlocked preparation may be slow. Its elapsed time is not a new
        // timeout and is not charged as ownership contention.
        elapsed.set(elapsed.get() + Duration::from_secs(60));
        attempts.set(0);
        budget
            .acquire_with(
                || {
                    let previous = attempts.get();
                    attempts.set(previous + 1);
                    Ok(previous != 0)
                },
                || origin + elapsed.get(),
                |requested| {
                    assert_eq!(requested, Duration::from_millis(1));
                    elapsed.set(elapsed.get() + Duration::from_millis(150));
                },
            )
            .unwrap();
        assert_eq!(budget.remaining, Duration::from_millis(50));

        let error = budget
            .conflict_with(
                Duration::from_millis(49),
                || origin + elapsed.get(),
                |requested| elapsed.set(elapsed.get() + requested),
            )
            .unwrap_err();
        assert_eq!(error.to_string(), "worker journal lock deadline");
        assert!(budget.remaining.is_zero());

        // A held matching current commit keeps the original successful-lock
        // priority. A new conflict at zero must instead stop before any wait
        // or another optimistic preparation.
        budget
            .acquire_with(|| Ok(true), || origin + elapsed.get(), |_| unreachable!())
            .unwrap();
        let called = Cell::new(false);
        let error = budget
            .conflict_with(
                Duration::ZERO,
                || origin + elapsed.get(),
                |_| called.set(true),
            )
            .unwrap_err();
        assert_eq!(error.to_string(), "worker journal lock deadline");
        assert!(!called.get());
        assert!(budget.remaining.is_zero());

        // Even zero-cost mismatching observations consume the same finite
        // contention budget. The bound follows the 500 ms / 1 ms policy,
        // not the number of allocator threads or a special retry count.
        let mut repeated = TaskIdentityWaitBudget::new();
        let mut successful_retries = 0;
        loop {
            let result = repeated.conflict_with(
                Duration::ZERO,
                || origin + elapsed.get(),
                |requested| elapsed.set(elapsed.get() + requested),
            );
            if let Err(error) = result {
                assert_eq!(error.to_string(), "worker journal lock deadline");
                break;
            }
            successful_retries += 1;
            assert!(
                successful_retries < 500,
                "conflicts unexpectedly replenished the wait budget"
            );
        }
        assert_eq!(successful_retries, 499);
        assert!(repeated.remaining.is_zero());

        // Nonblocking flock still wins if it succeeds on the final attempt,
        // even when that syscall itself takes the remaining interval.
        let mut successful_final = TaskIdentityWaitBudget::new();
        successful_final.remaining = Duration::from_millis(2);
        successful_final
            .acquire_with(
                || {
                    elapsed.set(elapsed.get() + Duration::from_millis(3));
                    Ok(true)
                },
                || origin + elapsed.get(),
                |_| unreachable!(),
            )
            .unwrap();
        assert!(successful_final.remaining.is_zero());
    }
}

#[cfg(test)]
mod journal_record_capacity_candidate_tests {
    use super::*;

    #[test]
    fn actual_read_locked_record_capacity_preserves_utf8_and_framing_precedence() {
        let temp = tempfile::tempdir().unwrap();
        let path = temp.path().join("capacity");
        for (bytes, failure) in [
            (&b"\xff"[..], "incomplete worker journal record"),
            (&b"\xff\n"[..], "invalid utf-8"),
            (&b"{}"[..], "incomplete worker journal record"),
        ] {
            fs::write(&path, bytes).unwrap();
            let error = read_raw(&path).unwrap_err();
            assert!(error.to_string().contains(failure), "{error}");
            assert_eq!(fs::read(&path).unwrap(), bytes);
        }
        let full = File::create(&path).unwrap();
        full.set_len(MAX_LOG_BYTES + 1).unwrap();
        drop(full);
        assert_eq!(
            read_raw(&path).unwrap_err().to_string(),
            "worker journal byte capacity"
        );
        let blank = "\u{0085}\u{200a}\u{3000}\r\n";
        let mut valid = Vec::new();
        valid.extend_from_slice(blank.repeat(20_000).as_bytes());
        valid.extend_from_slice(b"{}\r\n".repeat(MAX_LOG_RECORDS).as_slice());
        fs::write(&path, &valid).unwrap();
        assert_eq!(read_raw(&path).unwrap(), valid);
        valid.extend_from_slice(b"{}\n");
        fs::write(&path, &valid).unwrap();
        assert_eq!(
            read_raw(&path).unwrap_err().to_string(),
            "worker journal record capacity"
        );
        assert_eq!(fs::read(&path).unwrap(), valid);
        // A Unicode filler is not White_Space: it consumes a record.
        valid.truncate(valid.len() - 3);
        valid.extend_from_slice("\u{feff}\n".as_bytes());
        fs::write(&path, &valid).unwrap();
        assert_eq!(
            read_raw(&path).unwrap_err().to_string(),
            "worker journal record capacity"
        );
    }

    #[cfg(worker_journal_record_capacity_hia)]
    #[test]
    fn native_count_matches_rust_white_space_for_every_valid_unicode_scalar() {
        // Directly exercise the exact linked native entry on all valid Unicode
        // scalars, including control/filler code points and LF.
        let mut buffer = [0u8; 4];
        for scalar in 0..=0x10ffff {
            let Some(ch) = char::from_u32(scalar) else {
                continue;
            };
            let raw = ch.encode_utf8(&mut buffer);
            let original = raw
                .lines()
                .filter(|line| !line.trim().is_empty())
                .take(MAX_LOG_RECORDS + 1)
                .count();
            assert_eq!(
                trnm_worker_task_state_boundary::journal_record_capacity::count(raw).unwrap(),
                original,
                "scalar {scalar:#x}"
            );
        }
        for raw in [
            "",
            "\n",
            "x",
            "x\n",
            "\r\nx\r\n",
            "\u{3000}\n\u{180e}\n",
            "x\u{2028}y\n",
        ] {
            let original = raw
                .lines()
                .filter(|line| !line.trim().is_empty())
                .take(MAX_LOG_RECORDS + 1)
                .count();
            assert_eq!(
                trnm_worker_task_state_boundary::journal_record_capacity::count(raw).unwrap(),
                original
            );
        }
        for n in [
            MAX_LOG_RECORDS - 1,
            MAX_LOG_RECORDS,
            MAX_LOG_RECORDS + 1,
            MAX_LOG_RECORDS + 10,
        ] {
            let raw = "x\r\n".repeat(n);
            assert_eq!(
                trnm_worker_task_state_boundary::journal_record_capacity::count(&raw).unwrap(),
                n.min(MAX_LOG_RECORDS + 1)
            );
        }
    }
}

#[cfg(test)]
mod journal_byte_extent_candidate_tests {
    use super::*;

    #[test]
    fn actual_append_and_encode_preserve_exact_byte_limit_and_refuse_without_mutation() {
        let limit = MAX_LOG_BYTES as usize;
        let mut payload = "x".repeat(limit - 3);
        let encoded = encode(&[&payload]).unwrap();
        assert_eq!(encoded.len(), limit);
        assert_eq!(encoded.first(), Some(&b'"'));
        assert!(encoded.ends_with(b"\"\n"));
        payload.push('x');
        assert_eq!(
            encode(&[&payload]).unwrap_err().to_string(),
            "worker journal byte capacity"
        );
        drop(payload);
        let temp = tempfile::tempdir().unwrap();
        let path = temp.path().join("byte-extent");
        let record = std::str::from_utf8(&encoded[..limit - 1]).unwrap();
        append(&path, record).unwrap();
        assert_eq!(fs::metadata(&path).unwrap().len(), MAX_LOG_BYTES);
        assert_eq!(
            append(&path, "null").unwrap_err().to_string(),
            "worker journal byte capacity"
        );
        assert_eq!(fs::read(&path).unwrap(), encoded);
        assert_eq!(
            append(&path, "null\n").unwrap_err().to_string(),
            "one complete JSON record is required"
        );
        assert_eq!(fs::metadata(&path).unwrap().len(), MAX_LOG_BYTES);
    }

    #[cfg(worker_journal_byte_extent_hia)]
    #[test]
    fn native_extent_retains_overflow_before_capacity_for_full_usize_domain() {
        let cap = MAX_LOG_BYTES as usize;
        let values = [0, 1, cap - 1, cap, cap + 1, usize::MAX - 1, usize::MAX];
        for left in values {
            for right in values {
                let expected = match left.checked_add(right).and_then(|n| n.checked_add(1)) {
                    None => Some("worker journal length overflow"),
                    Some(n) if n as u64 > MAX_LOG_BYTES => Some("worker journal byte capacity"),
                    Some(_) => None,
                };
                let observed = enforce_journal_byte_extent(left, right)
                    .err()
                    .map(|e| e.to_string());
                assert_eq!(observed.as_deref(), expected);
            }
        }
    }
}

#[cfg(test)]
mod journal_append_line_break_candidate_tests {
    use super::*;

    #[test]
    fn actual_append_raw_line_break_precedes_json_and_filesystem_without_escaped_false_positive() {
        let temp = tempfile::tempdir().unwrap();
        let path = temp.path().join("not-created").join("records.jsonl");
        for line in ["\n", "not-json\r", "prefix\ninvalid", "prefix\r\ninvalid"] {
            assert_eq!(
                append(&path, line).unwrap_err().to_string(),
                "one complete JSON record is required"
            );
            assert!(
                !parent(&path).exists(),
                "raw precondition precedes directory creation"
            );
        }
        let invalid = append(&path, "not-json").unwrap_err().to_string();
        assert_ne!(invalid, "one complete JSON record is required");
        assert!(
            !parent(&path).exists(),
            "JSON validation still precedes directory creation"
        );

        let escaped = r#""left\nright\r""#;
        let unicode = "\"a\u{2028}b\u{2029}c\"";
        append(&path, escaped).unwrap();
        append(&path, unicode).unwrap();
        let expected = format!("{escaped}\n{unicode}\n").into_bytes();
        assert_eq!(fs::read(&path).unwrap(), expected);
        assert_eq!(
            append(&path, "raw\nnewline").unwrap_err().to_string(),
            "one complete JSON record is required"
        );
        assert_eq!(fs::read(&path).unwrap(), expected);
    }

    #[cfg(worker_journal_append_line_break_hia)]
    #[test]
    fn native_raw_cr_lf_classifier_matches_rust_on_every_unicode_scalar() {
        let mut buf = [0_u8; 4];
        for scalar in 0..=0x10ffff {
            let Some(ch) = char::from_u32(scalar) else {
                continue;
            };
            let s = ch.encode_utf8(&mut buf);
            let actual =
                trnm_worker_task_state_boundary::journal_append_line_break::has_break(s).unwrap();
            assert_eq!(actual, s.contains(['\n', '\r']), "scalar {scalar:#x}");
        }
        for s in ["", "\\n", "\\r", "\u{2028}\u{2029}", "x\n", "\rx", "x\r\ny"] {
            assert_eq!(
                trnm_worker_task_state_boundary::journal_append_line_break::has_break(s).unwrap(),
                s.contains(['\n', '\r'])
            );
        }
        let large = "x".repeat(2 * 1024 * 1024);
        for line in [
            format!("\n{large}"),
            format!("{large}\r"),
            format!("{large}\u{2028}"),
        ] {
            assert_eq!(
                trnm_worker_task_state_boundary::journal_append_line_break::has_break(&line)
                    .unwrap(),
                line.contains(['\n', '\r'])
            );
        }
    }
}

#[cfg(test)]
mod journal_blank_record_candidate_tests {
    use super::*;

    #[derive(Debug, serde::Deserialize, PartialEq, Eq)]
    struct Row {
        n: u64,
    }

    #[test]
    fn actual_typed_decode_and_append_keep_unicode_blank_filter_json_error_and_utf8_precedence() {
        let raw = "\u{3000}\t\r\n  {\"n\":1} \r\n\u{85}\u{2028}\n{\"n\":2}\n\u{200a}";
        assert_eq!(
            decode::<Row>(raw.as_bytes()).unwrap(),
            [Row { n: 1 }, Row { n: 2 }]
        );
        assert!(decode::<Row>(b"").unwrap().is_empty());

        // Invalid UTF-8 anywhere remains an error before the first JSON parse.
        let mut invalid_utf8 = b"first-invalid-json\n".to_vec();
        invalid_utf8.push(0xff);
        let utf8 = std::str::from_utf8(&invalid_utf8).unwrap_err().to_string();
        assert_eq!(decode::<Row>(&invalid_utf8).unwrap_err().to_string(), utf8);

        let first = r#"  {"n":"bad"}"#;
        let input = format!("\u{3000}\n{first}\nsecond invalid JSON\n");
        let expected = serde_json::from_str::<Row>(first).unwrap_err().to_string();
        let observed = decode::<Row>(input.as_bytes()).unwrap_err();
        assert_eq!(observed.to_string(), "invalid worker journal record");
        assert_eq!(observed.root_cause().to_string(), expected);

        // These Unicode fillers are nonblank under the retained Rust trim.
        for filler in ["\u{feff}", "\u{180e}", "\u{200b}", "\u{200d}", "\0"] {
            let e = decode::<Row>(filler.as_bytes()).unwrap_err();
            assert_eq!(e.to_string(), "invalid worker journal record");
            assert_eq!(
                e.root_cause().to_string(),
                serde_json::from_str::<Row>(filler).unwrap_err().to_string()
            );
        }

        // Exercise production read/append, not only the isolated predicate.
        let temp = tempfile::tempdir().unwrap();
        let path = temp.path().join("typed-journal");
        let initial = "\u{3000}\n{\"n\":1}\r\n\u{85}\n";
        fs::write(&path, initial).unwrap();
        assert_eq!(read::<Row>(&path).unwrap(), [Row { n: 1 }]);
        append(&path, r#"{"n":2}"#).unwrap();
        assert_eq!(read::<Row>(&path).unwrap(), [Row { n: 1 }, Row { n: 2 }]);
        assert_eq!(
            fs::read_to_string(&path).unwrap(),
            format!("{initial}{{\"n\":2}}\n")
        );
    }

    #[cfg(worker_journal_blank_record_hia)]
    #[test]
    fn native_blank_predicate_matches_rust_every_unicode_scalar_and_large_lines() {
        let mut buf = [0_u8; 4];
        for scalar in 0..=0x10ffff {
            let Some(ch) = char::from_u32(scalar) else {
                continue;
            };
            let s = ch.encode_utf8(&mut buf);
            let observed =
                trnm_worker_task_state_boundary::journal_blank_record::is_blank(s).unwrap();
            assert_eq!(observed, s.trim().is_empty(), "scalar {scalar:#x}");
        }
        let large = " ".repeat(2 * 1024 * 1024);
        for line in [
            large.clone(),
            format!("x{large}"),
            format!("{large}x"),
            "\u{3000}".repeat(700_000),
        ] {
            assert_eq!(
                trnm_worker_task_state_boundary::journal_blank_record::is_blank(&line).unwrap(),
                line.trim().is_empty()
            );
        }
    }
}

#[cfg(test)]
mod journal_read_framing_candidate_tests {
    use super::*;

    #[test]
    fn actual_read_keeps_capacity_framing_utf8_and_typed_json_order() {
        let temp = tempfile::tempdir().unwrap();
        let path = temp.path().join("read-framing");
        fs::write(&path, b"").unwrap();
        assert!(read_raw(&path).unwrap().is_empty());
        for data in [&b"x"[..], &b"x\r"[..], &b"x\nlast"[..], &b"\xff"[..]] {
            fs::write(&path, data).unwrap();
            assert_eq!(
                read_raw(&path).unwrap_err().to_string(),
                "incomplete worker journal record"
            );
            assert_eq!(fs::read(&path).unwrap(), data);
        }
        let invalid_utf8 = b"\xff\n";
        fs::write(&path, invalid_utf8).unwrap();
        let expected_utf8 = std::str::from_utf8(&fs::read(&path).unwrap())
            .unwrap_err()
            .to_string();
        assert_eq!(read_raw(&path).unwrap_err().to_string(), expected_utf8);
        fs::write(&path, b"not-json\n").unwrap();
        assert_eq!(read_raw(&path).unwrap(), b"not-json\n");
        assert_eq!(
            read::<serde_json::Value>(&path).unwrap_err().to_string(),
            "invalid worker journal record"
        );
        fs::write(&path, b"null\r\n").unwrap();
        assert_eq!(
            read::<serde_json::Value>(&path).unwrap(),
            [serde_json::Value::Null]
        );
        let file = fs::File::create(&path).unwrap();
        file.set_len(MAX_LOG_BYTES + 1).unwrap();
        drop(file);
        assert_eq!(
            read_raw(&path).unwrap_err().to_string(),
            "worker journal byte capacity"
        );
        assert_eq!(fs::metadata(&path).unwrap().len(), MAX_LOG_BYTES + 1);
    }

    #[cfg(worker_journal_read_framing_hia)]
    #[test]
    fn native_final_byte_predicate_matches_rust_across_raw_full_final_domain_and_capacity() {
        use trnm_worker_task_state_boundary::journal_read_framing::is_complete;
        assert!(is_complete(&[]).unwrap());
        for n in [1, 2, 7, 15, 16, 31, 32, 63, 64, 255, 256, 4095, 4096] {
            let mut raw = vec![0xff; n];
            for last in 0..=255 {
                raw[n - 1] = last;
                assert_eq!(
                    is_complete(&raw).unwrap(),
                    raw.is_empty() || raw.ends_with(b"\n"),
                    "length {n}, last {last}"
                );
            }
        }
        let cap = MAX_LOG_BYTES as usize;
        let mut raw = vec![0xff; cap + 1];
        for n in [65535, 65536, 65537, cap - 1, cap, cap + 1] {
            raw[n - 1] = b'\n';
            assert!(is_complete(&raw[..n]).unwrap());
            raw[n - 1] = b'\r';
            assert!(!is_complete(&raw[..n]).unwrap());
        }
    }
}
