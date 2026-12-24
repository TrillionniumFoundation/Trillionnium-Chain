//! Transport/observation only; all seven original operation declarations stay exact.
use anyhow::{anyhow, ensure, Result};
use std::ffi::{c_void, OsStr};
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::os::fd::AsRawFd;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::MetadataExt;
use std::path::{Path, PathBuf};

include_original_parent!();
include_original_open_regular!();
include_original_try_lock!();
include_original_lock_for_io!();
include_original_check_named_file!();
include_original_try_lock_path!();
include_original_lock_snapshot!();

struct Owner {
    file: File,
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
        "worker journal lock deadline" => 5,
        "journal filename required" => 11,
        _ => 255,
    }
}

unsafe fn raw_path<'a>(path: *const u8, length: u64) -> &'a Path {
    let raw = if length == 0 { &[] } else { std::slice::from_raw_parts(path, length as usize) };
    Path::new(OsStr::from_bytes(raw))
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_lock_try_lock_path(
    path: *const u8, length: u64, output: *mut *mut c_void, acquired: *mut u64,
) -> u64 {
    if output.is_null() || acquired.is_null() || length > isize::MAX as u64
        || (path.is_null() && length != 0)
    {
        return 4 << 32;
    }
    let path = raw_path(path, length);
    match try_lock_path(path) {
        Ok(Some(file)) => {
            *output = Box::into_raw(Box::new(Owner { file, path: path.to_path_buf() })).cast();
            *acquired = 1;
            0
        }
        Ok(None) => {
            *acquired = 0;
            0
        }
        Err(error) => error_code(error),
    }
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_lock_lock_snapshot(
    path: *const u8, length: u64, output: *mut *mut c_void,
) -> u64 {
    if output.is_null() || length > isize::MAX as u64 || (path.is_null() && length != 0) {
        return 4 << 32;
    }
    let path = raw_path(path, length);
    match lock_snapshot(path) {
        Ok(file) => {
            // Observation-only owned spelling; the complete original call has
            // already acquired and checked its actual sidecar descriptor.
            let mut name = std::ffi::OsString::from(".");
            name.push(path.file_name().expect("successful original filename"));
            name.push(".snapshot.lock");
            *output = Box::into_raw(Box::new(Owner { file, path: parent(path).join(name) })).cast();
            0
        }
        Err(error) => error_code(error),
    }
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_lock_snapshot(
    handle: *mut c_void, output: *mut u64,
) -> u64 {
    if handle.is_null() || output.is_null() { return 4 << 32; }
    let owner = &*handle.cast::<Owner>();
    let metadata = match owner.file.metadata() {
        Ok(value) => value,
        Err(error) => return error_code(error.into()),
    };
    let words = [
        0x314b434f4c4a5754, owner.file.as_raw_fd() as u64,
        owner.path.as_os_str().as_bytes().len() as u64,
        metadata.dev(), metadata.ino(), metadata.mode() as u64, metadata.nlink(),
        metadata.uid() as u64, metadata.len(), 1, 1, 2,
    ];
    std::ptr::copy_nonoverlapping(words.as_ptr(), output, words.len());
    0
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_lock_release(handle: *mut c_void) -> u64 {
    if handle.is_null() { return 4 << 32; }
    drop(Box::from_raw(handle.cast::<Owner>()));
    0
}

#[allow(dead_code)]
fn main() {
    if std::env::args_os().count() != 1 { std::process::exit(64); }
    let mut input = std::io::stdin().lock();
    let mut output = std::io::stdout().lock();
    let mut owner: *mut c_void = std::ptr::null_mut();
    let mut exit = 0;
    loop {
        let mut header = [0_u8; 32];
        match input.read(&mut header[..1]) {
            Ok(0) => break,
            Ok(1) => {}
            _ => { exit = 64; break; }
        }
        if input.read_exact(&mut header[1..]).is_err() { exit = 64; break; }
        let words: Vec<u64> = header.chunks_exact(8)
            .map(|word| u64::from_le_bytes(word.try_into().expect("fixed header"))).collect();
        let (command, a, b, length) = (words[0], words[1], words[2], words[3]);
        if !(1..=4).contains(&command) || a != 0 || b != 0
            || (command <= 2 && !owner.is_null())
            || (command >= 3 && (owner.is_null() || length != 0))
        {
            exit = 64;
            break;
        }
        let mut acquired = u64::MAX;
        let status = unsafe {
            match command {
                1 | 2 => {
                    let mut path = Vec::new();
                    if path.try_reserve_exact(length as usize).is_err() { exit = 71; break; }
                    path.resize(length as usize, 0);
                    if input.read_exact(&mut path).is_err() { exit = 64; break; }
                    if command == 1 {
                        trnm_original_lock_try_lock_path(path.as_ptr(), length, &mut owner, &mut acquired)
                    } else {
                        trnm_original_lock_lock_snapshot(path.as_ptr(), length, &mut owner)
                    }
                }
                3 => 0,
                4 => {
                    let result = trnm_original_lock_release(owner);
                    owner = std::ptr::null_mut();
                    result
                }
                _ => unreachable!(),
            }
        };
        let mut words = [0_u64; 12];
        if !owner.is_null() {
            let observed = unsafe { trnm_original_lock_snapshot(owner, words.as_mut_ptr()) };
            if observed != 0 { exit = 71; break; }
        }
        let mut response = Vec::from(*b"WJLOCK01");
        for word in [status, acquired, u64::from(!owner.is_null())] {
            response.extend(word.to_le_bytes());
        }
        for word in words { response.extend(word.to_le_bytes()); }
        if output.write_all(&response).and_then(|()| output.flush()).is_err() {
            exit = 71;
            break;
        }
    }
    if !owner.is_null() { unsafe { trnm_original_lock_release(owner); } }
    std::process::exit(exit);
}
