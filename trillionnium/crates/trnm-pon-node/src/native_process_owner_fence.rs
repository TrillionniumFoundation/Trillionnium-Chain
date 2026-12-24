//! Serialize selected native exec readiness with one nonblocking owner flock.
//! The verified entry marker is written before input or work, after exec closed
//! inherited CLOEXEC descriptors. The fence is never held across normal work.

use crate::{Error, Result};
use std::cell::Cell;
use std::fs::File;
use std::os::unix::fs::FileExt;
use std::process::Child;
use std::sync::atomic::{AtomicBool, Ordering};
#[cfg(feature = "hia-classical-auth-native")]
use std::sync::TryLockError;
use std::sync::{Mutex, MutexGuard};
use std::time::{Duration, Instant};

static FENCE: Mutex<()> = Mutex::new(());
static CLEANUP_UNCERTAIN: AtomicBool = AtomicBool::new(false);
const READY: [u8; 1] = [0x52];

thread_local! {
    static HELD: Cell<bool> = const { Cell::new(false) };
}

pub(crate) struct FenceGuard {
    _guard: MutexGuard<'static, ()>,
}

impl Drop for FenceGuard {
    fn drop(&mut self) {
        HELD.set(false);
    }
}

fn reject_reentry() -> Result<()> {
    if HELD.get() {
        return Err(Error::from("NATIVE_PROCESS_OWNER_FENCE_REENTRANT"));
    }
    Ok(())
}

fn checked(guard: MutexGuard<'static, ()>) -> Result<FenceGuard> {
    if CLEANUP_UNCERTAIN.load(Ordering::Acquire) {
        return Err(Error::from("NATIVE_PROCESS_OWNER_FENCE_CLEANUP_UNCERTAIN"));
    }
    HELD.set(true);
    Ok(FenceGuard { _guard: guard })
}

pub(crate) fn acquire() -> Result<FenceGuard> {
    reject_reentry()?;
    checked(
        FENCE
            .lock()
            .map_err(|_| Error::from("NATIVE_PROCESS_OWNER_FENCE_POISONED"))?,
    )
}

// This polls only the process-local handshake mutex. The authoritative
// owner flock remains one nonblocking acquisition, never a retry.
#[cfg(feature = "hia-classical-auth-native")]
pub(crate) fn acquire_with_progress(
    progress: &mut impl FnMut() -> Result<()>,
) -> Result<FenceGuard> {
    reject_reentry()?;
    loop {
        progress()?;
        match FENCE.try_lock() {
            Ok(guard) => return checked(guard),
            Err(TryLockError::Poisoned(_)) => {
                return Err(Error::from("NATIVE_PROCESS_OWNER_FENCE_POISONED"))
            }
            Err(TryLockError::WouldBlock) => std::thread::sleep(Duration::from_micros(50)),
        }
    }
}

// A failed attempt to reap a not-yet-ready child cannot permit another owner
// acquisition or selected spawn in this process to bypass the fence.
pub(crate) fn cleanup_uncertain() {
    CLEANUP_UNCERTAIN.store(true, Ordering::Release);
}

pub(crate) struct EntryErrors {
    pub deadline: &'static str,
    pub stderr: &'static str,
    pub process_exit: &'static str,
}

fn entry_prefix(file: &File, stderr: &'static str) -> Result<bool> {
    if file.metadata()?.len() == 0 {
        return Ok(false);
    }
    let mut actual = [0_u8; 1];
    file.read_exact_at(&mut actual, 0)?;
    if actual == READY {
        Ok(true)
    } else {
        Err(Error::from(stderr))
    }
}

pub(crate) fn marker(file: &File, stderr: &'static str) -> Result<bool> {
    if file.metadata()?.len() > 1 {
        return Err(Error::from(stderr));
    }
    entry_prefix(file, stderr)
}

