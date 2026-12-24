//! Transport-only observer around complete unchanged journal read declarations.
use anyhow::{ensure, Result};
use std::ffi::{c_void, OsStr};
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Seek, SeekFrom, Write};
use std::mem::ManuallyDrop;
use std::os::fd::FromRawFd;
use std::os::unix::ffi::OsStrExt;
use std::path::Path;

include_original_MAX_LOG_BYTES!();
include_original_MAX_LOG_RECORDS!();
include_original_open_regular!();
include_original_try_lock!();
include_original_lock_for_io!();
include_original_check_named_file!();
include_original_read_locked!();
include_original_read_raw!();
include_original_file_module!();

struct ResultOwner {
    bytes: Vec<u8>,
    rows: u64,
    source_fd: i64,
}

unsafe fn error_code(error: anyhow::Error, detail: *mut u64) -> u64 {
    if let Some(value) = error.downcast_ref::<std::str::Utf8Error>() {
        *detail = value.valid_up_to() as u64;
        *detail.add(1) = value.error_len().unwrap_or(0) as u64;
        return 6 << 32;
    }
    if let Some(value) = error.downcast_ref::<std::io::Error>() {
        if let Some(errno) = value.raw_os_error() { return (1 << 32) | errno as u32 as u64; }
        if value.kind() == std::io::ErrorKind::InvalidInput {
            return (3 << 32) | match value.to_string().as_str() {
                "file name contained an unexpected NUL byte" => 6,
                "creating or truncating a file requires write or append access" => 7,
                _ => 255,
            };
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
        "worker journal lock deadline" => 5,
        "worker journal byte capacity" => 8,
        "incomplete worker journal record" => 9,
        "worker journal record capacity" => 10,
        _ => 255,
    }
}

unsafe fn finish(result: Result<Vec<u8>>, output: *mut *mut c_void,
                 detail: *mut u64, source_fd: i64) -> u64 {
    match result {
        Ok(bytes) => {
            // Read-only observation after the entire unchanged helper succeeds.
            let rows = std::str::from_utf8(&bytes).expect("original validated UTF-8")
                .lines().filter(|line| !line.trim().is_empty()).count() as u64;
            *output = Box::into_raw(Box::new(ResultOwner { bytes, rows, source_fd })).cast();
            0
        }
        Err(error) => error_code(error, detail),
    }
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_journal_read_raw(
    path: *const u8, length: u64, output: *mut *mut c_void, detail: *mut u64,
) -> u64 {
    if output.is_null() || detail.is_null() || (path.is_null() && length != 0) { return 4 << 32; }
    let bytes = if length == 0 { &[] } else { std::slice::from_raw_parts(path, length as usize) };
    finish(read_raw(Path::new(OsStr::from_bytes(bytes))), output, detail, -1)
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_journal_read_fd(
    fd: i64, output: *mut *mut c_void, detail: *mut u64,
) -> u64 {
    if output.is_null() || detail.is_null() || !(0..=i32::MAX as i64).contains(&fd) { return 4 << 32; }
    let mut file = ManuallyDrop::new(File::from_raw_fd(fd as i32));
    finish(read_locked(&mut file), output, detail, fd)
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_journal_read_locked(
    file: *mut c_void, output: *mut *mut c_void, detail: *mut u64,
) -> u64 {
    if file.is_null() || output.is_null() || detail.is_null() { return 4 << 32; }
    let mut words = [0_u64; 16];
    let code = file_original::trnm_original_journal_snapshot(file, words.as_mut_ptr());
    if code != 0 { return code; }
    trnm_original_journal_read_fd(words[2] as i64, output, detail)
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_journal_read_snapshot(handle: *mut c_void, output: *mut u64) -> u64 {
    if handle.is_null() || output.is_null() { return 4 << 32; }
    let owner = &*handle.cast::<ResultOwner>();
    // Unknown original internal diagnostics use explicit sentinels. They never
    // supply native policy or pretend the unchanged helper was instrumented.
    let words = [0x31444145524a5754, 0, 0, owner.bytes.len() as u64, owner.rows,
        u64::MAX, owner.bytes.len() as u64, u64::MAX, u64::MAX, 0,
        MAX_LOG_BYTES, MAX_LOG_RECORDS as u64, owner.source_fd as u64, 0, 0, 0];
    std::ptr::copy_nonoverlapping(words.as_ptr(), output, words.len());
    0
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_journal_read_view(
    handle: *mut c_void, output: *mut *const u8, length: *mut u64,
) -> u64 {
    if handle.is_null() || output.is_null() || length.is_null() { return 4 << 32; }
    let owner = &*handle.cast::<ResultOwner>();
    *output = owner.bytes.as_ptr();
    *length = owner.bytes.len() as u64;
    0
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_journal_read_copy_chunk(
    handle: *mut c_void, offset: u64, destination: *mut u8, capacity: u64, written: *mut u64,
) -> u64 {
    if handle.is_null() || written.is_null() || capacity > isize::MAX as u64
        || (destination.is_null() && capacity != 0) { return 4 << 32; }
    let owner = &*handle.cast::<ResultOwner>();
    if offset > owner.bytes.len() as u64 { return 4 << 32; }
    let count = capacity.min(owner.bytes.len() as u64 - offset) as usize;
    if count != 0 {
        std::ptr::copy_nonoverlapping(owner.bytes.as_ptr().add(offset as usize), destination, count);
    }
    *written = count as u64;
    0
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_journal_read_release(handle: *mut c_void) -> u64 {
    if handle.is_null() { return 4 << 32; }
    drop(Box::from_raw(handle.cast::<ResultOwner>()));
    0
}

#[allow(dead_code)]
fn main() {
    if std::env::args_os().count() != 1 { std::process::exit(64); }
    let mut input = std::io::stdin().lock();
    let mut output = std::io::stdout().lock();
    let mut file: *mut c_void = std::ptr::null_mut();
    let mut result: *mut c_void = std::ptr::null_mut();
    let mut exit = 0;
    loop {
        let mut header = [0_u8; 32];
        match input.read(&mut header[..1]) {
            Ok(0) => break, Ok(1) => {}, _ => { exit = 64; break; }
        }
        if input.read_exact(&mut header[1..]).is_err() { exit = 64; break; }
        let words: Vec<u64> = header.chunks_exact(8)
            .map(|word| u64::from_le_bytes(word.try_into().expect("fixed header"))).collect();
        let (command, a, b, length) = (words[0], words[1], words[2], words[3]);
        if !(1..=10).contains(&command)
            || (command == 1 && (!result.is_null() || a != 0 || b != 0))
            || (command == 2 && (!file.is_null() || a > 1 || b > 1))
            || (command > 2 && length != 0)
            || (command > 2 && command != 4 && b != 0)
            || (command > 2 && ![4, 7, 8].contains(&command) && a != 0)
            || (command == 3 && (file.is_null() || !result.is_null()))
            || ([4, 5, 10].contains(&command) && result.is_null())
            || ([6, 7, 8, 9].contains(&command) && file.is_null())
            || (command == 4 && b > 65536) || (command == 8 && a > 1)
        { exit = 64; break; }
        let mut detail = [u64::MAX; 2];
        let mut auxiliary = 0;
        let mut payload = Vec::new();
        let status = unsafe {
            match command {
                1 | 2 => {
                    let mut path = Vec::new();
                    if path.try_reserve_exact(length as usize).is_err() { exit = 71; break; }
                    path.resize(length as usize, 0);
                    if input.read_exact(&mut path).is_err() { exit = 64; break; }
                    if command == 1 {
                        trnm_original_journal_read_raw(path.as_ptr(), length, &mut result, detail.as_mut_ptr())
                    } else {
                        file_original::trnm_original_journal_open(path.as_ptr(), length, a, b, &mut file)
                    }
                }
                3 => trnm_original_journal_read_locked(file, &mut result, detail.as_mut_ptr()),
                4 => {
                    payload.resize(b as usize, 0);
                    let mut written = 0;
                    let code = trnm_original_journal_read_copy_chunk(result, a, payload.as_mut_ptr(), b, &mut written);
                    payload.truncate(written as usize);
                    code
                }
                5 => {
                    let code = trnm_original_journal_read_release(result);
                    if code == 0 { result = std::ptr::null_mut(); }
                    code
                }
                6 => {
                    let code = file_original::trnm_original_journal_release(file);
                    if code == 0 { file = std::ptr::null_mut(); }
                    code
                }
                7 => {
                    let mut snapshot = [0; 16];
                    file_original::trnm_original_journal_snapshot(file, snapshot.as_mut_ptr());
                    let mut borrowed = ManuallyDrop::new(File::from_raw_fd(snapshot[2] as i32));
                    match borrowed.seek(SeekFrom::Start(a)) {
                        Ok(value) => { auxiliary = value; 0 }
                        Err(error) => error_code(error.into(), detail.as_mut_ptr()),
                    }
                }
                8 => file_original::trnm_original_journal_lock_for_io(file, a),
                9 => file_original::trnm_original_journal_check_named(file),
                10 => 0,
                _ => unreachable!(),
            }
        };
        let mut response = Vec::from(*b"WJREAD01");
        for word in [status, detail[0], detail[1], u64::from(!file.is_null()),
                     u64::from(!result.is_null()), payload.len() as u64, auxiliary] {
            response.extend(word.to_le_bytes());
        }
        let mut snapshot = [0_u64; 16];
        if !result.is_null() { unsafe { trnm_original_journal_read_snapshot(result, snapshot.as_mut_ptr()); } }
        for word in snapshot { response.extend(word.to_le_bytes()); }
        // The protocol explicitly publishes header and payload as separate
        // write_all+flush transactions; operation bodies above are untouched.
        if output.write_all(&response).and_then(|()| output.flush()).is_err()
            || output.write_all(&payload).and_then(|()| output.flush()).is_err() { exit = 71; break; }
    }
    unsafe {
        if !result.is_null() { trnm_original_journal_read_release(result); }
        if !file.is_null() { file_original::trnm_original_journal_release(file); }
    }
    std::process::exit(exit);
}
