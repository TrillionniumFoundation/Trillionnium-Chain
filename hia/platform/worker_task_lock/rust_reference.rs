//! Private qualification transport; all active operation bodies remain exact.
use anyhow::Result;
use std::ffi::{c_void, OsStr};
use std::fs;
use std::os::fd::AsRawFd;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::MetadataExt;
use std::path::{Path, PathBuf};

mod worker_journal {
    use anyhow::{ensure, Result};
    use std::fs::{self, File, OpenOptions};
    use std::path::Path;

include_journal_parent!();
include_journal_open_regular!();
include_journal_try_lock!();
include_journal_check_named_file!();
include_journal_try_lock_path!();
}

include_original_TaskExecutionLock!();
include_original_TaskExecutionLock_Drop!();
include_original_task_lock_path!();
include_original_try_acquire_task_lock!();

struct Owner {
    lock: TaskExecutionLock,
    path: PathBuf,
}

fn error_code(error: anyhow::Error) -> u64 {
    if let Some(value) = error.downcast_ref::<std::io::Error>() {
        if let Some(errno) = value.raw_os_error() {
            return (1 << 32) | errno as u32 as u64;
        }
        if value.kind() == std::io::ErrorKind::InvalidInput
            && value.to_string() == "file name contained an unexpected NUL byte"
        {
            return (3 << 32) | 6;
        }
    }
    if let Some(value) = error.downcast_ref::<rustix::io::Errno>() {
        return (2 << 32) | value.raw_os_error() as u32 as u64;
    }
    (3 << 32) | match error.to_string().as_str() {
        "worker journal requires a regular file" => 1,
        "worker journal must be owned locally and not writable by other users" => 2,
        "worker journal path was replaced" => 3,
        "worker journal inode was replaced" => 4,
        _ => 255,
    }
}

unsafe fn raw_path<'a>(path: *const u8, length: u64) -> &'a Path {
    let raw = if length == 0 { &[] } else { std::slice::from_raw_parts(path, length as usize) };
    Path::new(OsStr::from_bytes(raw))
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_task_lock_acquire_v1(
    path: *const u8, length: u64, task: u64, output: *mut *mut c_void, acquired: *mut u64,
) -> u64 {
    if output.is_null() || acquired.is_null() || length > (isize::MAX as u64) - 128
        || (path.is_null() && length != 0)
    {
        return 4 << 32;
    }
    let ack_log = raw_path(path, length);
    match try_acquire_task_lock(ack_log, task) {
        Ok(Some(lock)) => {
            // Only observation spelling is added after the complete original
            // call. The exact original owner and Drop implementation remain.
            *output = Box::into_raw(Box::new(Owner { lock, path: task_lock_path(ack_log, task) })).cast();
            *acquired = 1;
            0
        }
        Ok(None) => { *acquired = 0; 0 }
        Err(error) => error_code(error),
    }
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_task_lock_snapshot_v1(handle: *const c_void, output: *mut u64) -> u64 {
    if handle.is_null() || output.is_null() { return 4 << 32; }
    let owner = &*handle.cast::<Owner>();
    let metadata = match owner.lock._file.metadata() {
        Ok(value) => value,
        Err(error) => return error_code(error.into()),
    };
    let words = [
        0x314b434f4c4a5754, owner.lock._file.as_raw_fd() as u64,
        owner.path.as_os_str().as_bytes().len() as u64,
        metadata.dev(), metadata.ino(), metadata.mode() as u64, metadata.nlink(),
        metadata.uid() as u64, metadata.len(), 1, 1, 2,
    ];
    std::ptr::copy_nonoverlapping(words.as_ptr(), output, words.len());
    0
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_task_lock_release_v1(handle: *mut c_void) -> u64 {
    if handle.is_null() { return 4 << 32; }
    drop(Box::from_raw(handle.cast::<Owner>()));
    0
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_task_lock_path_v1(
    path: *const u8, length: u64, task: u64, output: *mut u8, capacity: u64, written: *mut u64,
) -> u64 {
    if output.is_null() || written.is_null() || length > (isize::MAX as u64) - 128
        || (path.is_null() && length != 0)
    {
        return 4 << 32;
    }
    let value = task_lock_path(raw_path(path, length), task);
    let raw = value.as_os_str().as_bytes();
    if raw.len() as u64 > capacity { return (4 << 32) | 1; }
    std::ptr::copy_nonoverlapping(raw.as_ptr(), output, raw.len());
    *written = raw.len() as u64;
    0
}