pub(crate) fn await_entry(
    child: &mut Option<Child>,
    file: &File,
    started: Instant,
    limit: Duration,
    errors: EntryErrors,
    progress: &mut impl FnMut() -> Result<()>,
) -> Result<()> {
    loop {
        progress()?;
        if started.elapsed() >= limit {
            return Err(Error::from(errors.deadline));
        }
        if entry_prefix(file, errors.stderr)? {
            return Ok(());
        }
        let process = child.as_mut().ok_or("NATIVE_PROCESS_ENTRY_CHILD")?;
        if let Some(status) = process.try_wait()? {
            // Child::try_wait caches the status; retain it when ready so the
            // original caller observes its original exit status.
            match entry_prefix(file, errors.stderr) {
                Ok(true) => return Ok(()),
                Ok(false) => {
                    child.take();
                }
                Err(error) => {
                    child.take();
                    return Err(error);
                }
            }
            return Err(Error::from(if status.success() {
                "NATIVE_PROCESS_ENTRY_MISSING"
            } else {
                errors.process_exit
            }));
        }
        std::thread::sleep(Duration::from_micros(50));
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;
    use std::process::{Command, Stdio};

    fn errors() -> EntryErrors {
        EntryErrors {
            deadline: "TEST_ENTRY_DEADLINE",
            stderr: "TEST_ENTRY_STDERR",
            process_exit: "TEST_ENTRY_EXIT",
        }
    }

    #[test]
    fn exact_ready_marker_rejects_wrong_missing_or_extra_stderr() {
        let mut file = tempfile::tempfile().unwrap();
        assert!(!marker(&file, "TEST_ENTRY_STDERR").unwrap());
        file.write_all(b"R").unwrap();
        assert!(marker(&file, "TEST_ENTRY_STDERR").unwrap());
        file.write_all(b"X").unwrap();
        assert_eq!(
            marker(&file, "TEST_ENTRY_STDERR").unwrap_err().to_string(),
            "TEST_ENTRY_STDERR"
        );
        let mut wrong = tempfile::tempfile().unwrap();
        wrong.write_all(b"X").unwrap();
        assert_eq!(
            marker(&wrong, "TEST_ENTRY_STDERR").unwrap_err().to_string(),
            "TEST_ENTRY_STDERR"
        );
    }

    #[test]
    fn missing_or_failed_entry_reaps_actual_child_and_keeps_deadline() {
        let file = tempfile::tempfile().unwrap();
        let _fence = acquire().unwrap();
        for (program, expected) in [
            ("/bin/true", "NATIVE_PROCESS_ENTRY_MISSING"),
            ("/bin/false", "TEST_ENTRY_EXIT"),
        ] {
            let mut child = Some(
                Command::new(program)
                    .stdin(Stdio::null())
                    .stdout(Stdio::null())
                    .stderr(Stdio::null())
                    .spawn()
                    .unwrap(),
            );
            assert_eq!(
                await_entry(
                    &mut child,
                    &file,
                    Instant::now(),
                    Duration::from_secs(2),
                    errors(),
                    &mut || Ok(()),
                )
                .unwrap_err()
                .to_string(),
                expected
            );
            assert!(child.is_none());
        }
        assert_eq!(
            await_entry(
                &mut None,
                &file,
                Instant::now(),
                Duration::ZERO,
                errors(),
                &mut || Ok(())
            )
            .unwrap_err()
            .to_string(),
            "TEST_ENTRY_DEADLINE"
        );
    }

    #[test]
    fn reentry_refuses_without_deadlock_and_progress_precedes_wait() {
        let _guard = acquire().unwrap();
        assert_eq!(
            acquire().err().unwrap().to_string(),
            "NATIVE_PROCESS_OWNER_FENCE_REENTRANT"
        );
        let file = tempfile::tempfile().unwrap();
        assert_eq!(
            await_entry(
                &mut None,
                &file,
                Instant::now(),
                Duration::ZERO,
                errors(),
                &mut || Err(Error::from("TEST_CANCEL")),
            )
            .unwrap_err()
            .to_string(),
            "TEST_CANCEL"
        );
    }
}
