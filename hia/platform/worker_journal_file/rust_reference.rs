//! Transport-only observer; all four operation bodies are inserted unchanged.
use anyhow::{ensure, Result};
use std::ffi::{c_void, OsStr};
use std::fs::{self, File, Metadata, OpenOptions};
use std::io::{Read, Write};
use std::os::fd::AsRawFd;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::MetadataExt;
use std::path::{Path, PathBuf};

include_original_open_regular!();
include_original_try_lock!();
include_original_lock_for_io!();
include_original_check_named_file!();

struct Owner {
    file: File,
    path: PathBuf,
    opened: Metadata,
    writable: u64,
    create: u64,
    lock_mode: u64,
    explicit_try_calls: u64,
    lock_calls: u64,
    named_successes: u64,
}

fn error_code(error: anyhow::Error) -> u64 {
    if let Some(value) = error.downcast_ref::<std::io::Error>() {
        if let Some(errno) = value.raw_os_error() {
            return (1 << 32) | errno as u32 as u64;
        }
        if value.kind() == std::io::ErrorKind::InvalidInput {
            return (3 << 32)
                | match value.to_string().as_str() {
                    "file name contained an unexpected NUL byte" => 6,
                    "creating or truncating a file requires write or append access" => 7,
                    _ => 255,
                };
        }
    }
    if let Some(value) = error.downcast_ref::<rustix::io::Errno>() {
        return (2 << 32) | value.raw_os_error() as u32 as u64;
    }
    (3 << 32)
        | match error.to_string().as_str() {
            "worker journal requires a regular file" => 1,
            "worker journal must be owned locally and not writable by other users" => 2,
            "worker journal path was replaced" => 3,
            "worker journal inode was replaced" => 4,
            "worker journal lock deadline" => 5,
            _ => 255,
        }
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_journal_open(
    path: *const u8,
    length: u64,
    writable: u64,
    create: u64,
    output: *mut *mut c_void,
) -> u64 {
    if writable > 1 || create > 1 || output.is_null() || (path.is_null() && length != 0) {
        return (4 << 32) | 1;
    }
    let raw = if length == 0 { &[] } else { std::slice::from_raw_parts(path, length as usize) };
    let path = Path::new(OsStr::from_bytes(raw));
    match open_regular(path, writable != 0, create != 0) {
        Ok(file) => {
            // This second metadata read is observation only, after the original
            // operation has returned. It supplies no policy result to that call.
            let opened = match file.metadata() {
                Ok(value) => value,
                Err(error) => return error_code(error.into()),
            };
            let owner = Box::new(Owner {
                file, path: path.to_path_buf(), opened, writable, create,
                lock_mode: 0, explicit_try_calls: 0, lock_calls: 0, named_successes: 0,
            });
            *output = Box::into_raw(owner).cast();
            0
        }
        Err(error) => error_code(error),
    }
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_journal_try_lock(
    handle: *mut c_void, exclusive: u64, acquired: *mut u64,
) -> u64 {
    if handle.is_null() || acquired.is_null() || exclusive > 1 { return (4 << 32) | 1; }
    let owner = &mut *handle.cast::<Owner>();
    owner.explicit_try_calls = owner.explicit_try_calls.wrapping_add(1);
    match try_lock(&owner.file, exclusive != 0) {
        Ok(value) => {
            *acquired = u64::from(value);
            if value { owner.lock_mode = 1 + exclusive; }
            0
        }
        Err(error) => error_code(error),
    }
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_journal_lock_for_io(handle: *mut c_void, exclusive: u64) -> u64 {
    if handle.is_null() || exclusive > 1 { return (4 << 32) | 1; }
    let owner = &mut *handle.cast::<Owner>();
    owner.lock_calls = owner.lock_calls.wrapping_add(1);
    match lock_for_io(&owner.file, exclusive != 0) {
        Ok(()) => { owner.lock_mode = 1 + exclusive; 0 }
        Err(error) => error_code(error),
    }
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_journal_check_named(handle: *mut c_void) -> u64 {
    if handle.is_null() { return (4 << 32) | 1; }
    let owner = &mut *handle.cast::<Owner>();
    match check_named_file(&owner.path, &owner.file) {
        Ok(()) => { owner.named_successes = owner.named_successes.wrapping_add(1); 0 }
        Err(error) => error_code(error),
    }
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_journal_check_named_at(
    handle: *mut c_void, path: *const u8, length: u64,
) -> u64 {
    if handle.is_null() || (path.is_null() && length != 0) { return (4 << 32) | 1; }
    let owner = &mut *handle.cast::<Owner>();
    let raw = if length == 0 { &[] } else { std::slice::from_raw_parts(path, length as usize) };
    match check_named_file(Path::new(OsStr::from_bytes(raw)), &owner.file) {
        Ok(()) => { owner.named_successes = owner.named_successes.wrapping_add(1); 0 }
        Err(error) => error_code(error),
    }
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_journal_snapshot(handle: *mut c_void, output: *mut u64) -> u64 {
    if handle.is_null() || output.is_null() { return (4 << 32) | 1; }
    let o = &*handle.cast::<Owner>();
    let words = [0x31454c49464a5754, 0, o.file.as_raw_fd() as u64,
        o.path.as_os_str().as_bytes().len() as u64, o.writable, o.create, o.lock_mode,
        o.opened.dev(), o.opened.ino(), o.opened.mode() as u64, o.opened.nlink(),
        o.opened.uid() as u64, o.opened.len(), o.explicit_try_calls,
        o.lock_calls, o.named_successes];
    std::ptr::copy_nonoverlapping(words.as_ptr(), output, words.len());
    0
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_journal_release(handle: *mut c_void) -> u64 {
    if handle.is_null() { return (4 << 32) | 1; }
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
        if !(1..=7).contains(&command)
            || (command == 1 && (!owner.is_null() || a > 1 || b > 1))
            || (command != 1 && (owner.is_null() || (command != 7 && length != 0) || b != 0))
            || ((command == 2 || command == 3) && a > 1)
            || (command >= 4 && a != 0) { exit = 64; break; }
        let mut acquired = u64::MAX;
        let status = unsafe {
            match command {
                1 => {
                    let mut path = Vec::new();
                    if path.try_reserve_exact(length as usize).is_err() { exit = 71; break; }
                    path.resize(length as usize, 0);
                    if input.read_exact(&mut path).is_err() { exit = 64; break; }
                    trnm_original_journal_open(path.as_ptr(), length, a, b, &mut owner)
                }
                2 => trnm_original_journal_try_lock(owner, a, &mut acquired),
                3 => trnm_original_journal_lock_for_io(owner, a),
                4 => trnm_original_journal_check_named(owner),
                5 => 0,
                6 => {
                    let result = trnm_original_journal_release(owner);
                    owner = std::ptr::null_mut();
                    result
                }
                7 => {
                    let mut path = Vec::new();
                    if path.try_reserve_exact(length as usize).is_err() { exit = 71; break; }
                    path.resize(length as usize, 0);
                    if input.read_exact(&mut path).is_err() { exit = 64; break; }
                    trnm_original_journal_check_named_at(owner, path.as_ptr(), length)
                }
                _ => unreachable!(),
            }
        };
        let mut response = Vec::from(*b"WJFILE01");
        for word in [status, acquired, u64::from(!owner.is_null())] { response.extend(word.to_le_bytes()); }
        let mut snapshot = [0_u64; 16];
        if !owner.is_null() { unsafe { trnm_original_journal_snapshot(owner, snapshot.as_mut_ptr()); } }
        for word in snapshot { response.extend(word.to_le_bytes()); }
        if output.write_all(&response).and_then(|()| output.flush()).is_err() { exit = 71; break; }
    }
    if !owner.is_null() { unsafe { trnm_original_journal_release(owner); } }
    std::process::exit(exit);
}
