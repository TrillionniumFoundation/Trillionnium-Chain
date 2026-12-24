//! Opaque Linux TaskExecutionLock ownership for the explicit Selfhost profile.
//!
//! This API performs no Rust filesystem fallback. The statically linked native
//! image owns path construction, the retained inode, nonblocking flock and one
//! explicit unlock before close. A caller never supplies a descriptor or an
//! alleged ownership observation. Allocation-failure and native cleanup-fault
//! parity with Rust remain separate from ordinary returned-operation parity.

use std::ffi::c_void;
use std::ptr::NonNull;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Error {
    StandardIo(i32),
    RustixIo(i32),
    Journal(u32),
    InvalidInput,
    Allocation(i32),
    InvalidResponse,
}

impl Error {
    fn from_status(status: u64) -> Self {
        let category = (status >> 32) as u32;
        let detail = status as u32;
        match (category, detail) {
            (1, 1..=4095) => Self::StandardIo(detail as i32),
            (2, 1..=4095) => Self::RustixIo(detail as i32),
            (3, 1..=6) => Self::Journal(detail),
            (4, 0) => Self::InvalidInput,
            (5, 1..=4095) => Self::Allocation(detail as i32),
            _ => Self::InvalidResponse,
        }
    }
}

unsafe extern "C" {
    fn trnm_worker_task_lock_acquire_v1(
        path: *const u8,
        path_bytes: u64,
        task_id: u64,
        owner: *mut *mut c_void,
        acquired: *mut u64,
    ) -> u64;
    fn trnm_worker_task_lock_release_v1(owner: *mut c_void) -> u64;
}

/// One live native owner. It is neither cloneable nor a historical boolean.
/// The static image outlives this guard, including during Rust unwinding.
#[must_use = "dropping the native task lock immediately releases ownership"]
#[derive(Debug)]
pub struct TaskLock {
    owner: NonNull<c_void>,
}

/// Attempt the original nonblocking operation using raw Unix pathname bytes.
/// `Ok(None)` is actual contention. Every refusal is returned without retrying
/// the operation through a second implementation.
pub fn acquire(path: &[u8], task_id: u64) -> Result<Option<TaskLock>, Error> {
    if path.len() > (isize::MAX as usize) - 128 {
        return Err(Error::InvalidInput);
    }
    let mut owner = std::ptr::null_mut();
    let mut acquired = u64::MAX;
    // SAFETY: the profile binds the exact source-owned Selfhost archive and
    // final RX/RW layout. These are disjoint live borrowed input/output spans;
    // the native constructor copies the path and never retains these slots.
    // The opaque result is consumed only through its matching release entry.
    let status = unsafe {
        trnm_worker_task_lock_acquire_v1(
            path.as_ptr(),
            path.len() as u64,
            task_id,
            &mut owner,
            &mut acquired,
        )
    };
    if status != 0 {
        if !owner.is_null() || acquired != u64::MAX {
            return Err(Error::InvalidResponse);
        }
        return Err(Error::from_status(status));
    }
    match (acquired, NonNull::new(owner)) {
        (0, None) => Ok(None),
        (1, Some(owner)) => Ok(Some(TaskLock { owner })),
        _ => Err(Error::InvalidResponse),
    }
}

impl Drop for TaskLock {
    fn drop(&mut self) {
        // SAFETY: only a successful native acquire can construct this unique
        // guard. No pointer/descriptor is exposed and Drop runs once. The
        // immutable static image stays loaded for the entire process lifetime.
        // Like the original TaskExecutionLock/File destructors, cleanup does
        // not turn a prior operation result into a new returned error. Native
        // allocation/unmap failures are not claimed to be Rust allocator parity.
        let _ = unsafe { trnm_worker_task_lock_release_v1(self.owner.as_ptr()) };
    }
}
